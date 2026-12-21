import asyncio
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

import httpx

from src.config import config
from src.core.schedule import PRAGUE, interval, mode, wait
from src.core.state import state
from src.logger import logger
from src.models import (
    NHL_GOALIE_LEADER_CATEGORIES,
    NHL_LEADERS_LIMIT,
    NHL_SKATER_LEADER_CATEGORIES,
    ApiParam,
    ApiUrl,
    ApiValue,
    NhlBracket,
    NhlGameType,
    NhlLeague,
    NhlPhase,
    NhlScoreGame,
    parse_nhl_bracket,
    parse_nhl_leaders,
    parse_nhl_score_games,
    parse_nhl_standings,
)


def _current_nhl_season() -> str:
    """Derive the NHL season id (e.g. '20262027') from the current date, or use the override."""
    if config.NHL_SEASON:
        return config.NHL_SEASON
    now = datetime.now(PRAGUE)
    start_year = now.year if now.month >= 9 else now.year - 1
    return f"{start_year}{start_year + 1}"


async def _fetch_nhl_json(
    client: httpx.AsyncClient, url: str, params: Optional[Dict[str, Any]] = None
) -> Optional[Dict[str, Any]]:
    """GET an NHL API endpoint; returns None (and logs) on any failure so other sections still refresh."""
    try:
        response = await client.get(url, params=params, timeout=10.0, follow_redirects=True)
        if response.status_code == 200:
            return response.json()
        logger.warning(f"⚠️ NHL API returned status {response.status_code} for {url}")
    except httpx.TimeoutException:
        logger.warning(f"⚠️ NHL API timeout for {url}")
    except Exception as e:
        logger.error(f"⚠️ NHL API error for {url}: {e}")
    return None


def _nhl_playoffs_active(
    bracket: NhlBracket | None, results: List[NhlScoreGame], upcoming: List[NhlScoreGame]
) -> bool:
    """
    True while the playoffs are on: they have started and the Cup is not
    decided yet — or it was decided last night (the clinching game of the
    Stanley Cup Final is among last night's results), so the champion shows on
    the morning after and then the tile returns to the regular-season views.

    During the regular season the bracket endpoint already returns a projected
    "if the playoffs started today" bracket with full matchups, so matchups
    alone mean nothing: the playoffs count as started only once a series has a
    win or a playoff game is on last night's or tonight's scoreboard.
    """
    if bracket is None:
        return False
    started = any((t.wins if t else 0) > 0 for s in bracket.series for t in (s.top, s.bottom)) or any(
        g.game_type == NhlGameType.PLAYOFFS.value for g in results + upcoming
    )
    if not started:
        return False
    if bracket.stage < 5:
        return True
    final = next((s for s in bracket.series if s.round == 4), None)
    return final is not None and any(g.series_letter == final.letter for g in results)


async def update_nhl_data(client) -> None:
    """
    Background task feeding the rotating NHL tile, all season long.

    Playoff mode (bracket + playoff stats) runs only while the playoffs are on:
    from the first matchups until the morning after the Cup is won (the
    clinching game is in last night's results). Before and after that the tile
    shows the regular season, so last season's bracket never lingers.

    "Last night" / "tonight" use the Prague calendar: games on NHL date D end in
    Prague's early morning of D+1, so last night's results are always the NHL
    date of yesterday (Prague). Active playoffs and live scores use faster refreshes.
    Standings, projected brackets and leaders use slower timers.
    A failed section keeps its previous data instead of blanking the tile.
    """
    latest_nhl = None

    logger.info("🏒 NHL monitoring started")

    prague = ZoneInfo(ApiValue.TIMEZONE_PRAGUE.value)

    season = ""
    phase = NhlPhase.REGULAR.value
    bracket = None  # this season's bracket as last fetched (None until matchups exist)
    results_date, results = "", []
    upcoming_date, upcoming = "", []
    standings: list = []
    skater_leaders: list = []
    goalie_leaders: list = []
    bracket_fetched_at = None
    standings_fetched_at: float | None = None
    leaders_fetched_at: float | None = None
    leaders_key = ""  # "<season>/<game type>" the leader boards belong to

    while True:
        started = time.monotonic()
        live = False
        partial = False
        try:
            current_season = _current_nhl_season()
            if current_season != season:
                bracket_fetched_at = None
                standings, standings_fetched_at = [], None
                # New season: forget last season's playoffs and stats
                season, phase, bracket = current_season, NhlPhase.REGULAR.value, None
                skater_leaders, goalie_leaders, leaders_key = [], [], ""
            today = datetime.now(prague).date()

            # A projected bracket rarely changes. Refresh more often during actual playoffs.
            if (
                bracket_fetched_at is None
                or phase == NhlPhase.PLAYOFFS.value
                or started - bracket_fetched_at >= config.NHL_STANDINGS_UPDATE_INTERVAL
            ):
                data = await _fetch_nhl_json(
                    client, ApiUrl.NHL_PLAYOFF_BRACKET.value.format(year=season[4:])
                )
                if data is not None:
                    bracket = parse_nhl_bracket(data)
                    bracket_fetched_at = started
                elif phase == NhlPhase.PLAYOFFS.value:
                    partial = True

            yesterday = (today - timedelta(days=1)).isoformat()
            date = today.isoformat()
            scores, games = await asyncio.gather(
                *(
                    _fetch_nhl_json(client, ApiUrl.NHL_SCORE.value.format(date=day))
                    for day in (yesterday, date)
                )
            )
            partial |= scores is None or games is None
            if scores is not None:
                results_date, results = yesterday, parse_nhl_score_games(scores)
            if games is not None:
                upcoming_date, upcoming = date, parse_nhl_score_games(games)

            # Phase: playoffs only while they are actually happening
            active_bracket = bracket if _nhl_playoffs_active(bracket, results, upcoming) else None
            phase = NhlPhase.PLAYOFFS.value if active_bracket else NhlPhase.REGULAR.value

            # 4) Standings (regular season only; the bracket replaces them in the playoffs)
            now_mono = time.monotonic()
            if phase == NhlPhase.REGULAR.value and (
                standings_fetched_at is None
                or now_mono - standings_fetched_at >= config.NHL_STANDINGS_UPDATE_INTERVAL
            ):
                data = await _fetch_nhl_json(client, ApiUrl.NHL_STANDINGS.value)
                if data is not None:
                    standings = parse_nhl_standings(data)
                    standings_fetched_at = now_mono
                else:
                    partial = True

            # 5) Skater + goalie leaders for the current phase
            game_type = (
                NhlGameType.PLAYOFFS if phase == NhlPhase.PLAYOFFS.value else NhlGameType.REGULAR
            ).value
            key = f"{season}/{game_type}"
            if (
                key != leaders_key
                or leaders_fetched_at is None
                or now_mono - leaders_fetched_at >= config.NHL_LEADERS_UPDATE_INTERVAL
            ):
                skater_data = await _fetch_nhl_json(
                    client,
                    ApiUrl.NHL_SKATER_LEADERS.value.format(season=season, game_type=game_type),
                    {
                        ApiParam.CATEGORIES.value: ",".join(k for k, _ in NHL_SKATER_LEADER_CATEGORIES),
                        ApiParam.LIMIT.value: NHL_LEADERS_LIMIT,
                    },
                )
                goalie_data = await _fetch_nhl_json(
                    client,
                    ApiUrl.NHL_GOALIE_LEADERS.value.format(season=season, game_type=game_type),
                    {
                        ApiParam.CATEGORIES.value: ",".join(k for k, _ in NHL_GOALIE_LEADER_CATEGORIES),
                        ApiParam.LIMIT.value: NHL_LEADERS_LIMIT,
                    },
                )
                if skater_data is not None:
                    skater_leaders = parse_nhl_leaders(skater_data, NHL_SKATER_LEADER_CATEGORIES)
                if goalie_data is not None:
                    goalie_leaders = parse_nhl_leaders(goalie_data, NHL_GOALIE_LEADER_CATEGORIES)
                if skater_data is not None and goalie_data is not None:
                    leaders_fetched_at, leaders_key = now_mono, key
                else:
                    partial = True

            new_nhl = NhlLeague(
                season=season,
                phase=phase,
                bracket=active_bracket,
                results_date=results_date,
                results=results,
                upcoming_date=upcoming_date,
                upcoming=upcoming,
                standings=standings,
                skater_leaders=skater_leaders,
                goalie_leaders=goalie_leaders,
                updated=datetime.now(PRAGUE).strftime("%H:%M:%S"),
            )
            live = new_nhl.has_live_games()

            if latest_nhl is None or not new_nhl.equals_ignoring_updated(latest_nhl):
                latest_nhl = new_nhl
                state.update("nhl", new_nhl.to_dict())
            status = "partial" if partial else "ready"
        except Exception:
            logger.exception("NHL update failed")
            status = "error"
        period = interval(
            "nhl", mode(), config.NHL_LIVE_UPDATE_INTERVAL if live else config.NHL_UPDATE_INTERVAL
        )
        state.report("nhl", status, round((time.monotonic() - started) * 1000), period)
        await wait("nhl", period, prefetch=60 if mode() == "morning" else 0)

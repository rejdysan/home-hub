"""Google Calendar service for fetching events using Service Account."""

from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict

import httplib2
from google.oauth2 import service_account
from google_auth_httplib2 import AuthorizedHttp
from googleapiclient.discovery import build

from src.logger import logger
from src.models.external_apis import GoogleCalendarEventResponse
from src.models.internal import CalendarData

# Per-request timeout for Google API calls. Without it, a stalled connection
# blocks the fetch thread for minutes (observed ~30s+ per calendar).
GOOGLE_API_TIMEOUT_SECONDS = 15


class GoogleCalendarService:
    """Service to fetch Google Calendar events using Service Account authentication."""

    def __init__(
        self,
        service_account_file: Path,
        calendar_configs: Dict[str, str],
        calendar_colors: Dict[str, str] | None = None,
    ):
        """
        Initialize the Google Calendar service.

        Args:
            service_account_file: Path to the service account JSON key file
            calendar_configs: Dict mapping calendar IDs to friendly names
            calendar_colors: Dict mapping calendar IDs to hex color strings
        """
        self.service_account_file = service_account_file
        self.calendar_configs = calendar_configs
        self.service = None
        self._calendar_colors: Dict[str, str] = calendar_colors or {}
        self.saved = {}
        self.partial = False

    def _initialize_service(self):
        """Initialize the Google Calendar API service with Service Account credentials."""
        try:
            if not self.service_account_file.exists():
                logger.error(f"❌ Service account file not found: {self.service_account_file}")
                return

            credentials = service_account.Credentials.from_service_account_file(
                str(self.service_account_file),
                scopes=["https://www.googleapis.com/auth/calendar.readonly"],
            )

            authed_http = AuthorizedHttp(
                credentials, http=httplib2.Http(timeout=GOOGLE_API_TIMEOUT_SECONDS)
            )
            self.service = build("calendar", "v3", http=authed_http, cache_discovery=False)
            logger.info(
                f"✅ Google Calendar service initialized for {len(self.calendar_configs)} calendars"
            )

        except Exception as e:
            logger.error(f"❌ Failed to initialize Google Calendar service: {e}")
            self.service = None

    def fetch_one(self, calendar_id, name, start, end):
        pages = []
        cursor = None
        while True:
            result = (
                self.service.events()
                .list(
                    calendarId=calendar_id,
                    timeMin=start.isoformat(),
                    timeMax=end.isoformat(),
                    maxResults=250,
                    singleEvents=True,
                    orderBy="startTime",
                    timeZone="Europe/Prague",
                    pageToken=cursor,
                )
                .execute()
            )
            for item in result["items"]:
                if item.get("status") != "cancelled":
                    event = GoogleCalendarEventResponse.from_dict(item)
                    pages.append(
                        event.to_calendar_event(
                            calendar_id, name, self._calendar_colors.get(calendar_id)
                        )
                    )
            cursor = result.get("nextPageToken")
            if not cursor:
                return pages

    def fetch_events(self):
        from src.core.schedule import PRAGUE

        if not self.service:
            self._initialize_service()
        if not self.service:
            raise RuntimeError("Calendar temporarily unavailable")
        now = datetime.now(PRAGUE)
        first = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        start = first - timedelta(days=first.weekday())
        # Always include the complete six-week month grid, even near year end.
        end = start + timedelta(days=42)
        self.partial = False
        for cid, name in self.calendar_configs.items():
            try:
                self.saved[cid] = self.fetch_one(cid, name, start, end)
            except Exception:
                self.partial = True
                logger.warning("Calendar fetch failed, retaining last snapshot")
        if not self.saved:
            raise RuntimeError("No calendar feeds available")
        events = sorted((e for group in self.saved.values() for e in group), key=lambda e: e.start)
        return CalendarData(events=events, updated=now.strftime("%H:%M:%S"))

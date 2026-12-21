#!/usr/bin/env bash
# One-time transition from a Pi checkout with live SQLite readings.
set -euo pipefail
umask 077

stop() { printf '%s\n' "$1" >&2; exit 1; }
[[ ${1:-} == --delete-sensors-db ]] || stop "Pass --delete-sensors-db to permanently remove sensors.db and its sidecars."
branch=${2:-perf/live-sensors}
[[ $branch == perf/live-sensors || $branch == main ]] || stop "Expected main or perf/live-sensors."
cd "$(git rev-parse --show-toplevel)"
[[ "$(systemctl show homehub -p WorkingDirectory --value)" == "$PWD" ]] || stop "This is not the homehub service directory."
[[ $(git branch --show-current) == main ]] || stop "Run this upgrade from the Pi's main branch."
target=$(git rev-parse --verify "refs/remotes/origin/$branch^{commit}")
git merge-base --is-ancestor HEAD "$target" || stop "The update is not a fast-forward."
[[ -z $(git ls-tree --name-only "$target" -- sensors.db .env src/database.py) ]] || stop "Unexpected update contents."
git cat-file -e "$target:tools/upgrade-live-sensors.sh"
for ref in MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD rebase-merge rebase-apply; do
    [[ ! -e $(git rev-parse --git-path "$ref") ]] || stop "Another Git operation is in progress."
done

js=src/static/js/constants.js
status=$(git status --porcelain --untracked-files=no)
case "$status" in
    "") ;;
    "DU sensors.db"$'\n'"UU $js"|"UU $js"|" M $js")
        private=$(mktemp -d "$HOME/homehub-private.XXXXXXXX")
        echo "Private settings saved in $private"
        if [[ $status == *"UU $js" ]]; then
            git show ":3:$js" > "$private/constants.js"
            cp "$js" "$private/conflicted.js"
        else
            cp "$js" "$private/constants.js"
        fi
        ;;
    *) stop "Unexpected tracked changes. Nothing updated. Check git status." ;;
esac

# Only resolve the known stash conflicts. Never apply or drop a stash.
if [[ $status == "DU sensors.db"* ]]; then
    git rm -q -f --cached -- sensors.db
fi
if [[ -n $status ]]; then
    git restore --source=HEAD --staged --worktree -- "$js"
fi
[[ -z $(git status --porcelain --untracked-files=no) ]] || stop "Unresolved files remain."
sudo systemctl stop homehub
trap 'sudo systemctl start homehub' EXIT
if [[ $branch == main ]]; then
    git merge --ff-only "$target"
else
    git switch --track "origin/$branch"
fi
[[ $(git rev-parse HEAD) == "$target" ]] || stop "Revision mismatch."
rm -f -- sensors.db sensors.db-wal sensors.db-shm sensors.db-journal
sudo systemctl start homehub
trap - EXIT

base=http://127.0.0.1:8000
curl -fsS --retry 15 --retry-delay 1 --retry-connrefused --max-time 4 "$base/api/config" >/dev/null
for f in clock.js constants.js app.js kiosk.js; do
    curl -fsS "$base/static/js/$f" | cmp - "src/static/js/$f"
done
[[ ! -e sensors.db ]] || stop "The previous service recreated sensors.db."
echo "Dashboard scripts verified. Reload Chromium to finish."

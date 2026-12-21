#!/usr/bin/env bash
# Install as ~/update-homehub.sh. Run as the Pi user, not as root.
set -euo pipefail
umask 077

stop() { printf 'Update stopped. %s\n' "$1" >&2; exit 1; }
trap 'printf "Update failed at line %s. Check the error above.\n" "$LINENO" >&2' ERR

cd "$HOME/home-hub"
[[ $# == 0 ]] || stop "Run this script without arguments."
[[ $(systemctl show homehub -p WorkingDirectory --value) == "$PWD" ]] ||
    stop "The homehub service uses another directory."
[[ $(git branch --show-current) == main ]] || stop "The Pi checkout must be on main."
[[ -x venv/bin/python && -r .env ]] || stop "Check venv/bin/python and .env."

# Never stash, discard, stage or push local edits. Failed stash applications
# can leave unmerged files even when there is no MERGE_HEAD.
changes=$(git status --porcelain --untracked-files=no)
[[ -z $changes ]] || stop "Local edits or conflicts detected. Run git status --short."
for ref in MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD rebase-merge rebase-apply; do
    [[ ! -e $(git rev-parse --git-path "$ref") ]] || stop "Finish the pending Git operation first."
done

echo "Checking origin/main..."
git fetch origin refs/heads/main:refs/remotes/origin/main
target=$(git rev-parse --verify 'refs/remotes/origin/main^{commit}')
git merge-base --is-ancestor HEAD "$target" || stop "Local main cannot fast-forward to origin/main."
for revision in HEAD "$target"; do
    private=$(git ls-tree --name-only "$revision" -- .env google_service_account.json sensors.db)
    [[ -z $private ]] || stop "The checkout or incoming release tracks a private file."
done
sudo -v
git merge --ff-only --no-overwrite-ignore "$target"

# Keep a receipt in the ignored venv so a failed install is retried next time.
python=venv/bin/python
receipt=venv/.homehub-requirements
if ! cmp -s requirements.txt "$receipt"; then
    "$python" -m pip install --disable-pip-version-check -r requirements.txt
    "$python" -m pip check
    cp requirements.txt "$receipt"
fi

# Use the app's .env parser. Never execute .env as shell commands.
port=$("$python" -c 'from src.config import config; print(config.PORT)')
base="http://127.0.0.1:$port"
echo "Restarting homehub..."
sudo systemctl restart homehub
curl -fsS --retry 15 --retry-delay 1 --retry-connrefused --max-time 4 "$base/api/config" >/dev/null
systemctl is-active --quiet homehub
curl -fsS --max-time 5 "$base/" | cmp - src/static/index.html
for file in clock.js constants.js app.js kiosk.js; do
    curl -fsS --max-time 5 "$base/static/js/$file" | cmp - "src/static/js/$file"
done
printf 'Home Hub %s is running. Dashboard files verified.\n' "$(git rev-parse --short HEAD)"
echo "Reload Chromium after frontend changes."

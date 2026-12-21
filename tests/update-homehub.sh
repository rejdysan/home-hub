#!/usr/bin/env bash
# Offline integration test. Only disposable local repositories and test doubles.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
export HOME="$tmp/pi" PATH="$tmp/bin:$PATH"
export GIT_CONFIG_NOSYSTEM=1 GIT_AUTHOR_NAME=Test GIT_AUTHOR_EMAIL=test@example.invalid
export GIT_COMMITTER_NAME=Test GIT_COMMITTER_EMAIL=test@example.invalid
mkdir -p "$tmp/bin" "$HOME" "$tmp/source/src/static/js"
cd "$tmp/source"
git init -q -b main
printf '.env\ngoogle_service_account.json\nvenv/\n' > .gitignore
printf 'test==1\n' > requirements.txt
echo 'index' > src/static/index.html
for file in clock constants app kiosk; do echo "$file" > "src/static/js/$file.js"; done
git add .
git commit -qm initial
git clone -q . "$HOME/home-hub"
echo 'new source' > src/static/js/constants.js
git commit -qam 'update constants'

cd "$HOME/home-hub"
mkdir -p venv/bin
printf 'PRIVATE_TEST_VALUE=untouched\n' > .env
echo 'test key' > google_service_account.json
cp "$root/tools/update-homehub.sh" "$HOME/update-homehub.sh"
cat > "$tmp/bin/systemctl" <<'STUB'
#!/usr/bin/env bash
case "$1" in
    show) pwd ;;
    restart) echo restart >> "$HOME/trace" ;;
    is-active) [[ ! -e "$HOME/inactive" ]] ;;
    *) exit 1 ;;
esac
STUB
cat > "$tmp/bin/sudo" <<'STUB'
#!/usr/bin/env bash
[[ $1 == -v ]] && exit 0
[[ $1 == systemctl ]] || exit 1
exec "$@"
STUB
cat > venv/bin/python <<'STUB'
#!/usr/bin/env bash
case "$1" in
    -c) echo 8000 ;;
    -m) echo "$3" >> "$HOME/trace"; [[ ! -e "$HOME/broken-pip" ]] ;;
    *) exit 1 ;;
esac
STUB
cat > "$tmp/bin/curl" <<'STUB'
#!/usr/bin/env bash
url=${!#}
case "$url" in
    */api/config) echo '{}' ;;
    */) cat src/static/index.html ;;
    */constants.js) if [[ -e "$HOME/stale" ]]; then echo stale; else cat src/static/js/constants.js; fi ;;
    */static/js/*) cat "src/static/js/${url##*/}" ;;
    *) exit 1 ;;
esac
STUB
chmod +x "$tmp"/bin/* venv/bin/python "$HOME/update-homehub.sh"

expect_failure() {
    if "$HOME/update-homehub.sh" >"$HOME/log" 2>&1 || grep -q 'files verified' "$HOME/log"; then
        echo 'Unexpected update success' >&2
        exit 1
    fi
}
echo 'local edits' >> src/static/js/constants.js
expect_failure
grep -q 'local edits' src/static/js/constants.js
git restore src/static/js/constants.js
touch "$HOME/broken-pip"
expect_failure
[[ ! -e venv/.homehub-requirements ]]
[[ $(grep -c '^restart$' "$HOME/trace" || true) == 0 ]]
rm "$HOME/broken-pip"
"$HOME/update-homehub.sh"
[[ $(cat src/static/js/constants.js) == 'new source' ]]
[[ $(cat .env) == 'PRIVATE_TEST_VALUE=untouched' && $(cat google_service_account.json) == 'test key' ]]
[[ -z $(git stash list) ]]
touch "$HOME/stale"
expect_failure
rm "$HOME/stale"
touch "$HOME/inactive"
expect_failure
rm "$HOME/inactive"
"$HOME/update-homehub.sh"
[[ $(grep -c '^install$' "$HOME/trace") == 2 ]]
echo wrong > "$tmp/source/.env"
git -C "$tmp/source" add -f .env
git -C "$tmp/source" commit -qm 'mistakenly tracked private file'
expect_failure
[[ $(cat .env) == 'PRIVATE_TEST_VALUE=untouched' ]]
echo "Updater checks passed."

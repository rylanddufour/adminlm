#!/bin/bash
# AdminLM upgrade watcher (BACKLOG #103).
#
# Two responsibilities:
#
#   (A) Version check — on every tick, write data/version.json with the
#       installed vs available (origin/main) VERSION/HEAD/date so the
#       dashboard's Upgrade page can render a meaningful "Update available"
#       banner without needing `git` inside the streamlit-ui container.
#
#   (B) Upgrade trigger — when streamlit writes data/upgrade-requested,
#       run ~/adminlm/adminlm-upgrade --install --yes, record status + log
#       back into the shared data directory.
#
# Registered as a cron entry by bootstrap.sh:
#     * * * * * /home/.../adminlm/scripts/upgrade-watcher.sh >> /home/.../adminlm/streamlit-ui-stack/data/upgrade-watcher.log 2>&1
#
# Concurrency: we use an exclusive flock around the entire run so a
# long-running upgrade does not race against the next minute's tick.

set -u

ADMINLM_HOME="${ADMINLM_HOME:-$HOME/adminlm}"
DATA_DIR="$ADMINLM_HOME/streamlit-ui-stack/data"
REQUEST_FLAG="$DATA_DIR/upgrade-requested"
STATUS_FILE="$DATA_DIR/upgrade-status.json"
LOG_FILE="$DATA_DIR/upgrade.log"
VERSION_FILE="$DATA_DIR/version.json"
WATCHER_LOG="$DATA_DIR/upgrade-watcher.log"

mkdir -p "$DATA_DIR" 2>/dev/null || exit 0

# Acquire exclusive lock — one run at a time across all cron ticks.
LOCK="/tmp/.adminlm-upgrade-watcher.lock"
exec 9>"$LOCK"
if ! flock -n 9; then
    echo "[$(date -Iseconds)] another upgrade-watcher run is in progress; skipping tick" >> "$WATCHER_LOG"
    exit 0
fi

# ============================================
# (A) Version check — runs every tick
# ============================================
# Reads local + remote (origin/main) version info from the host's git
# checkout (the watcher has direct access; the streamlit-ui container
# does not have git installed). Writes a single JSON blob the page can
# read via the shared ./data mount.
write_version_file() {
    local installed_v="" installed_h="" installed_d="" available_v="" available_h="" available_d="" fetched_at=""

    cd "$ADMINLM_HOME" 2>/dev/null || {
        echo "{\"installed_version\":null,\"installed_head\":null,\"available_version\":null,\"available_head\":null,\"fetched_at\":\"$(date -Iseconds)\",\"error\":\"adminlm home not found\"}" > "$VERSION_FILE" 2>/dev/null
        chmod 644 "$VERSION_FILE" 2>/dev/null || true
        return 0
    }

    installed_v="$(cat VERSION 2>/dev/null | tr -d '\r\n' || true)"
    installed_h="$(git rev-parse --short HEAD 2>/dev/null || true)"
    installed_d="$(git log -1 --format=%cd --date=short 2>/dev/null || true)"

    # Best-effort fetch — never abort the watcher tick on offline.
    git fetch origin main --quiet 2>/dev/null || true

    available_v="$(git show origin/main:VERSION 2>/dev/null | tr -d '\r\n' || true)"
    available_h="$(git rev-parse --short origin/main 2>/dev/null || true)"
    available_d="$(git log -1 --format=%cd --date=short origin/main 2>/dev/null || true)"

    fetched_at="$(date -Iseconds)"

    # JSON-escape any embedded " or \ in values (basic; VERSIONs are
    # semver so this is mostly belt-and-braces).
    json_escape() { printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'; }

    cat > "$VERSION_FILE" <<EOF
{"installed_version":"$(json_escape "$installed_v")","installed_head":"$(json_escape "$installed_h")","installed_date":"$(json_escape "$installed_d")","available_version":"$(json_escape "$available_v")","available_head":"$(json_escape "$available_h")","available_date":"$(json_escape "$available_d")","fetched_at":"$fetched_at"}
EOF
    chmod 644 "$VERSION_FILE" 2>/dev/null || true
}
write_version_file

# ============================================
# (B) Upgrade trigger — only when requested
# ============================================

# Already running? Read status and skip — do NOT start a second upgrade.
if [ -f "$STATUS_FILE" ]; then
    current_state=$(grep -oE '"state":[[:space:]]*"[a-z_]+"' "$STATUS_FILE" 2>/dev/null | head -1 | sed 's/.*"state":[[:space:]]*"\([^"]*\)".*/\1/')
    if [ "$current_state" = "running" ]; then
        echo "[$(date -Iseconds)] upgrade already in progress; skipping tick" >> "$WATCHER_LOG"
        exit 0
    fi
fi

# No request? Nothing to do.
[ -f "$REQUEST_FLAG" ] || exit 0

# Read the requested target version (best-effort). The page may set
# REQUESTED_VERSION in the flag file as a single line of JSON, or the
# file may be empty — both are fine; the helper ignores extra args.
REQUESTED_VERSION=""
if [ -s "$REQUEST_FLAG" ]; then
    REQUESTED_VERSION=$(grep -oE '"version":[[:space:]]*"[^"]+"' "$REQUEST_FLAG" 2>/dev/null \
        | head -1 | sed 's/.*"version":[[:space:]]*"\([^"]*\)".*/\1/')
fi

STARTED_AT="$(date -Iseconds)"
echo "[$STARTED_AT] upgrade requested (target=${REQUESTED_VERSION:-any})" >> "$WATCHER_LOG"

# Atomically take ownership of the request and write initial status.
mv -f "$REQUEST_FLAG" "${REQUEST_FLAG}.claimed.$$" 2>/dev/null \
    && REQUEST_FLAG="${REQUEST_FLAG}.claimed.$$" \
    || REQUEST_FLAG=""

# Truncate the per-upgrade log file.
: > "$LOG_FILE" 2>/dev/null || true
chmod 644 "$LOG_FILE" 2>/dev/null || true

# Write initial status.
INSTALLED_BEFORE=""
if [ -f "$ADMINLM_HOME/VERSION" ]; then
    INSTALLED_BEFORE=$(cat "$ADMINLM_HOME/VERSION" 2>/dev/null | tr -d '\r' || echo "")
fi
INITIAL_VERSION="$INSTALLED_BEFORE"
if [ -n "$REQUESTED_VERSION" ]; then
    INITIAL_VERSION="$REQUESTED_VERSION"
fi

cat > "$STATUS_FILE" <<EOF
{"state": "running", "started_at": "$STARTED_AT", "finished_at": null, "exit_code": null, "version": "$INITIAL_VERSION", "requested_version": "$REQUESTED_VERSION", "log_file": "upgrade.log"}
EOF
chmod 644 "$STATUS_FILE" 2>/dev/null || true

# Run the helper. Stream stdout/stderr into BOTH the watcher log and the
# user-visible upgrade log so the dashboard page can tail it.
(
    cd "$ADMINLM_HOME" || exit 1
    if [ -x "$ADMINLM_HOME/adminlm-upgrade" ]; then
        "$ADMINLM_HOME/adminlm-upgrade" --install --yes 2>&1
    else
        echo "ERROR: $ADMINLM_HOME/adminlm-upgrade is missing or not executable" >&2
        exit 5
    fi
) >> "$LOG_FILE" 2>&1
HELPER_RC=$?

# Re-read version so the post-upgrade state reflects the new HEAD.
write_version_file

FINISHED_AT="$(date -Iseconds)"
NEW_VERSION=""
if [ -f "$ADMINLM_HOME/VERSION" ]; then
    NEW_VERSION=$(cat "$ADMINLM_HOME/VERSION" 2>/dev/null | tr -d '\r' || echo "")
fi
NEW_STATE="done"
if [ "$HELPER_RC" -ne 0 ]; then
    NEW_STATE="failed"
fi

cat > "$STATUS_FILE" <<EOF
{"state": "$NEW_STATE", "started_at": "$STARTED_AT", "finished_at": "$FINISHED_AT", "exit_code": $HELPER_RC, "version": "$NEW_VERSION", "requested_version": "$REQUESTED_VERSION", "log_file": "upgrade.log"}
EOF
chmod 644 "$STATUS_FILE" 2>/dev/null || true

echo "[$FINISHED_AT] upgrade finished: state=$NEW_STATE exit=$HELPER_RC version=$NEW_VERSION" >> "$WATCHER_LOG"

# Clear the claimed request flag so the page must ask again for next time.
if [ -n "$REQUEST_FLAG" ] && [ -f "$REQUEST_FLAG" ]; then
    rm -f "$REQUEST_FLAG" 2>/dev/null || true
fi

exit 0

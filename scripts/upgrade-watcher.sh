#!/bin/bash
# AdminLM upgrade watcher (BACKLOG #103).
#
# Polls the streamlit-ui shared data directory for an upgrade-request
# flag written by the dashboard's Upgrade page. When the flag is present,
# runs ~/adminlm/adminlm-upgrade --install --yes non-interactively and
# records status + output so the page can render progress.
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
WATCHER_LOG="$DATA_DIR/upgrade-watcher.log"

mkdir -p "$DATA_DIR" 2>/dev/null || exit 0

# Acquire exclusive lock — one run at a time across all cron ticks.
LOCK="/tmp/.adminlm-upgrade-watcher.lock"
exec 9>"$LOCK"
if ! flock -n 9; then
    echo "[$(date -Iseconds)] another upgrade-watcher run is in progress; skipping tick" >> "$WATCHER_LOG"
    exit 0
fi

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

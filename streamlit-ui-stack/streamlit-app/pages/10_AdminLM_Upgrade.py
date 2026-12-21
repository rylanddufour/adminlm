# pages/10_AdminLM_Upgrade.py — admin-only AdminLM upgrade page (BACKLOG #103).
#
# Lets the admin check for updates and click a single button to apply them.
# Implementation follows the Hermes Desktop upgrade UX the customer asked
# for: a notice on the dashboard, one-click upgrade, live progress.
#
# Architecture (Pattern D — shared volume + host-side watcher):
#   * This page reads version info by running `git rev-parse` inside the
#     streamlit container's copy of the AdminLM source. The AdminLM repo
#     is mounted read-only into the streamlit-ui-stack container, so this
#     is safe and side-effect-free.
#   * When the admin clicks "Upgrade now", we write a request flag into
#     /home/adminlm/streamlit-ui-stack/data/upgrade-requested. That mount
#     is shared with the host (see docker-compose.yml).
#   * A host-side cron entry runs scripts/upgrade-watcher.sh every minute.
#     The watcher picks up the flag, runs ~/adminlm/adminlm-upgrade
#     --install --yes, and writes upgrade-status.json + upgrade.log.
#   * This page polls the status file + log file and renders progress.
#
# MVP scope (admin-only, no per-operator profile gating): the existing
# require_auth() gate is the only authorization. It_admin / operator /
# viewer role separation is BACKLOG #103 phase 2.

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import streamlit as st

from auth import require_auth, render_logout_button
from theme import (
    ADMINLM_FAVICON,
    apply_theme,
    cyberpunk_title,
    page_header,
    section_header,
)

st.set_page_config(
    page_title="Upgrade — AdminLM",
    page_icon=ADMINLM_FAVICON,
    layout="wide",
)

if not require_auth():
    st.stop()

apply_theme()

# Theme + sidebar ---------------------------------------------------------
cyberpunk_title("AdminLM Upgrade", "upgrade")
render_logout_button()
st.caption(
    "Check for AdminLM updates and apply them. The watcher polls every minute; "
    "an upgrade typically starts within 30–60 seconds of clicking the button."
)

# Paths inside the streamlit-ui container. The streamlit-ui-stack compose
# mount maps ./streamlit-ui-stack/data (host) -> /data/streamlit-ui (container,
# read-write). That's where the host-side upgrade-watcher.sh writes
# version.json + upgrade-status.json + upgrade.log. We never invoke git from
# inside this container (no git binary); all git work happens on the host.
# Override ADMINLM_DATA_DIR if the mount path differs.
DATA_DIR = Path(os.environ.get("ADMINLM_DATA_DIR", "/data/streamlit-ui"))
REQUEST_FLAG = DATA_DIR / "upgrade-requested"
STATUS_FILE = DATA_DIR / "upgrade-status.json"
VERSION_FILE = DATA_DIR / "version.json"
LOG_FILE = DATA_DIR / "upgrade.log"


# Version helpers ---------------------------------------------------------

def _read_json(path: Path) -> dict:
    """Return parsed JSON, or {} on missing/unreadable file.

    Never raises. A missing version file is normal for the first ~60s after
    a fresh install (before the watcher's first cron tick) — the page must
    still render something meaningful.
    """
    if not path.exists():
        return {}
    try:
        raw = path.read_text(encoding="utf-8", errors="replace").strip()
        return json.loads(raw) if raw else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _fmt(value, fallback: str = "(unknown)") -> str:
    if value is None or value == "":
        return fallback
    return str(value)


def _read_log_tail(max_bytes: int = 16_000) -> str:
    if not LOG_FILE.exists():
        return ""
    try:
        size = LOG_FILE.stat().st_size
        with LOG_FILE.open("rb") as f:
            if size > max_bytes:
                f.seek(size - max_bytes)
                _ = f.readline()  # discard partial line
            data = f.read()
        return data.decode("utf-8", errors="replace")
    except OSError:
        return ""


# UI ---------------------------------------------------------------------

section_header("Version status")

# Read what the host-side upgrade-watcher.sh wrote on its last cron tick.
# version.json is refreshed once per minute (whether or not an upgrade is
# requested), so we never run git from inside the streamlit container.
version_info = _read_json(VERSION_FILE)

installed_version = version_info.get("installed_version") or ""
installed_head = version_info.get("installed_head") or ""
installed_date = version_info.get("installed_date") or ""
available_version = version_info.get("available_version") or ""
available_head = version_info.get("available_head") or ""
available_date = version_info.get("available_date") or ""
fetched_at = version_info.get("fetched_at") or ""
version_error = version_info.get("error") or ""

col_v1, col_v2, col_refresh = st.columns([3, 3, 1])
with col_v1:
    st.markdown("**Installed**")
    st.code(
        f"VERSION : {_fmt(installed_version)}\n"
        f"HEAD    : {_fmt(installed_head)}\n"
        f"Date    : {_fmt(installed_date)}",
        language="text",
    )
with col_v2:
    st.markdown("**Available (origin/main)**")
    st.code(
        f"VERSION : {_fmt(available_version, '(unable to fetch)')}\n"
        f"HEAD    : {_fmt(available_head)}\n"
        f"Date    : {_fmt(available_date)}",
        language="text",
    )
with col_refresh:
    if fetched_at:
        st.caption(f"Last fetch:\n{fetched_at}")
    if st.button("Refresh", key="refresh_versions", help="Re-check on next watcher tick (≤60s)"):
        st.info("Refresh requested. The watcher ticks once per minute; wait ≤60s then refresh this page.")
        time.sleep(2)
        st.rerun()

status = _read_json(STATUS_FILE)
state = status.get("state", "idle")

# Banner — what's the upgrade story right now?
if state == "running":
    st.info(f"⏳ Upgrade in progress (started {status.get('started_at', '?')}). The host watcher is running.")
elif state == "done":
    finished = status.get("finished_at") or "(unknown time)"
    ver = status.get("version") or "(unknown version)"
    st.success(f"✅ Upgrade complete at {finished}. Now running VERSION {ver}.")
elif state == "failed":
    finished = status.get("finished_at") or "(unknown time)"
    rc = status.get("exit_code")
    st.error(f"❌ Upgrade failed at {finished} (exit {rc}). See the log below for details.")
else:
    # Idle — derive the banner from version.json (no git in container).
    if version_error:
        st.error(f"❌ Version check failed: {version_error}")
    elif not fetched_at:
        st.info("ℹ️ Waiting for the host watcher to populate version.json (≤60s after install).")
    elif installed_version and available_version and installed_version == available_version and installed_head == available_head:
        st.success(f"✅ Up to date (VERSION {installed_version}).")
    elif installed_head == available_head and installed_head:
        st.info(f"ℹ️ Installed matches origin/main (VERSION {installed_version}).")
    elif not available_version or not available_head:
        st.warning("⚠️ Could not reach origin/main. Check network connectivity on the host.")
    else:
        st.warning(
            f"⚠️ Update available: VERSION {installed_version or '(unknown)'} → {available_version or '(unknown)'}, "
            f"HEAD {installed_head or '(unknown)'} → {available_head or '(unknown)'}."
        )

section_header("Apply upgrade")

st.write(
    "Click **Upgrade now** to request the upgrade. The host's `upgrade-watcher.sh` "
    "picks up the request within a minute, runs the upgrade, and updates the "
    "status + log below. Refresh this page after the run to see the new VERSION."
)

# Disable the button while a run is already underway.
button_disabled = (state == "running")

# Confirmation gate — second click to actually fire.
if "upgrade_confirmed" not in st.session_state:
    st.session_state.upgrade_confirmed = False

col_a, col_b = st.columns([1, 1])
with col_a:
    if not st.session_state.upgrade_confirmed:
        if st.button(
            "Upgrade now",
            type="primary",
            disabled=button_disabled,
            key="upgrade_arm",
            help="Click once to arm the upgrade. Click again to confirm.",
        ):
            st.session_state.upgrade_confirmed = True
            st.rerun()
    else:
        if st.button(
            "⚠️ Confirm — apply upgrade to this AdminLM host",
            type="primary",
            disabled=button_disabled,
            key="upgrade_confirm",
        ):
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            target_version = available_version or installed_version or ""
            from datetime import datetime, timezone
            payload = {
                "requested_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "requested_by": st.session_state.get("user", "unknown"),
                "version": target_version,
            }
            REQUEST_FLAG.write_text(json.dumps(payload), encoding="utf-8")
            try:
                from loki_logger import log_event
                log_event("streamlit", {
                    "event": "adminlm_upgrade_requested",
                    "user_id": st.session_state.get("user_id"),
                    "username": st.session_state.get("user"),
                    "requested_version": target_version,
                })
            except Exception:
                pass
            st.session_state.upgrade_confirmed = False
            st.success(f"Upgrade request sent to the host watcher. Target VERSION: {target_version or '(latest)'}. This page will refresh in a few seconds…")
            time.sleep(2)
            st.rerun()

with col_b:
    if st.session_state.upgrade_confirmed:
        if st.button("Cancel", key="upgrade_cancel"):
            st.session_state.upgrade_confirmed = False
            st.rerun()

# Live log ---------------------------------------------------------------

section_header("Live log")

log_placeholder = st.empty()
log_placeholder.code(_read_log_tail() or "(no log output yet)", language="text")

# If a run is in progress, gently auto-refresh so the log feels live.
if state == "running":
    time.sleep(3)
    st.rerun()

# Footer note ------------------------------------------------------------

st.caption(
    "Upgrade is non-interactive. The host's `~/adminlm/adminlm-upgrade` helper "
    "preserves API_SERVER_KEY, provider credentials, and locally-installed "
    "configurations. A clean re-run of bootstrap is reversible via "
    "`~/adminlm/adminlm-upgrade --rollback`."
)

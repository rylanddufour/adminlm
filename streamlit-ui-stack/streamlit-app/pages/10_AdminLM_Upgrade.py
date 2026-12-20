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
import subprocess
import time
from datetime import datetime, timezone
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

# Paths inside the streamlit-ui container. The AdminLM source lives at
# /home/adminlm (compose mount). The shared data dir is the bridge to the
# host's upgrade-watcher.sh.
ADMINLM_HOME = Path(os.environ.get("ADMINLM_HOME", "/home/adminlm"))
DATA_DIR = ADMINLM_HOME / "streamlit-ui-stack" / "data"
REQUEST_FLAG = DATA_DIR / "upgrade-requested"
STATUS_FILE = DATA_DIR / "upgrade-status.json"
LOG_FILE = DATA_DIR / "upgrade.log"


# Version helpers ---------------------------------------------------------

def _run_git(*args: str, cwd: Path | None = None) -> str:
    """Run a git command and return stdout, or '' on any error.

    Streamlit should never raise out of this helper; a missing repo, a
    failed fetch, or an unreadable ref all collapse to "".
    """
    try:
        result = subprocess.run(
            ("git",) + args,
            cwd=str(cwd or ADMINLM_HOME),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass
    return ""


@st.cache_data(ttl=300)
def _versions() -> tuple[str, str, str, str, str, str]:
    """Return (installed_version, installed_head, installed_date,
    available_version, available_head, available_date).

    Cached 5 minutes so opening the page is fast. A Refresh button below
    invalidates the cache.
    """
    installed_version = ""
    version_path = ADMINLM_HOME / "VERSION"
    if version_path.exists():
        installed_version = version_path.read_text(encoding="utf-8", errors="replace").strip()

    installed_head = _run_git("rev-parse", "--short", "HEAD")
    installed_date = _run_git("log", "-1", "--format=%cd", "--date=short")

    # Best-effort fetch. Never crash the page if offline.
    _run_git("fetch", "origin", "main")

    available_version = _run_git("show", "origin/main:VERSION")
    available_head = _run_git("rev-parse", "--short", "origin/main")
    available_date = _run_git("log", "-1", "--format=%cd", "--date=short", "origin/main")

    return installed_version, installed_head, installed_date, available_version, available_head, available_date


def _read_status() -> dict:
    if not STATUS_FILE.exists():
        return {"state": "idle", "started_at": None, "finished_at": None,
                "exit_code": None, "version": None, "requested_version": None}
    try:
        raw = STATUS_FILE.read_text(encoding="utf-8", errors="replace").strip()
        return json.loads(raw) if raw else {"state": "idle"}
    except (json.JSONDecodeError, OSError):
        return {"state": "idle", "error": "status file unreadable"}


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

installed_version, installed_head, installed_date, available_version, available_head, available_date = _versions()

col_v1, col_v2, col_refresh = st.columns([3, 3, 1])
with col_v1:
    st.markdown("**Installed**")
    st.code(
        f"VERSION : {installed_version or '(unknown)'}\n"
        f"HEAD    : {installed_head or '(unknown)'}\n"
        f"Date    : {installed_date or '(unknown)'}",
        language="text",
    )
with col_v2:
    st.markdown("**Available (origin/main)**")
    st.code(
        f"VERSION : {available_version or '(unable to fetch)'}\n"
        f"HEAD    : {available_head or '(unknown)'}\n"
        f"Date    : {available_date or '(unknown)'}",
        language="text",
    )
with col_refresh:
    if st.button("Refresh", key="refresh_versions", help="Re-check origin/main"):
        st.cache_data.clear()
        st.rerun()

status = _read_status()
state = status.get("state", "idle")

# Banner — what's the upgrade story right now?
if state == "running":
    st.info(f"⏳ Upgrade in progress (started {status.get('started_at', '?')}). The host watcher runs every minute.")
elif state == "done":
    finished = status.get("finished_at") or "(unknown time)"
    ver = status.get("version") or "(unknown version)"
    st.success(f"✅ Upgrade complete at {finished}. Now running VERSION {ver}.")
elif state == "failed":
    finished = status.get("finished_at") or "(unknown time)"
    rc = status.get("exit_code")
    st.error(f"❌ Upgrade failed at {finished} (exit {rc}). See the log below for details.")
else:
    if installed_version and available_version and installed_version == available_version and installed_head == available_head:
        st.success(f"✅ Up to date (VERSION {installed_version}).")
    elif not available_version or available_head == "":
        st.warning("⚠️ Could not reach origin/main. Check network connectivity on the host.")
    elif installed_head == available_head:
        st.info(f"ℹ️ Installed matches origin/main (VERSION {installed_version}).")
    else:
        st.warning(f"⚠️ Update available: VERSION {installed_version or '(unknown)'} → {available_version or '(unknown)'}, "
                   f"HEAD {installed_head or '(unknown)'} → {available_head or '(unknown)'}.")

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

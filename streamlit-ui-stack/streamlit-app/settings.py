# settings.py
# Load backend URLs + customer name from environment variables,
# with operator-editable overrides from the ui_settings table.
#
# Two groups of URLs:
#   - Backend URLs (used for /health probes, container-to-container):
#     hermes_url, kb_url, inventory_url, loki_url, ansible_runner_url.
#   - Quick Links (browser-facing, host-IP):
#     open_hermes_url, open_grafana_url, open_kb_url, open_inventory_url.
#
# Both groups persist in ui_settings. Health probes use Backend URLs
# (docker-internal hostnames). The Home page's Quick Links buttons
# use the Quick Links group (host IP) so the operator can click them
# and open the service in their browser.
#
# v1.0 customer stack sets these in docker-compose.yml. The Settings
# page can override any URL via the ui_settings table; those
# overrides take precedence over env.

from __future__ import annotations

import os
from dataclasses import dataclass


def _overrides() -> dict[str, str]:
    try:
        from db import get_ui_settings
        return get_ui_settings()
    except Exception:
        return {}


@dataclass(frozen=True)
class Settings:
    # Identity
    customer_name: str
    admin_username: str
    # Backend URLs (used for /health probes, container-to-container)
    hermes_url: str
    kb_url: str
    inventory_url: str
    loki_url: str
    prometheus_url: str
    grafana_url: str
    ansible_runner_url: str
    infisical_url: str
    # Quick Links (browser-facing, host IP)
    open_hermes_url: str
    open_grafana_url: str
    open_kb_url: str
    open_inventory_url: str

    @property
    def backends(self) -> list[tuple[str, str, str]]:
        """List of (display_name, base_url, health_path) for the health probe.

        Uses Backend URLs (container-internal hostnames), NOT the
        Quick Links group. Each backend declares its own `health_path`
        suffix because the convention varies across services:
        - /health (most apps; includes ansible-runner, kb-mcp, etc. — many
          return 404/302 but `_check_one` treats any HTTP response as reachable)
        - /-/ready (Prometheus 2.x; returns 200 when ready to serve)
        - /api/health (Grafana; returns 200 with build info)
        - /api/status (the customer secret vault; returns 200 once the
          vault has completed its first-boot setup)

        Prometheus and Grafana declare their own readiness endpoints.
        """
        return [
            ("AI Agent Service", self.hermes_url, "/health"),
            ("Knowledge Base Service", self.kb_url, "/health"),
            ("Inventory Service", self.inventory_url, "/health"),
            ("Logging Service", self.loki_url, "/health"),
            ("Metric Service", self.prometheus_url, "/-/ready"),
            ("Dashboard Service", self.grafana_url, "/api/health"),
            ("Config Mgmt Service", self.ansible_runner_url, "/health"),
            ("Secrets Vault Service", self.infisical_url, "/api/status"),
        ]

    @property
    def quicklinks(self) -> list[tuple[str, str]]:
        """List of (label, url) for the Home page Quick Links buttons.

        Uses the Quick Links group (browser-facing, host IP).
        """
        return [
            ("Open AI Agent Service", self.open_hermes_url),
            ("Open Dashboard Service", self.open_grafana_url),
            ("Open Knowledge Base Service", self.open_kb_url),
            ("Open Inventory Service", self.open_inventory_url),
        ]


def _env_or(key: str, default: str) -> str:
    """Read from env, then ui_settings override, then default.
    Empty override is treated as "use env default" (matches the
    Settings page's "Reset to default" UX)."""
    o = _overrides().get(key)
    if o is not None and o != "":
        return o
    return os.environ.get(key, default)


def load() -> Settings:
    return Settings(
        customer_name=_env_or(
            "ADMINLM_CUSTOMER_NAME", "dufour-int",
        ),
        admin_username=_env_or(
            "STREAMLIT_ADMIN_USERNAME", "admin",
        ),
        # Backend URLs (container-to-container, /health probes).
        hermes_url=_env_or(
            "HERMES_URL", "http://host.docker.internal:9119",
        ),
        kb_url=_env_or(
            "KB_MCP_URL", "http://kb-mcp:8002",
        ),
        inventory_url=_env_or(
            "INVENTORY_MCP_URL", "http://inventory-mcp:8001",
        ),
        loki_url=_env_or(
            "LOKI_URL", "http://loki:3100",
        ),
        prometheus_url=_env_or(
            "PROMETHEUS_URL", "http://prometheus:9090",
        ),
        ansible_runner_url=_env_or(
            "ANSIBLE_RUNNER_URL", "http://adminlm-ansible-runner:8000",
        ),
        grafana_url=_env_or(
            "GRAFANA_URL", "http://grafana:3000",
        ),
        infisical_url=_env_or(
            "INFISICAL_URL", "http://infisical:8090",
        ),
        # Quick Links (browser-facing, host IP). Defaults point at
        # the same host IP the operator types into the Settings page
        # most often. Override per field if a service is on a
        # different host.
        open_hermes_url=_env_or(
            "OPEN_HERMES_URL", "http://192.168.0.220:9119",
        ),
        open_grafana_url=_env_or(
            "OPEN_GRAFANA_URL", "http://192.168.0.220:3000",
        ),
        open_kb_url=_env_or(
            "OPEN_KB_URL", "http://192.168.0.220:8002",
        ),
        open_inventory_url=_env_or(
            "OPEN_INVENTORY_URL", "http://192.168.0.220:8001",
        ),
    )


# ---- Editable field registry ----
# The Settings page uses this to render form fields. Each field has
# a `group` key ("Backend URLs" or "Quick Links") so the page can
# split them into two sections.

EDITABLE_FIELDS: list[dict] = [
    # --- Backend URLs (used for /health probes) ---
    {
        "key": "HERMES_URL",
        "group": "Backend URLs",
        "label": "Hermes Dashboard",
        "default": "http://host.docker.internal:9119",
        "help": "Internal URL for the /health probe. Should be "
                "docker-reachable (e.g. http://host.docker.internal:9119 "
                "or http://hermes:9119 on the monitoring network).",
    },
    {
        "key": "GRAFANA_URL",
        "group": "Backend URLs",
        "label": "Grafana",
        "default": "http://grafana:3000",
        "help": "Internal URL for the /health probe. "
                "Container-internal; usually http://grafana:3000.",
    },
    {
        "key": "KB_MCP_URL",
        "group": "Backend URLs",
        "label": "KB MCP",
        "default": "http://kb-mcp:8002",
        "help": "Internal URL for the /health probe. Container-internal.",
    },
    {
        "key": "INVENTORY_MCP_URL",
        "group": "Backend URLs",
        "label": "Inventory MCP",
        "default": "http://inventory-mcp:8001",
        "help": "Internal URL for the /health probe. Container-internal.",
    },
    {
        "key": "LOKI_URL",
        "group": "Backend URLs",
        "label": "Loki",
        "default": "http://loki:3100",
        "help": "Internal URL for the /health probe. Container-internal.",
    },
    {
        "key": "PROMETHEUS_URL",
        "group": "Backend URLs",
        "label": "Prometheus",
        "default": "http://prometheus:9090",
        "help": "Internal URL for the /-/ready probe. Container-internal; "
                "usually http://prometheus:9090. Note: the Home page probes "
                "this URL at /-/ready (Prometheus's readiness endpoint).",
    },
    {
        "key": "ANSIBLE_RUNNER_URL",
        "group": "Backend URLs",
        "label": "Ansible Runner",
        "default": "http://adminlm-ansible-runner:8000",
        "help": "Internal URL for the /health probe. Container-internal.",
    },
    {
        "key": "INFISICAL_URL",
        "group": "Backend URLs",
        "label": "Infisical (Secret Store)",
        "default": "http://infisical:8090",
        "help": "Internal URL for the customer secret store, used by the "
                "Secrets page. Container-internal; reachable because "
                "streamlit-ui is attached to the `infisical` Docker network. "
                "Listing and viewing use a read-only operator token; "
                "creating, editing and deleting escalate to the admin token "
                "automatically, so you never handle it directly.",
    },
    # --- Quick Links (browser-facing, host IP) ---
    {
        "key": "OPEN_HERMES_URL",
        "group": "Quick Links",
        "label": "AI Agent Service (browser)",
        "default": "http://192.168.0.220:9119",
        "help": "URL the operator clicks from the Home page. "
                "Should be the host IP (or external DNS) so the "
                "browser can reach it. Example: http://192.168.0.220:9119.",
    },
    {
        "key": "OPEN_GRAFANA_URL",
        "group": "Quick Links",
        "label": "Dashboard Service (browser)",
        "default": "http://192.168.0.220:3000",
        "help": "Browser-facing Dashboard Service URL. Example: http://192.168.0.220:3000.",
    },
    {
        "key": "OPEN_KB_URL",
        "group": "Quick Links",
        "label": "Knowledge Base Service (browser)",
        "default": "http://192.168.0.220:8002",
        "help": "Browser-facing Knowledge Base Service URL. Example: http://192.168.0.220:8002.",
    },
    # --- Identity ---
    {
        "key": "ADMINLM_CUSTOMER_NAME",
        "group": "Identity",
        "label": "Customer name",
        "default": "dufour-int",
        "help": "Display name shown in the sidebar and at the top of every page.",
    },
    {
        "key": "STREAMLIT_ADMIN_USERNAME",
        "group": "Identity",
        "label": "Admin username",
        "default": "admin",
        "help": "Login username for the streamlit UI.",
    },
]

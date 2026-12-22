# AdminLM GitHub Labels

Labels applied on `rylanddufour/adminlm` as of 2026-12-17. Created via the
GitHub REST API; verified by listing the repo's labels. Use these to filter
and triage issues by priority, component, and state.

## Type (GitHub defaults — already on the repo)

| Label | Color | Use for |
|---|---|---|
| `bug` | red | Defect in code, config, or behavior |
| `enhancement` | light blue | New capability or request |
| `documentation` | blue | Docs-only change |
| `duplicate` | gray | Closes a duplicate issue |
| `invalid` | yellow | Doesn't seem right |
| `question` | purple | Needs clarification |
| `wontfix` | white | Will not be worked on |

The bug-report template auto-applies `bug` on creation; reviewers add the
rest during triage.

## Priority (custom)

| Label | Color | Use for |
|---|---|---|
| `priority: high` | `#b60205` | Blocks a customer or operator |
| `priority: medium` | `#d93f0b` | Should fix soon |
| `priority: low` | `#0e8a16` | Nice to have |

## Area (custom)

| Label | Description |
|---|---|
| `area: bootstrap` | `bootstrap.sh` |
| `area: streamlit-ui` | `streamlit-ui-stack` |
| `area: prometheus` | Prometheus config / scrape jobs |
| `area: grafana` | Grafana dashboards / provisioning |
| `area: loki` | Loki / Promtail / Alloy log pipeline |
| `area: infisical` | `infisical-stack` / `infisical-mcp` |
| `area: kb-stack` | `kb-stack` (knowledge base) |
| `area: inventory-stack` | `inventory-stack` |
| `area: ansible` | `adminlm-ansible-stack` |
| `area: docs` | `docs/` folder |
| `area: ci` | CI / GitHub Actions |

## Status (custom)

| Label | Color | Use for |
|---|---|---|
| `status: needs-triage` | `#ededed` | Just filed, not yet reviewed |
| `status: in-progress` | `#fef2c0` | Active work — branch linked |
| `status: blocked` | `#b60205` | Waiting on something — comment why |
| `status: ready-for-review` | `#0e8a16` | PR open, awaiting review |

## Cross-references

- **Issue → BACKLOG row:** in the bug-report body, `BACKLOG row (if any): #NNN`
- **BACKLOG row → issue:** in the row's Related section, `GitHub: #NN`
- **PR auto-close:** `Fixes #NN` in a commit/PR body closes the issue on merge

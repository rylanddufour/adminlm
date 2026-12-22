# AdminLM GitHub Labels

Apply these labels on the repo via **Settings → Labels → New label** (or use
the `gh label create` command once `gh` auth is available). The bug-report
template references `bug` and `status: needs-triage`; the rest are conventions
the team applies during triage.

## Type

| Label | Color | Description |
|---|---|---|
| `bug` | `#d73a4a` | Defect in code, config, or behavior |
| `feature` | `#a2eeef` | New capability |
| `enhancement` | `#84b6eb` | Improvement to existing capability |
| `docs` | `#0075ca` | Documentation-only change |
| `chore` | `#cfd3d7` | Tooling, deps, refactor with no behavior change |

## Priority

| Label | Color | Description |
|---|---|---|
| `priority: high` | `#b60205` | Blocks a customer or operator |
| `priority: medium` | `#d93f0b` | Should fix soon |
| `priority: low` | `#0e8a16` | Nice to have |

## Area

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

## Status

| Label | Description |
|---|---|
| `status: needs-triage` | Just filed, not yet reviewed |
| `status: in-progress` | Active work — branch linked |
| `status: blocked` | Waiting on something — comment what's needed |
| `status: ready-for-review` | PR open, awaiting review |

## Origin

| Label | Description |
|---|---|
| `customer-disclosed` | Surfaced from a customer install — internal label, do not use as intake channel |

## Notes

- **Issue → BACKLOG row linkage** lives in the issue body, not a label. Use
  `BACKLOG row (if any): #NNN` from the bug template as the canonical pointer.
- **BACKLOG row → issue linkage** lives in the BACKLOG.md row — add
  `**GitHub:** #NN` to the row's "Related:" section when an issue exists.
- **`good first issue`** label can be added later when the project is open to
  outside contributors; not enabled today.

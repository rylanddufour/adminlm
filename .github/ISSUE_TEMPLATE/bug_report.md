---
name: Bug report
about: Report a defect in AdminLM bootstrap, services, or configuration
title: "[BUG] "
labels: ["bug", "status: needs-triage"]
assignees: []
---

## Summary

<!-- One sentence: what's broken? -->

## Steps to Reproduce

1.
2.
3.

## Expected Behavior

<!-- What should happen -->

## Actual Behavior

<!-- What actually happens -->

## Environment

- AdminLM version (`cat ~/adminlm/VERSION`):
- Host OS / distro (`cat /etc/os-release`):
- Deployment mode (single-VM / multi-host / customer install / lab test):
- Component affected — pick one or more:
  - [ ] `bootstrap.sh`
  - [ ] `streamlit-ui-stack`
  - [ ] `prometheus` (scrape config / targets)
  - [ ] `grafana` (dashboards / provisioning)
  - [ ] `loki` / `promtail` / `alloy` (log pipeline)
  - [ ] `infisical-stack` / `infisical-mcp`
  - [ ] `kb-stack` (knowledge base)
  - [ ] `inventory-stack`
  - [ ] `adminlm-ansible-stack`
  - [ ] `docs/` (documentation only)
  - [ ] other:
- Reproduction frequency (always / intermittent / once):

## Error Output

<!-- Paste relevant logs, stack traces, or `docker compose logs <service>` output. Trim to the relevant lines — full container logs are in Loki at job=`<service>`. -->

```
```

## Workaround

<!-- If you found one, describe it. If none, write "None." -->

## Related

- BACKLOG row (if any): <!-- `#NNN` from BACKLOG.md, or N/A -->
- Related issue: <!-- `#NN` or N/A -->
- First observed (date or commit SHA):
- Customer-disclosed? (yes / no): <!-- if yes, which install — Ryland's gstack-iac / customer box / etc. -->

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
- Severity — pick one:
  - [ ] **Blocker** — customer cannot use AdminLM; install/upgrade broken; data loss
  - [ ] **Major** — feature broken; workaround exists; affects most installs
  - [ ] **Minor** — edge case; cosmetic; affects small subset
  - [ ] **Cosmetic** — typo / wording / docs

## Error Output

<!-- Paste relevant logs, stack traces, or `docker compose logs <service>` output. Trim to the relevant lines — full container logs are in Loki at job=`<service>`. -->

```
```

## Workaround

<!-- If you found one, describe it. If none, write "None." -->

## Acceptance Criteria

<!-- What proves the bug is fixed. 3-5 testable bullets. Engineer uses these to know when they're done. -->
<!-- Reference: the 9-step verification checklist in the `e2e-vm-deployment-testing` skill is the gold standard for end-to-end checks. -->

1.
2.
3.
4.

## Proposed Fix (optional)

<!-- If you have a sense of the fix, sketch it here. Otherwise leave blank and the engineer will propose one. -->
<!-- For multi-option fixes, list "Approach A" / "Approach B" with trade-offs — Ryland picks one at sign-off. -->

## Related

- BACKLOG row (if any): <!-- `#NNN` from BACKLOG.md, or N/A -->
- Related issue: <!-- `#NN` or N/A -->
- First observed (date or commit SHA):
- Customer-disclosed? (yes / no): <!-- if yes, which install — Ryland's gstack-iac / customer box / etc. -->

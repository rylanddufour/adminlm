---
name: Feature request
about: Propose a new AdminLM capability or improvement
title: "[FEATURE] "
labels: ["enhancement", "status: needs-triage"]
assignees: []
---

## Summary

<!-- One sentence: what does this feature do? -->

## Motivation

<!-- What problem does this solve? Who benefits? Why now? -->

## Proposed Solution

<!-- Describe the design. Be specific enough that the engineer can implement against it (function signatures, UI shape, config schema, etc.). -->

## Alternatives Considered

<!-- What else was considered and why this approach won. Empty if obvious. -->

## Acceptance Criteria

<!-- What proves the feature works. 3-5 testable bullets. Engineer uses these to know when they're done. -->
<!-- Reference: the 9-step verification checklist in `e2e-vm-deployment-testing` skill is the gold standard for end-to-end checks. -->

1.
2.
3.
4.

## Out of Scope

<!-- What this feature does NOT cover. Defines "done" and prevents scope creep. -->

## Customer / Context

- Customer requested? (yes / no): <!-- if yes, which install -->
- Affects upgrade path? (yes / no): <!-- if yes, what changes for existing installs -->
- Affects install path? (yes / no): <!-- new env vars / new service / new config schema? -->
- Touches secrets handling? (yes / no): <!-- BACKLOG #94 infisical migration; flag for review -->
- Touches the substitution functions in `bootstrap.sh`? (yes / no): <!-- BACKLOG #100 architecture; substitution only runs at install time -->

## Related

- BACKLOG row (if any): <!-- `#NNN` from BACKLOG.md, or N/A -->
- Related issue: <!-- `#NN` or N/A -->
- Docs to update:

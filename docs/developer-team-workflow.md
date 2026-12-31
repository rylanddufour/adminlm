# AdminLM Developer-Team Workflow — 6 Steps (v5, 2026-12-29)

How AdminLM moves a bug or feature from "filed" to "closed." The same 6
steps for everything; the only thing that varies by issue is *which*
sub-option under each step applies.

Authoritative mechanics for **Step 3** live in the
`e2e-vm-deployment-testing-v2` skill (audited for AdminLM 2026-12-22).
This doc is the workflow contract; the skill is the test handbook.

---

## Step 1 — Intake

**File the issue with enough detail to stand alone.**

- Use `bug_report.md` or `feature_request.md` template on GitHub.
- Required sections: Summary, Steps to Reproduce (or Motivation),
  Expected/Actual, Environment, Severity, Acceptance Criteria.
- Engineer bots MAY file issues autonomously when they find bugs —
  but only with full detail. Silent BACKLOG.md appends are NOT OK;
  use the issue tracker.
- Apply labels on filing: 1 type (`bug` / `enhancement`) + 1+ area +
  1 priority + `status: needs-triage`.
- Cross-reference the BACKLOG row (`#NNN`) if one exists.
- See `.github/LABELS.md` for the 18-label taxonomy.

**Severity levels (pick one):**

| Severity | Meaning |
|---|---|
| **Blocker** | Customer cannot use AdminLM; install/upgrade broken; data loss |
| **Major** | Feature broken; workaround exists; affects most installs |
| **Minor** | Edge case; cosmetic; affects small subset |
| **Cosmetic** | Typo / wording / docs |

---

## Step 2 — Assignment

**Hand off to the engineer bot.**

- Create a kanban task on `product-team-ops` board, assignee
  `aiamsbs_dev`. Dispatch runs inside the `hermes-gateway` service
  (gateway-embedded; not a standalone daemon).
- Engineer branches from main using the convention:
  - `fix/<area>-<short-desc>-YYYYMMDD` — code/config changes
  - `docs/<area>-<short-desc>-YYYYMMDD` — docs-only
  - `feat/<area>-<short-desc>-YYYYMMDD` — new capability
- Engineer's commit message MUST include `Fixes #NN` for auto-close
  on PR merge.
- Worker has a 60-iteration budget. If it times out before final
  handoff, workflow owner completes the handoff manually (apply
  `status: ready-for-review`, post summary comment on the issue).

---

## Step 3 — Testing

**Three sub-decisions. Do them in order.**

### Step 3a — Choose the test method

| Option | Weight | Use for | Where it runs | Time |
|---|---|---|---|---|
| **A: Component smoke test** | Lightest | Substitution logic, idempotency, fixture-format drift | GH Actions (CI) | ~5s |
| **B: Container E2E** | Medium | Full install path without service startup | GH Actions + DinD | 1-3min |
| **C: Ephemeral VM E2E** | Heaviest | Full integration including services | Proxmox VM 103 (`gstack-iac`) | 5-15min |

The workflow owner picks A/B/C based on what the fix needs. Ryland
delegated this choice on 2026-12-22 ("I will let you determine what
path is best based on the code changes that are made").

### Step 3b — Choose the branch-vs-main pattern

| Risk signal | Pattern |
|---|---|
| Single function, isolated file, low-risk | **Merge to main, test on main, `git revert` if fail** (#60 pattern) |
| Multi-file, env-var reorg, behavioral change, substitution logic | **Test on branch via fresh clone on rollback'd VM** |
| Long-term target (once B is implemented) | **CI container test on PR branch** |

### Step 3c — Execute

Authoritative mechanics live in the `e2e-vm-deployment-testing-v2`
skill (audited for AdminLM 2026-12-22). The skill covers the 9-step
verification checklist, snapshot rollback, Proxmox `qm` workflow, and
20+ pitfalls. Re-read before any E2E — the skill evolves as AdminLM
evolves.

**For #60 specifically:** manual E2E on gstack-iac (Pattern C, one
instance) — Ryland's turn.

---

## Step 4 — Document

**Two-tier documentation update: BACKLOG.md (internal record) + Vault
(customer/operator-facing docs).** Decide both for every resolved change.

### Step 4a — Mark the BACKLOG row RESOLVED

- Workflow owner (not engineer) edits `BACKLOG.md`.
- Format: `[RESOLVED YYYY-MM-DD — commit SHA](commit-url)` linking to
  the GitHub commit.
- Add `GitHub: #NN` to the row's Related section.
- Don't update BACKLOG.md silently — the change should land as a
  committed edit so the row's history is traceable.

### Step 4b — Decide if Vault documentation is needed

The **Vault** is `onedrive:obsidian_vaults/agent vault/adminlm_Docs_Diagrams/`
— the customer and operator-facing docs surface (architecture writeups,
how-to guides, support references). The CHANGELOG is a quick-glance
change log; the Vault is the durable reference a customer or a support
engineer reads when they need to **understand or operate** the change.

**Where Step 4b deliverables live:** the Vault directly. They are NOT
written to the repo's `docs/` directory. The repo's `docs/` is for
code-adjacent reference (this workflow doc, ARCHITECTURE.md, SECURITY.md);
the Vault is for the surface a customer or operator reads. The repo's
`notes/` directory is a separate dev-investigation scratch space and is
**not** mirrored to the Vault.

(`scripts/adminlm-backup.sh` is the disaster-recovery tarball — Grafana
+ Hermes state + Infisical DB — not a doc sync. Doc-to-Vault transfer is
a manual `rclone copyto` from the operator workstation, verified by
md5sum readback.)

**Decision tree — answer all four. Each YES fires its own write.**

| # | Question | If YES → | If NO → |
|---|---|---|---|
| 1 | Does the change alter how the platform works (new behavior, new architecture, new config surface, new install/upgrade step)? | Continue | Skip Vault — internal-only change |
| 2 | Is the change visible to the customer as a daily-use "how to" — a new feature, a new operator workflow, a new recovery path, a new thing they need to click through? | **Customer how-to** at Vault `customer/v<N>_<feature>.md` (active; archive older versions to `customer/customer_archive/`). **Load the `customer-facing-doc-authoring` skill first.** | No customer how-to |
| 3 | Is the change an architecture-level decision — new service, new data flow, new integration pattern, infra/topology change? | **Architecture doc** at Vault `research/<YYYY-MM-DD>-<topic>.md` (use the Q3 template below) | No architecture doc |
| 4 | Does this fix introduce a **NEW failure mode** the operator will hit on install/upgrade/support that needs a recovery story? | **Support / reference doc** at Vault `docs/<topic>.md` (no `vN_` prefix — commit-anchored snapshot; names like `bootstrap.sh`, container names, `set -o pipefail` are fine; use the Q4 template below) | No support doc |

**Q2 triggers the `customer-facing-doc-authoring` skill.** That skill
owns the customer-facing voice (no internal refs, versioned filenames,
MD + PDF + DOCX, change-summary appendix). When dispatching Q2 work via
kanban, pin the skill on the card so the worker force-loads it:

```python
kanban_create(
  title="Write customer-facing how-to for #NN",
  assignee="<workflow-owner-profile>",
  skills=["customer-facing-doc-authoring"],
  ...
)
```

Q4 has no governing skill yet — operator/dev voice rules are codified
ad-hoc until a future workflow patch adds them.

**Who authors Vault content:** workflow owner or coordinator profile —
NOT the engineer bot. Engineer handles code; the Vault is docs, and the
workflow-owner/coordinator handles the doc authoring + operator sign-off
(if needed). The Vault doc lands as part of the **same BACKLOG row's
resolution** — the row stays open until the Vault entry (if any) is
mirrored + verified by md5sum readback.

**Workflow trail:** for every issue closed, post a comment with one row
per Step 4 sub-question (4a status, 4b Q1/Q2/Q3/Q4 with YES/NO and
artifact path, 5 done Y/N, 6 close method). Even when most rows are N/A,
the trail is the audit that the workflow ran.

**Worked examples (paths are Vault paths unless noted):**

| BACKLOG row | Decision tree answer | Vault artifact |
|---|---|---|
| #89 — drop "Customer" literal from Streamlit Home heading | Q1 = NO (cosmetic wording only) | **None.** BACKLOG + CHANGELOG suffice. |
| #80 — document `scripts/reset_streamlit_admin.sh` | Q1 = YES, Q2 = YES | `customer/v2_admin-recovery.md` |
| #94 — Infisical customer secret store | Q1 = YES, Q2 = YES, Q3 = YES, Q4 = YES | `research/<date>-infisical-architecture.md` + `customer/v2_secrets.md` + `SECURITY.md` rewrite + `ARCHITECTURE.md` new section (last two are repo edits, not Vault) |
| #35 — multi-host observability | Q1 = YES, Q2 = NO, Q3 = NO, Q4 = YES | `docs/multi-host-monitoring.md` |
| #87 — `prometheus.yml` hardcoded-IP fix | Q1 = YES, Q2 = NO, Q3 = NO, Q4 = YES (operator hit it on install) | Internal-only fix; the support angle is captured in the #100 structural-fix row, not #87 itself |
| #110 — `verify_installation()` service coverage | Q1 = YES, Q2 = NO, Q3 = NO, Q4 = YES | `docs/verify-installation.md` |
| #113 — adminlm-ansible pipefail + galaxy retry | Q1 = YES, Q2 = NO, Q3 = NO, Q4 = YES | `docs/adminlm-ansible-deploy.md` |

**Q3 template (research docs):** when Q3 fires, the deliverable is a
Vault `research/<YYYY-MM-DD>-<topic>.md` doc. Use this structure:

```markdown
---
status: Proposed | Accepted | Superseded
date: YYYY-MM-DD
author: <name or profile>
supersedes: <link to older Q3 doc, or none>
superseded-by: <link to newer Q3 doc, or none>
related-backlog: #NN
---

# <Title> (Q3 architecture decision)

## Executive Summary
3–5 sentences: business problem, high-level solution, primary
architectural drivers.

## System Context & Containers       [skip if N/A]
C4 Level 1 (system context) + Level 2 (containers) as Mermaid diagrams.
External users/systems on L1; deployable units (APIs, DBs, queues,
frontends) on L2.

## Data Model & Flow                  [skip if N/A]
Core entities, storage choices (SQL vs NoSQL), data ownership, sequence
diagrams (Mermaid) for critical user journeys.

## API & Integration Contracts        [skip if N/A]
Key endpoints, event schemas, auth methods (OAuth / JWT / mTLS),
third-party dependencies.

## Cross-Cutting Concerns             [skip if N/A]
How this decision interacts with auth / logging / monitoring / error
handling / performance patterns across the system.

## Risks & Trade-offs
What could go wrong with this specific decision. What we gave up by
picking it. Mitigations (if any).

## Architecture Decision Records
One block per major choice. Each block: context, decision, alternatives
considered (with one-line rejection rationale), consequences.

| # | Decision | Alternatives (and why not) | Consequences |
|---|---|---|---|
| 1 | <what> | a) X — too heavy; b) Y — license; c) Z — unmaintained | <now-locked-in, now-easier, now-harder> |

## Out of Scope
Explicit list of what this decision does NOT cover. Future readers
must not infer coverage from this doc.

## Implications / Consequences
What flows from this decision. Cross-references to affected BACKLOG
rows / components / future work.

## Open Questions                    [skip if N/A]
What's still being figured out. Each row: question, owner, status.

## References
- BACKLOG row(s)
- Related Q3 docs (prior + next)
- Code paths touched
```

**Section N/A convention:** sections marked `[skip if N/A]` are kept
as headers with a one-line `N/A — <reason>` so reviewers can confirm
the author considered them (vs. silently dropped them). Required
sections (Exec Summary, Risks & Trade-offs, ADRs, Out of Scope,
Implications, References) are always present even if brief.

**YAML frontmatter rationale:** metadata in YAML is machine-parseable
by AI agents and tools (Obsidian properties, search indexers, future
static-site tooling). A markdown table reads slightly better raw but
requires parsing to extract fields. Per the workflow doc audience
shift (most future reading by AI agents), YAML is the better trade.

**Q4 template (support / reference docs):** when Q4 fires, the
deliverable is a Vault `docs/<topic>.md` doc — a commit-anchored
snapshot tied to the fix that introduced the failure mode. Use this
structure:

```markdown
---
title: <troubleshooting topic>
anchored-to-commit: <sha>            # commit that introduced this fix
anchored-to-merge: <sha>             # merge commit on main
related-issue: #NN
related-backlog: #NN                 # if applicable
related-vault:                       # cross-refs to other Q3/Q4 docs
  - <path to related Q4>
  - <path to related Q3>
audience: operator / engineer
superseded-by: <link to newer Q4, or none>
---

# <Title>

## What this covers
One paragraph: what system/area, what failure modes this doc covers.

## Symptoms

### <Symptom 1>
What the operator sees (commands + actual output):
```bash
$ <command>
<output>
```
What it means: <root cause class>.

### <Symptom 2>
...

## Recovery

### <Scenario 1: most common>
Step-by-step commands (copy-paste-ready).

### <Scenario 2: edge case>
...

## Diagnostic checklist
Numbered ad-hoc triage commands.

## When this doc goes stale  (REQUIRED — Q4 docs are commit-anchored)
This doc is anchored to commit <sha>. If any of these change,
re-verify and update `anchored-to-commit` + `anchored-to-merge`,
or write a new Q4 doc if the failure modes shifted:
- <file 1>
- <file 2>

## References
- Issue / PR
- BACKLOG row (if applicable)
- Related Vault docs (Q3 / Q4 cross-refs)
```

**Q4 voice rules** (distinct from Q2 and Q3):

| | Q2 (customer) | Q3 (architecture) | Q4 (operator/dev) |
|---|---|---|---|
| Filename | `customer/v<N>_<feature>.md` (versioned; old versions in `customer/customer_archive/`) | `<YYYY-MM-DD>-<topic>.md` (dated snapshot) | `<topic>.md` (commit-anchored snapshot) |
| Frontmatter anchor | `vN_` prefix | status / date / supersedes | anchored-to-commit / anchored-to-merge |
| Audience | customer reading dashboard | engineer/architect reading design | operator running install/upgrade |
| Can name `bootstrap.sh` | NO | YES | YES |
| Can name container `adminlm-ansible` | NO | YES | YES |
| Can name `set -o pipefail` | NO | YES | YES |
| Length budget | 1–3 pages, template-guarded | 1–3 pages, template-guarded | 1–3 pages, command-heavy |
| Multi-format publish (PDF + DOCX) | YES | NO | NO |

Q4 has no `[skip if N/A]` sections — every section above is required
even if brief. The "When this doc goes stale" section is load-bearing:
without it the doc silently rots when the code changes.

**Q4 trigger tightening:** the old trigger ("config knob / pattern
the operator will need during install, upgrade, or support") fired
too broadly — almost every change touched operator-facing config. The
new trigger fires only when the fix introduces a NEW failure mode
worth a recovery story. Bug fixes that don't introduce new failure
modes don't need a Q4 doc; the issue thread + commit + CHANGELOG
cover them.

**Tracking the Vault entry in the repo:** since the Vault lives in
OneDrive (not git), add a one-line cross-ref to the resolved BACKLOG
row's Related section pointing at the Vault path
(`onedrive:obsidian_vaults/agent vault/adminlm_Docs_Diagrams/<file>.md`).
That way the repo's BACKLOG.md stays the single index of "what shipped
+ where the Vault doc lives."

---

## Step 5 — Disclose

**Add a CHANGELOG entry.**

- One entry per fix, grouped by component section (Bootstrap /
  Streamlit / Prom / Grafana / Loki / Alloy / Infisical / KB /
  Inventory / Ansible / Docs).
- For bootstrap-time fixes (substitution, install-flow changes):
  MUST mention "re-run `bash bootstrap.sh` to apply — upgrade alone
  won't apply the fix."
- Operator-facing, not customer-facing. Customers see upgrade notes
  through their own release-notes channel, not CHANGELOG.md directly.

---

## Step 6 — Close

**Close the GitHub issue.**

- Label transitions:
  `status: needs-triage` → `status: in-progress` → `status: ready-for-review` → (auto-close on merge).
- **Auto-close:** `Fixes #NN` in the engineer's commit message OR PR
  description. This is the preferred path — no manual close needed.
- **Manual close:** if no PR was used (e.g. direct merge to main like
  #60), workflow owner closes the issue manually after E2E passes,
  with a summary comment that names the merged commit + verification
  status.

---

## What changed in v2

Updates from the v1 draft Ryland printed 2026-12-22:

| Step | What was added |
|---|---|
| 1 | Templates (bug + feature), Severity/AC/Proposed Fix sections, engineer-bot filing rule, label convention |
| 2 | Kanban dispatch (gateway-embedded) + branch naming + `Fixes #NN` + 60-iter budget + manual-handoff fallback |
| 3 | **3 testing options (A/B/C), branch-vs-main patterns, authoritative skill reference** |
| 4 | Workflow-owner-not-engineer rule, exact RESOLVED format, GitHub cross-ref, **Vault docs decision tree (4b)** |
| 5 | "re-run bootstrap.sh" caveat for bootstrap-time fixes |
| 6 | Label transitions, manual-close pattern for direct-merge fixes |

## What changed in v3

Updates from v2 (2026-12-29):

| Area | What changed | Why |
|---|---|---|
| 4b tree | Replaced "first YES wins" with AND-logic — each Q2/Q3/Q4 YES fires its own write | A single change can legitimately need a customer how-to AND an architecture decision doc AND an operator support reference. First-YES-wins dropped legitimate artifacts. |
| 4b paths | All Step 4b deliverables now land directly in the Vault (`onedrive:.../adminlm_Docs_Diagrams/`). Repo `docs/` is no longer a Step 4b target. | Repo `docs/` was being polluted with operator/dev troubleshooting docs that didn't belong there; the customer/operator read surface is the Vault. |
| 4b false claim | Removed the "Vault mirrors repo `notes/` + `docs/` via `scripts/adminlm-backup.sh`" claim. That script is the disaster-recovery tarball, not a doc sync. Doc-to-Vault is manual `rclone copyto`. | The claim was wrong and would have misled any future agent reading the workflow. |
| 4b Q2 trigger | Added explicit "load `customer-facing-doc-authoring` skill first" instruction for Q2 YES, plus a kanban `skills=["customer-facing-doc-authoring"]` pin pattern | Agents can't reliably infer from the rule alone which skill governs customer-facing copy; the rule now names it. |
| 4b workflow trail | Added "post a workflow-trail comment per closed issue" rule for Step 4b | "No doc needed" decisions were not auditable. The comment is the trail. |
| 4b worked examples | Added #110 + #113 rows showing the AND-logic + Vault-only path in action | Concrete anchor for future Step 4b authoring. |

## What changed in v4

Updates from v3 (2026-12-29):

| Area | What changed | Why |
|---|---|---|
| 4b Q3 template | Added a full Q3 doc structure (Exec Summary, System Context & Containers, Data Model & Flow, API Contracts, Cross-Cutting, Risks & Trade-offs, ADRs, Out of Scope, Implications, Open Questions, References) with section-level `[skip if N/A]` markers and a YAML frontmatter for machine-parseable metadata | Q3 docs were being written ad-hoc with no consistent structure; the Infisical doc (#94) had the right content but no C4/ADR framing. The template forces the load-bearing sections (Exec Summary, ADRs, Out of Scope, Implications, References) and makes optional sections explicit-N/A rather than silently dropped. |

## What changed in v5

Updates from v4 (2026-12-29):

| Area | What changed | Why |
|---|---|---|
| 4b Q4 trigger | Tightened from "config knob / pattern the operator will need during install/upgrade/support" to "does this fix introduce a NEW failure mode the operator will hit on install/upgrade/support that needs a recovery story?" | Old trigger fired too broadly — almost every change touched operator-facing config. New trigger fires only when there's a new failure mode worth a recovery story; routine fixes stay in the issue thread + commit + CHANGELOG. |
| 4b Q4 template | Added a Q4 doc structure (What this covers, Symptoms, Recovery, Diagnostic checklist, When this doc goes stale, References) with no `[skip if N/A]` — every section is required even if brief. Anchored-to-commit / anchored-to-merge in YAML frontmatter; `superseded-by` for when the code changes invalidate this doc. | The two existing Q4 docs (`verify-installation.md`, `adminlm-ansible-deploy.md`) had consistent shape but no template; future Q4 docs needed a structure to follow. The commit anchor + "When this doc goes stale" section are the load-bearing pieces — without them Q4 docs silently rot when the code changes. |
| 4b Q4 voice rules | Added a comparison table (Q2 vs Q3 vs Q4) capturing the audience / voice differences: Q4 may name `bootstrap.sh`, container names, `set -o pipefail`; no version prefix; no multi-format publish | Q4 has a distinct voice from Q2 (customer-facing) and Q3 (architecture decision) but it wasn't documented anywhere; future authors would conflate the three without an explicit comparison. |
| 4b Q2 path | Aligned Q2 path with the Vault restructure: `customer/v<N>_<feature>.md` (active; archive older versions to `customer/customer_archive/`) — replaces `docs/v<N>_<feature>.md` | The Vault `customer/` subdir was added (Dec 31, 2026) to separate customer-facing docs from operator/dev `docs/`. Workflow doc had been stale relative to the new layout since round 1. Worked examples (#80, #94) updated to match. |

## Related

- `.github/ISSUE_TEMPLATE/bug_report.md` — bug intake template
- `.github/ISSUE_TEMPLATE/feature_request.md` — feature intake template
- `.github/LABELS.md` — 18-label taxonomy
- `e2e-vm-deployment-testing-v2` skill — Step 3 mechanics
- `BACKLOG.md` — the source of truth for planned work

# AdminLM Developer-Team Workflow — 6 Steps (v2, 2026-12-22)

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

**Mark the BACKLOG row RESOLVED.**

- Workflow owner (not engineer) edits `BACKLOG.md`.
- Format: `[RESOLVED YYYY-MM-DD — commit SHA](commit-url)` linking to
  the GitHub commit.
- Add `GitHub: #NN` to the row's Related section.
- Don't update BACKLOG.md silently — the change should land as a
  committed edit so the row's history is traceable.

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
| 4 | Workflow-owner-not-engineer rule, exact RESOLVED format, GitHub cross-ref |
| 5 | "re-run bootstrap.sh" caveat for bootstrap-time fixes |
| 6 | Label transitions, manual-close pattern for direct-merge fixes |

## Related

- `.github/ISSUE_TEMPLATE/bug_report.md` — bug intake template
- `.github/ISSUE_TEMPLATE/feature_request.md` — feature intake template
- `.github/LABELS.md` — 18-label taxonomy
- `e2e-vm-deployment-testing-v2` skill — Step 3 mechanics
- `BACKLOG.md` — the source of truth for planned work

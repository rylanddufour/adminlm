# `verify_installation()` — coverage & troubleshooting

**Source:** AdminLM `bootstrap.sh` function `verify_installation()` (post-#110 commit `725ef38`, merge `33e22ea` on main).

## What it does

End-of-install smoke check that probes every default-install service over its declared health/readiness endpoint, plus a running-state assertion for containers that have no HTTP healthcheck. Surfaces deploy gaps the way the operator needs to see them — per-service PASS/WARN with a one-line diagnostic.

## Service coverage (9 services)

| # | Service | Endpoint | Probe | What failure means |
|---|---|---|---|---|
| 1 | `prometheus` | `http://127.0.0.1:9090/-/ready` | HTTP 200 | Prometheus not scraping; check `sg docker compose logs prometheus` |
| 2 | `loki` | `http://127.0.0.1:3100/ready` | HTTP 200/503 | Loki log store down; check disk space on `${HOME}/.hermes/logs` |
| 3 | `grafana` | `http://127.0.0.1:3000/api/health` | HTTP 200 | Grafana not serving dashboards; adminlm-health panel blank |
| 4 | `streamlit-ui` | `http://127.0.0.1:8501/_stcore/health` | HTTP 200 | Streamlit UI unreachable; customers see blank page |
| 5 | `adminlm-ansible-runner` | `http://127.0.0.1:8000/health` | HTTP 200 | "Run Playbook" button broken — no HTTP-side healthcheck on runner, can't get 200 |
| 6 | `adminlm-ansible` | n/a (no HTTP) | `State.Running=true` | Backend ansible container absent or stopped — Run Playbook silently broken |
| 7 | `kb-mcp` | `http://127.0.0.1:8002/health` | HTTP 200 | KB Search sidebar broken |
| 8 | `inventory-mcp` | `http://127.0.0.1:8001/health` | HTTP 200 | Inventory Discovery broken |
| 9 | `infisical` | `http://127.0.0.1:8080/api/status` | HTTP 200 | Secrets Vault Service tile red; Settings page can't load |

## Output format

```
[INFO] Verifying 9 services (9 OK required)...
[PASS]  ✓ prometheus:           HTTP 200
[PASS]  ✓ loki:                 HTTP 200
[PASS]  ✓ grafana:              HTTP 200
[FAIL]  ✗ streamlit-ui:         HTTP 000 (expected 200) — service not reachable on 8501
[PASS]  ✓ adminlm-ansible-runner: HTTP 200
[WARN]  ✗ adminlm-ansible:      state=missing (Run Playbook backend container; check 'docker ps | grep adminlm-ansible')
...
[INFO] 9 services verified: 7 PASS / 1 FAIL / 1 WARN
```

- **PASS** — probe matched, install is healthy
- **WARN** — service absent or stopped but not in critical path; customer-visible degradation (e.g. Run Playbook)
- **FAIL** — service missing in critical path; operator must investigate before declaring install done

## Common failures & fixes

### `HTTP 000 (expected 200)` on every probe

**Cause:** Service container isn't running. Most often a deploy failure that #113's `set -o pipefail` fix now surfaces loudly (was silent before).

**Fix:**
```bash
sg docker -c 'docker ps -a | grep <service>'           # confirm absent or exited
sg docker -c 'docker compose -f ~/adminlm/docker-compose.yml up -d <service>'   # re-deploy from main compose
bash ~/adminlm/bootstrap.sh                            # re-run verify at the end
```

If the re-deploy itself fails, see `adminlm-ansible-deploy.md` (the pipefail-related issues).

### `state=missing` on `adminlm-ansible`

**Cause:** The `sleep infinity` backend container wasn't built or never came up. Most often: `galaxy.ansible.com` returned HTTP 5xx during the image build, and the build silently failed (the deploy reported `log_success` but no image was created).

**Fix:** See `adminlm-ansible-deploy.md` — this is exactly the #113 failure mode.

### `state=stopped` on `adminlm-ansible`

**Cause:** Container exists but exited. Most often: the parent ansible playbook stack was redeployed without `--no-deps`, killing this container; or OOM on a tiny VM.

**Fix:**
```bash
sg docker -c 'docker start adminlm-ansible'             # restart
sg docker -c 'docker inspect adminlm-ansible'          # confirm State.Running=true
bash ~/adminlm/bootstrap.sh                            # re-verify
```

### HTTP 200 vs HTTP 406 mismatch (services 1-3 only)

**Cause:** Prometheus/Loki/Grafana return 503 when not fully ready, 200 when healthy. Anything else is misconfigured.

**Fix:** Check `sg docker compose logs <service> | tail -30` for the service's startup errors.

## How to re-run

```bash
bash ~/adminlm/bootstrap.sh
# `verify_installation()` runs at the end and reports the table above
```

Or extract just the verify call:

```bash
source ~/adminlm/bootstrap.sh   # NOT recommended — bootstrap is non-idempotent at the full-script level
verify_installation             # runs the 9 checks above in isolation
```

## When to use this doc

- Customer reports "X feature broken" after install/upgrade → run verify, find which line is red, jump to the fix
- Pre-handoff checklist: 9/9 PASS required before declaring install successful
- Post-mortem on a failed install: capture the verify output and attach to the GH issue

## Related

- Issue #110 — original coverage extension (commit `725ef38`, merge `33e22ea`)
- Issue #113 — pipefail + galaxy retry that fix the underlying deploy gaps verify can now detect (commit `ba06544`, merge `66e6372`)
- `adminlm-ansible-deploy.md` — deep-dive on the adminlm-ansible deploy failure mode
- `developer-team-workflow.md` — workflow contract; this doc is the operator-facing reference for Step 3 / Step 4 outputs
- `BACKLOG #65` (historical) → GitHub Issues #110 + #113

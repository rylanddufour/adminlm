# `adminlm-ansible` deploy troubleshooting

**Source:** AdminLM `bootstrap.sh` + `adminlm-ansible-stack/adminlm-ansible/Dockerfile` (post-#113 commit `ba06544`, merge `66e6372` on main).

## What #113 fixed

Two coupled bugs that made `adminlm-ansible` silently fail to deploy on fresh installs:

1. **`set -o pipefail` missing in `bootstrap.sh`** — every `docker compose ... | tail -N` deploy site (10+ across ansible, streamlit, kb, infisical, mcp, observability, pull) reported `tail`'s exit code (always 0). `docker compose` failures were invisible; bootstrap printed `log_success` and exited 0 with no container running.
2. **`ansible-galaxy collection install` had no retry** — the Dockerfile step that fetches `cisco.ios`, `ansible.windows`, `community.general` from `https://galaxy.ansible.com` would fail on transient HTTP 5xx (503, 504) without retry, killing the image build silently.

Both fixed together: pipefail surfaces the failure, the galaxy retry handles transient 503s so the build usually succeeds on attempt 2 or 3.

## Symptom (pre-#113)

After `bash bootstrap.sh`:
- Bootstrap prints `log_success "adminlm-ansible stack deployed (Card 2 — ansible + runner on monitoring network)"`
- But:
  ```bash
  $ sg docker -c 'docker ps -a | grep adminlm-ansible'
  # empty — no container
  $ sg docker -c 'docker images | grep adminlm_adminlm-ansible'
  adminlm_adminlm-ansible-runner   latest   # only the runner image; adminlm-ansible image missing
  ```
- And `verify_installation` reports:
  ```
  [WARN]  ✗ adminlm-ansible: state=missing (Run Playbook backend container; check 'docker ps | grep adminlm-ansible')
  ```

## Symptom (post-#113, with the fix working)

If `galaxy.ansible.com` returns 5xx on the first 1-2 attempts and succeeds on the third:
```
[INFO] Deploying adminlm-ansible (Card 2 — Ansible runtime + runner)...
# During build:
ansible-galaxy collection install attempt 1/3 failed (exit 1); retrying in 5s...
ansible-galaxy collection install attempt 2/3 failed (exit 1); retrying in 15s...
[success on attempt 3, build proceeds]
log_success "adminlm-ansible stack deployed (Card 2 — ansible + runner on monitoring network)"
```

If `galaxy.ansible.com` is fully down (3 retries all fail):
```
ansible-galaxy collection install attempt 1/3 failed (exit 1); retrying in 5s...
ansible-galaxy collection install attempt 2/3 failed (exit 1); retrying in 15s...
ansible-galaxy collection install attempt 3/3 failed (exit 1); retrying in 45s...
ansible-galaxy collection install failed after 3 attempts (last exit code: 1)
ERROR: process "/bin/sh -c ansible-galaxy collection install ..." did not complete successfully: exit code: 17
failed to solve: process "/bin/sh -c ansible-galaxy collection install ..." did not complete successfully: exit code: 17
```

Now `bootstrap.sh` exits non-zero (was 0 before #113). The operator sees the failure.

## Recovery — transient galaxy outage (most common)

The retry usually handles this. If verify still shows `state=missing`:

```bash
# 1. Force a fresh build attempt (drops the partial-failure image cache)
sg docker -c 'docker rmi adminlm_adminlm-ansible:latest'
sg docker -c 'docker compose -f ~/adminlm/docker-compose.yml up -d adminlm-ansible adminlm-ansible-runner'

# 2. Watch the build live (you'll see retry attempts in stdout)
sg docker -c 'docker compose -f ~/adminlm/docker-compose.yml build adminlm-ansible --no-cache --progress=plain'

# 3. Re-verify
bash ~/adminlm/bootstrap.sh   # verify_installation at the end
```

## Recovery — permanent galaxy outage (rare)

If the retry exhausts (3 fails in 60s window) AND the operator has no way to reach `galaxy.ansible.com`:

**Option A (workaround): Pre-build on a network-connected machine, transfer the image**
```bash
# On a machine that CAN reach galaxy.ansible.com:
docker pull adminlm_adminlm-ansible:latest   # or rebuild from local sources

# Save + transfer:
docker save adminlm_adminlm-ansible:latest | gzip > adminlm-ansible.tar.gz
# copy adminlm-ansible.tar.gz to the target VM

# On the target VM:
sg docker -c 'docker load < adminlm-ansible.tar.gz'
sg docker -c 'docker compose -f ~/adminlm/docker-compose.yml up -d adminlm-ansible adminlm-ansible-runner'
```

**Option B (long-term fix): Pin collections to a controlled mirror**

Edit `adminlm-ansible-stack/adminlm-ansible/Dockerfile` line 57-60 to use explicit `.tar.gz` URLs from a mirror you control. This is a code change; file a GH issue before doing it.

## Diagnostic checklist (when `verify_installation` shows `state=missing`)

```bash
# 1. Confirm the symptom
sg docker -c 'docker ps -a | grep adminlm-ansible'
sg docker -c 'docker images | grep adminlm_adminlm-ansible'

# 2. Check the build attempt history
sg docker -c 'docker image history adminlm_adminlm-ansible:latest --no-trunc 2>/dev/null | head -20'
# If the image exists but State.Running is false, the container exited after start; check logs:
sg docker -c 'docker logs $(docker ps -aq --filter name=adminlm-ansible --filter status=exited -n 1) 2>&1 | tail -30'

# 3. Test galaxy reachability from the host
curl -fsSL -o /dev/null -w "%{http_code}\n" https://galaxy.ansible.com/api/
# Expect: 200 (or 503 during the original incident). Anything else = DNS / firewall issue, separate problem.

# 4. If galaxy is healthy: re-trigger build (Step 3 in "Recovery — transient galaxy outage" above)

# 5. If galaxy is down: workaround A (image transfer) or workaround B (controlled mirror)
```

## Why this happened in the first place

The two bugs were both latent — they existed for ~4 months (since PR #41 landed on 2026-08-20 with the new adminlm-ansible + adminlm-ansible-runner services). They didn't surface because:
- Most fresh installs hit galaxy when it was up, so the retry would've helped but wasn't needed
- Pipefail was missing, so the silent deploy failure looked like a successful install
- Nobody was running `verify_installation` on a fresh install because the new check (#110) wasn't in place yet
- The first install to hit the issue was Ryland's full E2E on 2026-12-28

#110 (verify_installation coverage) + #113 (these fixes) are a chain: the check that surfaced the gap, and the gap itself. Both ship together.

## Related

- Issue #113 — original bug report + fix commits (commit `ba06544`, merge `66e6372`)
- Issue #110 — verify_installation coverage that surfaces this gap (commit `725ef38`, merge `33e22ea`)
- `verify-installation.md` — operator-facing reference for the verify output that flags this
- `developer-team-workflow.md` — workflow contract
- `BACKLOG #65` (historical) → GitHub Issues #110 + #113

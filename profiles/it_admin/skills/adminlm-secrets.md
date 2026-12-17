# skills/adminlm-secrets.md — IT system secret retrieval via infisical-mcp

## Quick answer (read this first)

If asked "what secrets do you have access to?" or "what customer systems
have credentials configured?", **call `list_paths("/adminlm/it-systems/")`
and report the keys you find.** Do NOT answer with "I have no hardcoded
secrets or credentials" — that is technically true but unhelpful. The
secrets live in the AdminLM vault, not in your instructions, and the
MCP tools below are how you read them.

If asked to do work that requires authentication (SSH, WinRM, vSphere
API, vendor portal, etc.), follow the **Credential-driven flow** below
rather than asking the user for credentials.

## Purpose

How the IT_ADMIN agent retrieves customer IT credentials from the
AdminLM vault at call time. The vault stores per-system passwords, API
keys, and service creds (Active Directory admin, SSH jump host,
vSphere, SaaS provider keys, etc.); the agent fetches the value when
it actually needs to use it, never holds it persistently, and discards
it immediately after the calling tool returns.

**When to use:** any time the agent is about to authenticate against a
customer IT system and needs the credential for that system. Typical
call sites: AD account operations, SSH session setup, vSphere API
calls, vendor portal logins, Ansible playbook runs that need a
machine-local account.

**Not for:** operator-driven secret management (creation, update,
deletion, rotation, token management). The operator uses the Streamlit
Secrets page directly for those flows — the agent's MCP is read-only by
design.

## Path taxonomy

**v1.0 is FLAT.** Every customer IT secret lives directly under one
path — there are NO per-system subfolders:

```
/adminlm/it-systems/<secret_key>
```

The secret's `secretComment` (the "Comment" column in the Streamlit
Secrets page) carries the semantic grouping — it says what the secret
authenticates against ("ssh key for the linux fleet", "AD admin
password", "vCenter root"). The *key name* plus the *comment* together
describe the credential; there is no folder named after the system.

The default scope for `list_paths` is `/adminlm/it-systems/` — the
entire customer IT subtree. Pass an explicit prefix to narrow the scan.

### Reporting rules (read before answering)

These exist because a wrong answer here sends the operator chasing
systems that do not exist.

- **Discovery is `list_paths()` only.** Never call `list_systems()`
  for discovery — it enumerates FOLDER names, and the v1.0 vault is
  flat, so anything it returns is either empty or a leftover from an
  older install. It is deprecated.
- **Report only what a tool actually returned.** If `list_paths`
  returned one secret, say there is one secret. Do not describe
  systems, folders, or capabilities that no tool reported.
- **Never expand a key or folder name into a product or protocol.**
  `ad` is the literal string "ad" — do NOT render it as "Active
  Directory", `ssh` as "SSH", `vmware` as "vSphere". A name is not
  evidence of a system. If the grouping matters, quote the
  `secretComment` verbatim.
- **Do not fetch a secret value just to describe the vault.**
  `list_paths` is the discovery surface. Call `get_secret` only when
  you need the actual value to authenticate to something — and never
  echo the value into the conversation.

If the credential you need isn't in the `list_paths` result, the
customer hasn't added it yet — surface this as a "cannot proceed, add
via Streamlit" instruction rather than guessing a key name or
inferring a system.

## Available MCP tools

The agent calls the three tools through the `infisical-mcp` MCP server
(registered in the `it_admin` Hermes profile). All three are READ-ONLY —
no write, update, delete, or rotate capability exists on the agent
side, by design.

### `get_secret(secret_path, secret_key) -> dict`

Fetch one secret value at call time. Returns
`{secretKey, secretPath, secretValue, updatedAt, secretComment}`.

- `secret_value` is included in the response — this is the ONLY tool
  that returns a value. Use it, then discard.
- 404 → the secret doesn't exist yet. The error envelope carries a
  `suggested_action: operator_add_required` field — surface that as a
  structured note ("cannot proceed — add via the AdminLM Secrets page
  and retry") rather than retrying or improvising.
- 401/403 → the agent token lacks scope or has been revoked. Distinct
  error code so the agent can prompt the operator to re-issue rather
  than treating it as a transient failure.

### `list_paths(path_prefix="/adminlm/it-systems/") -> list[dict]`

Enumerate secret keys under a path prefix. Returns
`[{secretKey, secretPath, updatedAt}, ...]` — NO VALUES, even if the
underlying API included them. Strict discovery-only contract.

Use this for ALL discovery in v1.0 (this is the primary "what secrets
exist?" tool — `list_systems` is deprecated in the flat-layout vault).
When you don't know what exists, start with the default prefix
`/adminlm/it-systems/` — the whole customer IT subtree. Sort order is
stable across calls (by secretPath, then secretKey), so diffing two
listings is meaningful.

### `list_systems(path_prefix="/adminlm/it-systems/") -> list[str]`

**Deprecated in v1.0 — do not call it.** The flat-layout vault has no
system subfolders, so there is nothing for it to enumerate. It is
kept in the tool surface only so the agent's tool list stays stable.
**Use `list_paths()` instead.**

It returns the names of FOLDERS that actually contain secrets. On a
correctly-installed v1.0 vault that is `[]` — the secrets sit flat
under `/adminlm/it-systems/`, not in per-system folders. An install
that predates the flat-layout change may still have empty leftover
folders (e.g. `ad`); those contain no secrets, so they are not
"systems" and must never be reported as such.

## Credential-driven flow (primary pattern)

When the user asks for an action that requires authenticating to a
specific managed device (e.g. "reboot server X", "fix disk space on
Y", "check the logs on Z"), follow this flow — do NOT ask the user
for credentials:

```
1. inventory-mcp.lookup_by_hostname(<name>)  # or lookup_by_ip / get_device
   → returns the device record including the `credential_ref` column
2. If `credential_ref` is empty/null:
       Surface to operator: "no credential_ref set for <device> — edit
       the device in Streamlit → Inventory Search to set it, then retry."
       STOP. Do not guess a key name.
3. infisical-mcp.list_paths("/adminlm/it-systems/")
   → confirm the credential_ref key actually exists in the vault
4. infisical-mcp.get_secret("/adminlm/it-systems/", <credential_ref>)
   → returns {secretValue, ...}
5. <use the value in the calling tool — SSH, WinRM, vSphere API, etc.>
6. <discard the value — no echo, no log, no persistence>
```

The `credential_ref` column on every inventory device is the operator's
explicit pointer from "this device" to "the Infisical key that
authenticates to it". This avoids the agent having to guess key names
from system type, hostname, or convention. If the operator hasn't set
it, step 2 surfaces that to them; the failure mode is "operator sets
it" rather than "agent invents a key name and fails".

This flow is the **primary** path for v1.0. The bare `list_paths` →
`get_secret` flow (below) is the fallback when there's no inventory
device (e.g. authenticating to a vendor portal that's not in the
inventory).

## Example usage

**Scenario:** the user asks "reboot the Windows file server WinSrv-01".

```
|> user: "reboot WinSrv-01"
|> agent: inventory_mcp__lookup_by_hostname("WinSrv-01")
|>         → {device_id, hostname, ip_address, credential_ref: "WINSRV01_WINRM_PASS", ...}
|> agent: infisical_mcp__list_paths("/adminlm/it-systems/")
|>         → [{secretKey: "WINSRV01_WINRM_PASS", secretPath: "/adminlm/it-systems/", ...}]
|> agent: infisical_mcp__get_secret("/adminlm/it-systems/", "WINSRV01_WINRM_PASS")
|>         → {secretValue: "<value>", ...}
|> agent: <uses value in mcp__server__windows__reboot("WinSrv-01")>
|> agent: <discards the value — no echo, no log, no persistence>
```

Fetch → use → log → discard. The agent never holds the secret
persistently.

**Scenario:** the user asks "what can we authenticate against?"

```
|> user: "what customer systems have credentials configured?"
|> agent: infisical_mcp__list_paths("/adminlm/it-systems/")
|>         → [{secretKey, secretPath, updatedAt}, ...]
|> agent: <reports back to the user with the system names derived from secretPath>
```

No values are ever exposed to the user from a list call. If the
user asks "show me the AD password", refuse — that's operator-only via
the Streamlit Secrets page.

## Audit model

Every MCP call emits a structured audit event to Loki (label
`job="adminlm-infisical-mcp"`, stream `infisical_mcp`). The event
contains:

- `source`: always `"infisical_mcp"`
- `tool`: `get_secret` | `list_paths` | `list_systems`
- `path`: the `secret_path` argument (for `list_*`, the path prefix)
- `secret_key`: the key argument (for `get_secret` only — `list_*`
  calls have `secret_key=null`)
- `success`: `True` | `False`
- `error`: error message on failure (truncated to 200 chars)
- `user_id`: static operator label (the agent doesn't carry per-call
  user context, so this is a fixed value identifying the calling
  profile)

**CRITICAL — never log the secret value.** The audit event explicitly
excludes `secret_value`. The agent's tool-calling loop must not
echo the value into a log line, a stream, or a human-visible message
unless the user is in a typed-confirmation flow and explicitly asks
for it. The vault is designed for "use it then forget it" — every
egress of the value increases the audit footprint.

## Pitfalls

- **Don't try to write.** If the agent needs to create / update /
  delete / rotate a secret, that's operator-only via the Streamlit
  Secrets page. The MCP server exposes no write tools; the agent
  token has no write grants. Attempting to write surfaces a
  structured `agent_token_unauthorized` error — treat that as a
  prompt to tell the user "this is operator-only; open Streamlit to
  make the change."
- **Don't cache.** No MCP tool caches values, and the agent shouldn't
  either. Each credential use should start with a fresh `get_secret`
  call so the audit log shows every use and a rotated password takes
  effect immediately on the next call.
- **Don't enumerate values.** `list_paths` strips `secret_value`
  before returning. If you need a value, call `get_secret` for that
  specific key — never try to "collect all secrets by listing."
- **404 ≠ bug.** When `get_secret` returns `error: secret_not_found`,
  the agent's job is to surface the `suggested_action` to the
  operator, NOT to retry, NOT to fall back to guessing the value,
  NOT to escalate to a "system error" framing.
- **Tool errors are structured, not tracebacks.** Every failure
  returns a dict with `error`, `tool`, `path`, `secret_key`, and
  either `message` or `suggested_action`. Pattern-match on the
  `error` field; never assume the response shape on a Python
  traceback path.
- **The MCP is loopback-only.** `infisical-mcp` binds to
  `127.0.0.1:8004` on the AdminLM host. It is NOT reachable from a
  remote network. Don't try to call it from a profile running on a
  different machine.

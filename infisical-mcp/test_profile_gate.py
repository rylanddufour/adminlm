"""Profile-gate test for infisical-mcp (BACKLOG #94 Phase 5).

Verifies the three properties the it_admin fix depends on:

  1. A request with X-Hermes-Profile: it_admin  -> allowed.
  2. A request with X-Hermes-Profile: default   -> denied (the default
     profile must not read the customer vault).
  3. A request with NO profile header           -> denied (fail closed).
  4. list_systems returns [] on a flat vault     -> no leftover empty
     folder can be reported as a configured "system".

Run it INSIDE the infisical-mcp container (it needs fastmcp + a local
MCP endpoint):

    docker exec infisical-mcp python /app/test_profile_gate.py
"""

from __future__ import annotations

import asyncio
import sys

from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport

URL = "http://127.0.0.1:8004/mcp"


async def call(tool: str, args: dict, profile: str | None) -> tuple[bool, str]:
    """Return (allowed, detail) for one tool call."""
    headers = {"X-Hermes-Profile": profile} if profile else {}
    transport = StreamableHttpTransport(URL, headers=headers)
    async with Client(transport) as client:
        try:
            result = await client.call_tool(tool, args)
        except Exception as exc:  # denied -> ToolError surfaces here
            return False, f"{type(exc).__name__}: {exc}"
        texts = []
        for item in getattr(result, "content", []) or []:
            text = getattr(item, "text", None)
            if text:
                texts.append(text)
        return True, " | ".join(texts)


async def main() -> int:
    failures: list[str] = []

    def check(desc: str, ok: bool, detail: str = "") -> None:
        print(("PASS " if ok else "FAIL ") + desc + (" -> " + detail if detail else ""))
        if not ok:
            failures.append(desc)

    # 1. it_admin is allowed
    ok, detail = await call("list_paths", {"path_prefix": "/adminlm/it-systems/"}, "it_admin")
    check("list_paths as it_admin is allowed", ok, detail[:200])
    check("it_admin sees the key1 secret", ok and "key1" in detail, detail[:200])

    # 2. the default profile is denied
    ok, detail = await call("list_paths", {"path_prefix": "/adminlm/it-systems/"}, "default")
    check("list_paths as default is DENIED", not ok, detail[:160])

    # 3. no header -> fail closed
    ok, detail = await call("list_paths", {"path_prefix": "/adminlm/it-systems/"}, None)
    check("list_paths with NO profile header is DENIED", not ok, detail[:160])

    # 4. get_secret is gated too. It declares -> dict, so a denial comes
    #    back as a structured {error: profile_not_allowed} payload (the
    #    same shape as its other failure modes) rather than a raised
    #    ToolError. Either form counts as denied.
    ok, detail = await call("get_secret", {"secret_path": "/adminlm/it-systems/", "secret_key": "key1"}, "default")
    denied_as_dict = "profile_not_allowed" in detail
    check("get_secret as default is DENIED", (not ok) or denied_as_dict, detail[:160])
    check("get_secret denial leaks no secret value",
          "secretValue" not in detail and "key1_value" not in detail,
          detail[:120])

    # 5. list_systems must not surface empty leftover folders
    ok, detail = await call("list_systems", {"path_prefix": "/adminlm/it-systems/"}, "it_admin")
    check("list_systems as it_admin is allowed", ok, detail[:120])
    check(
        "list_systems returns no empty leftover folder (e.g. 'ad')",
        ok and "ad" not in detail.replace("shadow", ""),
        detail[:200],
    )

    print()
    print(f"FAILURES: {len(failures)}")
    for f in failures:
        print("  -", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

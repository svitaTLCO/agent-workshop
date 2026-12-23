---
name: mcp-client-proof
description: Prove that an MCP server, MCP app page or .mcpb connector works in the client people really use, after building, packaging or updating it. Use when a tool, schema or page changes, before delivering a connector, when an update does not show up in the client, or when a client does not start the server, rejects a tool or hides a result. Do NOT use to choose which MCP servers to attach (mcp-essentials) or for ordinary HTTP APIs.
license: Apache-2.0
---

# MCP Client Proof

A green test suite proves the source. The client runs an installed copy, with its own caches, limits and rules.

Token budget: this file only. Load `references/symptoms.md` when a client shows something old, nothing, or an error. `scripts/mcp-snapshot.py` runs without being read (`--help`; Python 3.8+). For any other request to a server use the official Inspector: `npx @modelcontextprotocol/inspector --cli <server> --method tools/list`.

## Before packaging

1. **Know the clients:** which ones, which versions, local or remote server, protocol version. Revision 2026-07-28 has no `initialize`; many clients still need it. A new server answers both unless every client is known to be new; for an existing one, report the gap instead of adding it unasked.
2. **Raise the version at every delivery,** in all the places that hold it (manifest, package file, the version the server announces), with a test that they agree. A client may keep the installed copy when the number is the same.
3. **Changed page, changed address.** Clients cache an app page by its `ui://` address: build the address from the version, so nobody has to remember.
4. **No visible effect at start.** Clients start the server several times, also as a probe they close at once. Opening a browser, writing, or renewing a token belongs to a tool call.
5. **Results a model accepts:** facts, not orders ("3 invoices found", not "You must now call..."); below the client's size limit (page long lists); errors with `isError` and the reason in words.

Fix delivery defects. When a fix changes wording or behaviour the author chose, say so in the report.

## Prove the package

Keep the delivered package first: a build script may overwrite it, and it is the term of comparison.

6. **Start the file you will deliver,** not the source: `mcp-snapshot.py take --package <file>.mcpb --save new.json`. It unpacks it in an empty folder and starts it with an empty home, so a missing dependency shows up. Add `--call TOOL JSON` for every new or changed tool, and repeat with each optional setting filled in (`--set`): a file loaded only on one path is missing only there. Read the answers against point 5.
7. **Compare with the version in use:** `mcp-snapshot.py compare old.json new.json`. `--package` also accepts an installed folder: use it when the old package is lost, or to see whether a colleague really has the delivered files. A STOP or a "not checked" blocks the delivery. Behaviour is not compared: tell the users what a tool or a setting now does differently.

## Prove the client

8. **Install it like a user** and restart the client completely: tool schemas may be read only at start. Use a separate profile, project or configuration when the client allows it; changing the user's own configuration needs their agreement. Say so before a proof that spends their model quota.
9. **Read the version that is running** from the client's log and from the installed manifest. If they disagree, compare the installed files with the package: the announced number may be the wrong one. "Connected" or "registered" does not prove it.
10. **Call each new or changed tool from the client,** in a conversation, with a random value you invent now. Then find that value on the other side: server log, the client's MCP log, record. A plausible answer from the model proves nothing: it can answer without calling. If the tool takes only known values, the random one proves the call and a real one proves the result. Open every changed page in a client that shows pages and look at it.
11. **Try what must fail:** a write on a read-only server, a missing permission, wrong input (`--refuse` on the package, then in the client). The refusal must reach the user in words.
12. **Cut the network once** (remote servers): a temporary failure must not sign the user out, and the next call works.
13. **Clean up:** test server, records, configuration, sign-ins, one by one from a list, never by a name pattern. The user's own servers stay as they were.

Client commands that touch nothing else:

| Client | Isolated proof |
|---|---|
| Claude Code | unpack the package, copy its `mcp_config` with the settings filled in into `<file>.json`, then from an empty folder: `claude -p "<request>" --mcp-config <file>.json --strict-mcp-config --setting-sources "" --no-session-persistence --allowedTools "mcp__<server>__<tool>" --output-format stream-json --verbose < /dev/null`. Shows connection, call and result, not the pages |
| OpenCode | `opencode.json` with `mcp.servers.<name>` in an empty test folder; `opencode mcp list` proves only the connection, and the first run may come back empty while the service starts: repeat it |
| Claude Desktop | no separate profile: ask first, install the file, restart, read `mcp-server-<name>.log` |

Client not available to you? Prepare the exact steps and the random value for the user, and report "not proven in <client>".

Example: "the connector is updated but the chat shows the old page" → installed folder identical to the 1.4.0 package, so the installation worked; no `resources/read` in the log after the last start, and compare says STOP, page changed at the same address → 1.4.1 with the page at `ui://orders/app-1.4.1.html` → reinstalled, client restarted → log shows 1.4.1 and the call with `zq-7731`, new page seen.

Quality gate: quote (1) the package version and the version read in the client, (2) the compare result, (3) one line per client, with its version: random value found on the server side for each changed tool, changed pages seen, or "not proven", (4) the refused request, (5) what was cleaned up.

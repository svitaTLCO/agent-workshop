# Symptoms, causes, checks

Load when a client shows something old, nothing, or an error. Go from top to bottom: the first rows are the most frequent. Paths and limits were seen in 2026 and change with client versions: check before relying on them.

## The client shows the old version

| Check, in this order | Meaning |
|---|---|
| Installed folder against the delivered package (`mcp-snapshot.py take` on both, then `compare`) | Different: the installation did not happen. An organization catalog and the personal profile may need two separate updates |
| Log and installed manifest give different versions | The server announces a number nobody raised: the files decide |
| Same version number as before | The client had no reason to replace it: raise it |
| Full restart of the client, not only of the window | Schemas and code are read at start |
| `resources/read` in the log after the last start | Missing: the page comes from the cache. Give it a new address; check `ttlMs` on servers of revision 2026-07-28 |
| An old conversation | It may keep the old tool list: try in a new one |

## The server does not start or disappears

- **"Connection closed" and nothing else:** the real error is often in the client's main log, or on standard error. Start the package with `mcp-snapshot.py take`.
- **"Cannot find module" only after installation:** a file loaded at run time was not bundled. Use static imports, and test with all optional settings filled in.
- **Never enabled:** a required setting without a saved value. Some clients ignore its default. Put a fixed value in the launch configuration instead of asking for it.
- **Works from a terminal, not from the client:** the client has another PATH, home and working folder. Use absolute paths or files inside the package.
- **Random disconnections:** something prints on standard output. Logs go to standard error.
- **"Unsupported protocol version", or `initialize` refused:** client and server speak different revisions. A server only for 2026-07-28 cannot serve older clients.
- **Works, then asks to sign in again:** several processes renew the same rotating token, or a network error is treated as a refusal. Renew only on request, with a lock, and delete credentials only on an explicit refusal.

## The tool is there but does not work

- **Not in the list:** name with characters outside `A-Z a-z 0-9 _ -`, or too long once the client adds its prefix; schema that is not an object; tool filtered by a permission rule.
- **The model does not call it:** the description does not say when to use it, or another tool looks the same. Change the description, not the prompt of the proof.
- **The model refuses or ignores a result:** look first for text that gives orders, which reads like an injected instruction, and for values the client masks (domains, keys, addresses). Return neutral facts, and identifiers the client does not mask. Then look at the code.
- **Result cut or replaced by a file:** too large. Claude Code by default allows 25,000 tokens and moves text over 50,000 characters to a file. Return pages and a total.
- **It works for you, not for a colleague:** their permissions, their profile, or a client older than yours.

## Where to look

- Claude Code: `claude mcp list`, `/mcp` in a session, `claude --debug mcp`.
- Claude Desktop: `main.log` and `mcp-server-<name>.log` in its log folder (Windows: `%LOCALAPPDATA%\Claude\logs`, older `%APPDATA%\Claude\logs`; macOS: `~/Library/Logs/Claude`).
- OpenCode: `opencode mcp list --print-logs`.
- Any server: write start, version, process number and each call to standard error or a file. Without this line on your side the proof has nothing to find.

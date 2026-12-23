#!/usr/bin/env python3
"""Regression test for skills/mcp-client-proof/scripts/mcp-snapshot.py."""
import json
import os
import subprocess
import sys
import tempfile
import zipfile

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "mcp-client-proof", "scripts", "mcp-snapshot.py")
SERVER = r'''
import json, os, sys
V = os.environ.get("ANNOUNCE", "1.0.0"); MODE = os.environ.get("MODE", "both")
TOOLS = [{"name": n, "description": "Finds " + n, "inputSchema": {"type": "object", "properties": {"q": {"type": "string"}}, "required": R}}
         for n, R in json.loads(os.environ.get("TOOLS", '[["orders", []], ["secrets", []]]'))]
INFO = {"name": "sample", "version": V}
if MODE == "noisy": print("server ready", flush=True)
if MODE == "local": import module_that_exists_only_in_the_project
def answer(m):
    method, p = m["method"], m.get("params", {}); modern = "io.modelcontextprotocol/protocolVersion" in p.get("_meta", {})
    caps = {"tools": {}, "resources": {}}
    if method == "initialize" and MODE != "modern": return {"protocolVersion": "2025-06-18", "capabilities": caps, "serverInfo": INFO}
    if method == "server/discover" and MODE != "legacy":
        return {"resultType": "complete", "supportedVersions": ["2026-07-28"], "capabilities": caps, "_meta": {"io.modelcontextprotocol/serverInfo": INFO}}
    if method == "tools/list":
        first = not p.get("cursor")
        return {"tools": TOOLS[:1] if first else TOOLS[1:], **({"nextCursor": "2"} if first and len(TOOLS) > 1 else {})}
    if method == "resources/list": return {"resources": [{"uri": os.environ.get("ADDRESS", "ui://sample/app.html"), "name": "app"}, {"uri": "file:///x", "name": "x"}]}
    if method == "resources/read": return {"contents": [{"uri": p["uri"], "text": os.environ.get("PAGE", "<p>one</p>")}]}
    if method == "tools/call":
        if p["arguments"]["q"] == "bad": return {"isError": True, "content": [{"type": "text", "text": "no such order"}]}
        if p["arguments"].get("q") == "env": return {"content": [{"type": "text", "text": ",".join(sorted(os.environ)) + " in " + os.getcwd()}]}
        return {"content": [{"type": "text", "text": "x" * int(p["arguments"].get("q", 3))}]}
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m: continue
    r = answer(m)
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], **({"result": r} if r is not None else {"error": {"code": -32601, "message": "unknown"}})}), flush=True)
'''
failed = 0


def check(name, code, texts, *arguments, env=None):
    global failed
    result = subprocess.run([sys.executable, TOOL, *arguments], capture_output=True, text=True, encoding="utf-8",
                            env={**os.environ, **(env or {})})
    output = result.stdout + result.stderr
    bad = [t for t in texts if (t[1:] in output if t.startswith("!") else t not in output)]
    if result.returncode != code or bad:
        failed += 1
        print(f"FAIL: {name}: exit {result.returncode} instead of {code}, texts {bad}\n{output}", file=sys.stderr)


with tempfile.TemporaryDirectory() as folder:
    os.chdir(folder)

    def package(file, version="1.0.0", extra="", launch=None, **manifest):
        content = {"manifest_version": "0.3", "name": "sample", "version": version, "server": {"type": "python", "entry_point": "server/main.py",
                   "mcp_config": {"command": sys.executable, "args": ["${__dirname}/server/main.py"], "env": {"ANNOUNCE": version, **(launch or {})}}}, **manifest}
        with zipfile.ZipFile(file, "w") as z:
            z.writestr("manifest.json", json.dumps(content))
            z.writestr("server/main.py", SERVER + extra)
        return "take", "--package", file

    def save(name):
        return "--save", name

    check("good package", 0, ["sample 1.0.0", "2025-06-18, 2026-07-28", "2: orders, secrets", "ui://sample/app.html: 'one'", "to settle: 0"],
          *package("a.mcpb"), *save("a.json"))
    check("never overwrites", 2, ["a.json exists"], *package("a.mcpb"), *save("a.json"))
    check("identical", 0, ["identical", "to settle: 0"], "compare", "a.json", "a.json")

    check("rebuilt with a fix", 0, [], *package("b.mcpb", extra="\n# fix\n"), *save("b.json"))
    check("same version, other content", 1, ["STOP  different content, same package version 1.0.0", "server/main.py"], "compare", "a.json", "b.json")
    check("new version", 0, [], *package("c.mcpb", "1.1.0", launch={"TOOLS": '[["orders", ["q"]], ["refunds", []]]'}), *save("c.json"))
    check("clean update", 0, ["package   1.0.0 -> 1.1.0", "server    1.0.0 -> 1.1.0", "orders: inputSchema", "added     refunds", "removed   secrets", "orders now requires q", "to settle: 0"], "compare", "a.json", "c.json")
    check("new page", 0, [], *package("d.mcpb", "1.2.0", launch={"PAGE": "<p>two</p>"}), *save("d.json"))
    check("page at the old address", 1, ["STOP  the page changed but not its address"], "compare", "a.json", "d.json")

    os.mkdir("installed")
    with zipfile.ZipFile("a.mcpb") as z:
        z.extractall("installed")
    check("installed copy", 0, [], "take", "--package", "installed", *save("installed.json"))
    check("installed copy is the package", 0, ["files     identical"], "compare", "a.json", "installed.json")
    check("new address", 0, [], *package("h.mcpb", "1.3.0", launch={"PAGE": "<p>two</p>", "ADDRESS": "ui://sample/app-2.html"}), *save("h.json"))
    check("page at a new address", 0, ["page gone ui://sample/app.html", "page new  ui://sample/app-2.html"], "compare", "a.json", "h.json")
    check("announced version", 1, ["the server says version 0.9.0, the package 1.0.0"], *package("e.mcpb", launch={"ANNOUNCE": "0.9.0"}))
    check("declared tools", 1, ["the manifest lists other tools: refunds, secrets"], *package("e.mcpb", tools=[{"name": "orders"}, {"name": "refunds"}]))
    check("local dependency", 2, ["module_that_exists_only_in_the_project"], *package("e.mcpb", launch={"MODE": "local"}))
    check("noise", 1, ["STOP  text on standard output", "server ready"], *package("e.mcpb", launch={"MODE": "noisy"}))
    settings = {"token": {"type": "string", "title": "T", "required": True, "default": "x"}, "page": {"type": "string", "title": "P"}}
    check("required setting", 2, ["--set token="], *package("f.mcpb", launch={"PAGE": "${user_config.page}"}, user_config=settings))
    check("setting given", 0, ["some clients ignore it"], *package("f.mcpb", user_config=settings), "--set", "token=abc")
    check("unknown setting", 2, ["no user_config other"], *package("f.mcpb"), "--set", "other=1")
    with zipfile.ZipFile("g.mcpb", "w") as z:
        z.writestr("../outside.txt", "x")
    check("unsafe path", 2, ["unsafe path"], "take", "--package", "g.mcpb")
    check("not a package", 2, ["cannot read the package"], "take", "--package", "a.json")

    with open("main.py", "w", encoding="utf-8") as f:
        f.write(SERVER)
    source = ("--", sys.executable, os.path.abspath("main.py"))

    def mode(value):
        return {"env": {"MODE": value, "SECRET_TOKEN": "s"}}

    check("source, old protocol only", 0, ["not the delivered file", "protocol  2025-06-18\n"], "take", *save("old.json"), "--env", "MODE", *source, **mode("legacy"))
    check("source, new protocol only", 0, ["protocol  2026-07-28\n"], "take", *save("new.json"), "--env", "MODE", *source, **mode("modern"))
    check("older clients left out", 1, ["no longer answers protocol 2025-06-18"], "compare", "old.json", "new.json")
    check("call", 0, ["call      orders: ", "xxx"], "take", "--call", "orders", '{"q": "3"}', *source)
    check("clean environment", 0, ["HOME", "!SECRET_TOKEN", " in "], "take", "--call", "orders", '{"q": "env"}', *source, **mode("both"))
    check("tool error", 1, ["STOP  orders answered with an error", "no such order"], "take", "--call", "orders", '{"q": "bad"}', *source)
    check("two calls", 1, ["orders: 33", "STOP  secrets: the server closed during tools/call", "KeyError"],
          "take", "--call", "orders", '{"q": "3"}', "--call", "secrets", "{}", *source)
    check("expected refusal", 0, ["refuse    orders: error", "not called: orders, secrets"], "take", "--refuse", "orders", '{"q": "bad"}', *source)
    check("missing refusal", 1, ["STOP  orders accepted"], "take", "--refuse", "orders", '{"q": "3"}', *source)
    check("arguments not JSON", 2, ["not JSON"], "take", "--call", "orders", "{q}", *source)
    check("large answer", 1, ["more than 50000 characters"], "take", "--call", "orders", '{"q": "60000"}', *source)
    check("no such tool", 2, ["no tool nothing"], "take", "--call", "nothing", "{}", *source)
    check("not a server", 2, ["the server closed during initialize"], "take", "--", sys.executable, "-c", "pass")
    check("silent server", 2, ["no answer to initialize in 1 s"], "take", "--timeout", "1", "--", sys.executable, "-c", "import time; time.sleep(30)")
    check("no program", 2, ["cannot start"], "take", "--", "no-such-program-here")
    os.chdir("/")

if failed:
    sys.exit(f"test-mcp-snapshot: {failed} failed")
print("test-mcp-snapshot: all checks passed")

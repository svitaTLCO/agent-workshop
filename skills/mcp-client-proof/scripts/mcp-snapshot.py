#!/usr/bin/env python3
"""Start an MCP server the way a client does, record what it offers, and compare two records.

  mcp-snapshot.py take --package server.mcpb [--set KEY=VALUE]... --save new.json
  mcp-snapshot.py take --package installed-folder --save installed.json
  mcp-snapshot.py take [--call TOOL '{"arg": 1}'] --save new.json -- node dist/server.js
  mcp-snapshot.py compare old.json new.json

take starts the server twice from an empty folder, with an empty home and only basic variables: once with the
initialize handshake (protocol 2025-11-25 and earlier), once with server/discover (2026-07-28). A package, or the
folder of an installed one, is copied to a temporary folder first. --set fills the package's user_config, --env passes
one variable by name. Only stdio servers: for HTTP use the MCP Inspector
(npx @modelcontextprotocol/inspector --cli URL --method tools/list).
The server's code runs with your permissions: use it on your own packages. --call and --refuse really run the tool;
both can be repeated. compare sees names, descriptions, schemas, pages and files, not behaviour.
STOP lines block a delivery, and so does "not checked". Exit: 0 no STOP, 1 STOP found, 2 not checked.
"""
import argparse
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

LEGACY, MODERN = "2025-11-25", "2026-07-28"
META = "io.modelcontextprotocol/"
CLIENT = {"name": "mcp-snapshot", "version": "1"}
KEEP = ("PATH", "SYSTEMROOT", "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "WINDIR", "LANG", "PROGRAMFILES")
LARGE = 50_000
stops = 0


class NotChecked(Exception):
    pass


def stop(text):
    global stops
    stops += 1
    print(f"STOP  {text}")


def note(text):
    print(f"note  {text}")


def digest(value):
    data = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(data).hexdigest()


class Server:
    """One process speaking JSON-RPC, one message per line."""

    def __init__(self, command, environment, timeout, modern):
        self.home = tempfile.mkdtemp(prefix="mcp-home-")
        env = {k: v for k, v in os.environ.items() if k.upper() in KEEP}
        env.update({k: self.home for k in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR")})
        env.update(environment)
        self.timeout, self.modern, self.number, self.noise = timeout, modern, 0, []
        self.version = MODERN if modern else LEGACY
        program = shutil.which(command[0], path=env.get("PATH")) or command[0]
        try:
            self.process = subprocess.Popen([program, *command[1:]], cwd=self.home, env=env, stdin=subprocess.PIPE,
                                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError as error:
            shutil.rmtree(self.home, ignore_errors=True)
            raise NotChecked(f"cannot start {command[0]}: {error}")
        self.lines, self.errors = queue.Queue(), []
        self.readers = [threading.Thread(target=self.read_output, daemon=True), threading.Thread(target=self.read_errors, daemon=True)]
        for reader in self.readers:
            reader.start()

    def read_output(self):
        for line in self.process.stdout:
            self.lines.put(line.decode("utf-8", "replace").strip())
        self.lines.put(None)

    def read_errors(self):
        for line in self.process.stderr:
            self.errors.append(line.decode("utf-8", "replace").rstrip())

    def send(self, message):
        try:
            self.process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}).encode() + b"\n")
            self.process.stdin.flush()
        except OSError:
            pass

    def ask(self, method, params=None, timeout=None):
        """The whole answer: a dictionary with result or error."""
        self.number += 1
        params = dict(params or {})
        if self.modern:
            params["_meta"] = {META + "protocolVersion": self.version, META + "clientInfo": CLIENT, META + "clientCapabilities": {}}
        self.send({"id": self.number, "method": method, "params": params})
        end = time.monotonic() + (timeout or self.timeout)
        while True:
            try:
                line = self.lines.get(timeout=max(0.01, end - time.monotonic()))
            except queue.Empty:
                raise NotChecked(f"no answer to {method} in {timeout or self.timeout:g} s")
            if line is None:
                self.readers[1].join(1)
                raise NotChecked(f"the server closed during {method}: " + " | ".join(self.errors[-4:])[-600:])
            if not line:
                continue
            try:
                message = json.loads(line)
            except ValueError:
                message = None
            if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
                self.noise.append(line[:120])
            elif message.get("id") == self.number and "method" not in message:
                return message
            elif "method" in message and "id" in message:
                self.send({"id": message["id"], "error": {"code": -32601, "message": "not supported by mcp-snapshot"}})

    def result(self, method, params=None):
        answer = self.ask(method, params)
        if "error" in answer:
            raise NotChecked(f"{method} refused: {json.dumps(answer['error'], ensure_ascii=False)[:300]}")
        return answer["result"]

    def every(self, method, key):
        found, cursor = [], None
        while True:
            page = self.result(method, {"cursor": cursor} if cursor else {})
            found += page.get(key, [])
            cursor = page.get("nextCursor")
            if not cursor:
                return found

    def close(self):
        try:
            self.process.stdin.close()
        except OSError:
            pass
        try:
            self.process.wait(3)
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.process.pid)], capture_output=True)
            else:
                self.process.kill()
            self.process.wait()
        for reader in self.readers:
            reader.join(1)
        shutil.rmtree(self.home, ignore_errors=True)


def connect(server):
    """Identity and capabilities, or None when the server does not speak this protocol era."""
    if not server.modern:
        answer = server.ask("initialize", {"protocolVersion": LEGACY, "capabilities": {}, "clientInfo": CLIENT})
        if "error" in answer:
            return None
        server.send({"method": "notifications/initialized"})
        found = answer["result"]
        return {"info": found.get("serverInfo") or {}, "protocol": found.get("protocolVersion"),
                "capabilities": found.get("capabilities") or {}, "instructions": found.get("instructions")}
    try:
        answer = server.ask("server/discover", timeout=min(server.timeout, 8))
    except NotChecked:
        return None
    found = answer.get("result")
    if not found or MODERN not in found.get("supportedVersions", []):
        return None
    return {"info": (found.get("_meta") or {}).get(META + "serverInfo") or {}, "protocol": MODERN,
            "capabilities": found.get("capabilities") or {}, "instructions": found.get("instructions")}


def inventory(server, capabilities):
    tools = server.every("tools/list", "tools") if "tools" in capabilities else []
    pages = {}
    if "resources" in capabilities:
        for item in server.every("resources/list", "resources"):
            if item["uri"].startswith("ui://"):
                read = server.result("resources/read", {"uri": item["uri"]})
                texts = [c.get("text") or c.get("blob") or "" for c in read.get("contents", [])]
                visible = re.sub(r"(?is)<(script|style)\b.*?</\1>|<[^>]*>", " ", " ".join(texts))
                pages[item["uri"]] = {"content": digest(texts), "text": " ".join(visible.split())[:200]}
    return tools, pages


def unpack(path, folder, settings):
    """Manifest, contents, start command and variables of an .mcpb file or of an installed folder."""
    contents = {}
    try:
        if os.path.isdir(path):
            shutil.copytree(path, folder, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            with zipfile.ZipFile(path) as archive:
                for name in archive.namelist():
                    if name.startswith(("/", "\\")) or ".." in re.split(r"[/\\]", name) or ":" in name:
                        raise NotChecked(f"unsafe path in the package: {name}")
                archive.extractall(folder)
        for parent, _, names in os.walk(folder):
            for name in names:
                file = os.path.join(parent, name)
                with open(file, "rb") as f:
                    contents[os.path.relpath(file, folder).replace(os.sep, "/")] = digest(f.read())
        with open(os.path.join(folder, "manifest.json"), encoding="utf-8") as f:
            manifest = json.load(f)
        launch = dict(manifest["server"]["mcp_config"])
    except (OSError, zipfile.BadZipFile, KeyError, TypeError, ValueError) as error:
        raise NotChecked(f"cannot read the package: {error!r}")
    platform = {"win32": "win32", "darwin": "darwin"}.get(sys.platform, "linux")
    launch.update((launch.get("platform_overrides") or {}).get(platform) or {})
    fields = manifest.get("user_config") or {}
    values = {}
    for key, field in fields.items():
        if key in settings:
            values[key] = settings[key]
        elif field.get("required"):
            raise NotChecked(f"the package requires a value for {key}: --set {key}=...")
        elif "default" in field:
            values[key] = field["default"]
        if field.get("required") and "default" in field:
            note(f"user_config {key} is required and has a default: some clients ignore it and do not start the server")
    for key in settings:
        if key not in fields:
            raise NotChecked(f"the package has no user_config {key}")

    def fill(text):
        text = str(text).replace("${__dirname}", folder).replace("${/}", os.sep)
        return re.sub(r"\$\{user_config\.([^}]+)\}", lambda m: str(values.get(m.group(1), "")), text)

    command = [fill(launch["command"]), *(fill(x) for x in launch.get("args", []))]
    return manifest, contents, command, {k: fill(v) for k, v in (launch.get("env") or {}).items()}


def take(options):
    if options.save and os.path.exists(options.save):
        raise NotChecked(f"{options.save} exists: keep it and choose another name")
    settings = dict(x.split("=", 1) for x in options.set)
    calls = []
    for refuse, given in ((False, options.call), (True, options.refuse)):
        for name, arguments in given:
            try:
                calls.append((name, json.loads(arguments), refuse))
            except ValueError as error:
                raise NotChecked(f"the arguments of {name} are not JSON: {error}")
    environment = {}
    for name in options.env:
        if name not in os.environ:
            raise NotChecked(f"variable {name} is not set")
        environment[name] = os.environ[name]
    folder = tempfile.mkdtemp(prefix="mcp-package-")
    record = {"source": options.package or " ".join(options.command), "version": None, "content": None}
    try:
        manifest, command = {}, options.command
        if options.package:
            manifest, contents, command, more = unpack(options.package, folder, settings)
            environment = {**more, **environment}
            record.update(version=manifest.get("version"), content=digest(contents), files=contents)
        eras = {}
        for modern in (False, True):
            server = Server(command, environment, options.timeout, modern)
            try:
                found = connect(server)
                if found:
                    tools, pages = inventory(server, found["capabilities"])
                    eras[found["protocol"]] = {**found, "tools": tools, "pages": pages}
                    for name, _, _ in calls:
                        if name not in {t["name"] for t in tools}:
                            raise NotChecked(f"the server has no tool {name}")
                    if len(eras) == 1:
                        all(call(server, *one) for one in calls)
                if server.noise:
                    stop(f"text on standard output that is not protocol, clients may disconnect: {server.noise[0]!r}")
            finally:
                server.close()
        if not eras:
            raise NotChecked("the server answers neither initialize nor server/discover")
    finally:
        shutil.rmtree(folder, ignore_errors=True)

    first = next(iter(eras.values()))
    tools = {t["name"]: t for t in first["tools"]}
    record.update(server=first["info"], protocols=sorted(eras), instructions=first["instructions"], tools=tools, pages=first["pages"])
    print(f"server    {first['info'].get('name')} {first['info'].get('version')}")
    print(f"package   {record['version']}  content {record['content'][:12]}" if options.package else "package   none: this is not the delivered file")
    print(f"protocol  {', '.join(sorted(eras))}")
    print(f"tools     {len(tools)}: {', '.join(tools)}")
    for uri in first["pages"]:
        print(f"page      {uri}: {first['pages'][uri]['text'][:80]!r}")
    if options.package and first["info"].get("version") != manifest.get("version"):
        stop(f"the server says version {first['info'].get('version')}, the package {manifest.get('version')}: "
             "the client log cannot tell which one runs")
    if len(eras) == 2 and digest(list(eras.values())[0]["tools"]) != digest(list(eras.values())[1]["tools"]):
        stop("the tools differ between the two protocol versions")
    declared = {t["name"] for t in manifest.get("tools") or []}
    if declared and declared != set(tools) and not manifest.get("tools_generated"):
        stop(f"the manifest lists other tools: {', '.join(sorted(declared ^ set(tools)))}")
    if len(first["tools"]) != len(tools):
        stop("two tools have the same name")
    for name, tool in tools.items():
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name):
            stop(f"tool name not accepted by every client: {name}")
        if not tool.get("description"):
            stop(f"tool without a description: {name}")
        if (tool.get("inputSchema") or {}).get("type") != "object":
            stop(f"the input schema of {name} is not an object")
    silent = [n for n in tools if n not in {name for name, _, refuse in calls if not refuse}]
    if silent:
        note(f"tools listed but not called: {', '.join(silent)}")
    if options.save:
        with open(options.save, "x", encoding="utf-8") as f:
            json.dump(record, f, indent=2, ensure_ascii=False)


def call(server, name, arguments, refuse):
    """Call one tool; with refuse the only good answer is an error. False when the server is gone."""
    try:
        answer = server.ask("tools/call", {"name": name, "arguments": arguments})
    except NotChecked as error:
        stop(f"{name}: {error}")
        return False
    result = answer.get("result") or {"isError": True, "content": answer.get("error")}
    text = json.dumps(result.get("content", []), ensure_ascii=False)
    failed = bool(result.get("isError"))
    print(f"{'refuse' if refuse else 'call':<9} {name}: {'error, ' if failed else ''}{len(text)} characters: {text[:300]}")
    if refuse and not failed:
        stop(f"{name} accepted a request that must be refused")
    elif failed and not refuse:
        stop(f"{name} answered with an error")
    if len(text) > LARGE:
        stop(f"{name} answered with more than {LARGE} characters: clients cut it or move it to a file")
    return True


def compare(options):
    records = []
    for path in (options.old, options.new):
        try:
            with open(path, encoding="utf-8") as f:
                records.append(json.load(f))
        except (OSError, ValueError) as error:
            raise NotChecked(f"cannot read {path}: {error}")
    old, new = records
    if old["version"] and new["version"]:
        print(f"package   {old['version']} -> {new['version']}")
    print(f"server    {old['server'].get('version')} -> {new['server'].get('version')}")
    before, after = old["tools"], new["tools"]
    changed = [n for n in after if n in before and digest(after[n]) != digest(before[n])]
    for word, names in (("added", [n for n in after if n not in before]), ("removed", [n for n in before if n not in after]),
                        ("changed", changed)):
        if names:
            print(f"{word:<9} {', '.join(names)}")
    for name in changed:
        parts = [k for k in sorted({*before[name], *after[name]}) if before[name].get(k) != after[name].get(k)]
        print(f"          {name}: {', '.join(parts)}")
    for word, uris in (("page gone", set(old["pages"]) - set(new["pages"])), ("page new", set(new["pages"]) - set(old["pages"]))):
        for uri in sorted(uris):
            print(f"{word:<9} {uri}")
    different = old["content"] != new["content"] if old["content"] and new["content"] else \
        (before, old["pages"], old["instructions"]) != (after, new["pages"], new["instructions"])
    same = old["server"].get("version") == new["server"].get("version")
    if different and old["version"] and old["version"] == new["version"]:
        stop(f"different content, same package version {new['version']}: clients keep the installed one")
    elif different and same:
        stop(f"different content, both servers announce {new['server'].get('version')}: the client log cannot tell which one runs")
    for uri, page in new["pages"].items():
        if uri in old["pages"] and old["pages"][uri]["content"] != page["content"]:
            stop(f"the page changed but not its address, a client may show the old one: {uri}")
    for name in changed:
        more = set((after[name].get("inputSchema") or {}).get("required", [])) - set((before[name].get("inputSchema") or {}).get("required", []))
        if more:
            note(f"{name} now requires {', '.join(sorted(more))}: saved prompts and running sessions still use the old form")
    if old["content"] and new["content"]:
        a, b = old["files"], new["files"]
        names = [n for n in sorted({*a, *b}) if a.get(n) != b.get(n)]
        print(f"files     {len(names)} different: {', '.join(names[:8])}{' ...' if len(names) > 8 else ''}" if names else "files     identical")
    lost = set(old["protocols"]) - set(new["protocols"])
    if lost:
        stop(f"no longer answers protocol {', '.join(sorted(lost))}: older clients cannot connect")


def main():
    arguments, command = sys.argv[1:], []
    if "--" in arguments:
        cut = arguments.index("--")
        arguments, command = arguments[:cut], arguments[cut + 1:]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="action", required=True)
    one = commands.add_parser("take", help="start a server and record what it offers")
    one.add_argument("--package", metavar="PATH", help=".mcpb file, or the folder of an installed one")
    one.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="user_config value of the package")
    one.add_argument("--env", action="append", default=[], metavar="NAME", help="pass this variable to the server")
    one.add_argument("--call", nargs=2, action="append", default=[], metavar=("TOOL", "JSON"), help="also call this tool")
    one.add_argument("--refuse", nargs=2, action="append", default=[], metavar=("TOOL", "JSON"), help="call that must end in an error")
    one.add_argument("--timeout", type=float, default=20, metavar="SECONDS")
    one.add_argument("--save", metavar="JSON", help="never overwrites")
    two = commands.add_parser("compare", help="compare two records")
    two.add_argument("old")
    two.add_argument("new")
    options = parser.parse_args(arguments)
    if options.action == "take":
        options.command = command
        if bool(options.package) == bool(command):
            parser.error("take needs --package PATH or -- COMMAND")
        if any("=" not in x for x in options.set) or (options.set and not options.package):
            parser.error("--set needs KEY=VALUE and --package")
    try:
        (take if options.action == "take" else compare)(options)
    except NotChecked as error:
        print(f"mcp-snapshot: not checked: {error}", file=sys.stderr)
        sys.exit(2)
    print(f"# to settle: {stops}")
    sys.exit(1 if stops else 0)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()

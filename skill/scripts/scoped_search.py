"""Scoped search and optional fixed project validation for a single supervised Qwen pass."""

import hashlib
import json
import os
import selectors
import shlex
import shutil
import stat
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checkout
import edits
import receipts
import validation
import workspace

TIMEOUT = 60
OUTPUT_LIMIT = 24000
TOOL: dict = {
    "name": "search",
    "description": (
        "Search an authorized directory, relative to the repository or absolute. "
        "Use tracked for git ls-files, files for rg --files including new files, "
        "or text with a ripgrep regex. Pick the smallest directory. "
        "Optional glob filters files in files/text mode (e.g. *.txt). "
        "Results may be partial. Request an explicit read grant for exact files."
    ),
    "annotations": {"readOnlyHint": True},
    "inputSchema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["mode"],
        "properties": {
            "mode": {"type": "string", "enum": ["tracked", "files", "text"]},
            "directory": {"type": "string", "default": "."},
            "pattern": {"type": "string", "description": "Text regex for text mode only"},
            "glob": {"type": "string", "description": "A relative file glob"},
        },
    },
}


def broad_roots():
    return {Path("/"), Path("/Users").resolve(), Path.home().resolve()}


def canonical_dir(path):
    directory = path.expanduser().resolve(strict=True)
    if not directory.is_dir():
        raise ValueError("Search roots must be directories.")
    # Case-insensitive macOS filesystems can spell the same root several ways.
    for root in broad_roots():
        if root.exists() and directory.samefile(root):
            return root
    return directory


def root_policy(repo, extra, broad):
    protected = broad_roots()
    roots = {canonical_dir(repo)}
    for name in extra:
        directory = canonical_dir(Path(name))
        if directory in protected:
            raise ValueError("broad root requires explicit --allow-broad-search")
        roots.add(directory)
    exceptions = {canonical_dir(Path(name)) for name in broad}
    if exceptions - protected:
        raise ValueError("use --search-root for a specific directory")
    if (roots & protected) - exceptions:
        raise ValueError("refusing a broad repository root")
    return sorted(roots | exceptions)


TRUNCATED = "\n[truncated, narrow search]"
PRIVATE_COMPONENTS = frozenset(
    {".git", ".qwen", ".codex", ".ssh", ".gnupg", ".aws", ".agents", ".config", ".local", ".netrc", ".npmrc"}
)
PRIVATE_EXCLUDES = (*sorted(PRIVATE_COMPONENTS), ".env*")


def private_component(part):
    """One case-insensitive private-name test shared by tracked, files and text."""
    part = part.lower()
    return part in PRIVATE_COMPONENTS or part.startswith(".env")


def protected_work(log):
    """Supervisor work directory implied by the event log layout, else None."""
    if log.parent.parent.name != "assignments":
        return None
    return log.parent.parent.parent


def subprocess_env(tool, repo):
    """Allowlisted environment; PATH excludes relative and repository-local entries."""
    env = validation.environment()
    local = Path(repo).resolve()
    entries = []
    for entry in env.get("PATH", "").split(os.pathsep):
        if not os.path.isabs(entry):
            continue  # A relative entry resolves against the search cwd inside the repository.
        resolved = Path(entry).resolve()
        if not checkout.touches_tree(entry, local):
            entries.append(str(resolved))
    path = os.pathsep.join(entries)
    found = shutil.which(tool, path=path)
    if not entries or not found:
        raise ValueError("search tool unavailable on trusted PATH")
    if checkout.touches_tree(found, local):
        raise ValueError("refusing a search tool that resolves inside the repository")
    env["PATH"] = path
    return env


def tracked_names(result):
    """Filter NUL-separated ls-files output; a truncated final name is never reported."""
    truncated = result.endswith(TRUNCATED)
    body = result[: -len(TRUNCATED)] if truncated else result
    if body == "No matches.":
        return result
    names = body.split("\0")
    if names and names[-1] == "":
        names.pop()  # git -z terminates every name, leaving one empty trailing segment.
    elif truncated and names:
        names.pop()  # The final name was cut mid-byte, so it cannot be reported whole.
    kept = [name for name in names if not any(private_component(part) for part in name.split("/"))]
    output = "\n".join(kept) or "No matches."
    return output + TRUNCATED if truncated else output


def execute(argv, cwd, repo):
    """Bound elapsed time and output independently of model and supervisor clocks."""
    deadline = time.monotonic() + TIMEOUT
    data = bytearray()
    # Keep the search in the supervisor's process group for STOP and interrupts.
    with (
        subprocess.Popen(  # noqa: S603 - reviewed argv, no shell
            argv,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=subprocess_env(argv[0], repo),
        ) as proc,
        selectors.DefaultSelector() as sel,
    ):
        try:
            if proc.stdout is None:
                raise ValueError("missing subprocess pipe")
            sel.register(proc.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not sel.select(remaining):
                    raise TimeoutError
                chunk = os.read(proc.stdout.fileno(), 8192)
                if not chunk:
                    break
                data.extend(chunk)
                if len(data) > OUTPUT_LIMIT:
                    return data[:OUTPUT_LIMIT].decode(errors="replace") + TRUNCATED
            try:
                code = proc.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                raise TimeoutError from None
            if code and not (argv[0] == "rg" and code == 1):
                raise ValueError(f"{argv[0]} exited {code}. Check directory, regex and permissions.")
            return data.decode(errors="replace") or "No matches."
        finally:
            if proc.poll() is None:
                proc.kill()


def command(repo, directory, mode, pattern, glob, shallow):
    if mode == "tracked":
        if glob or not directory.is_relative_to(repo):
            raise ValueError("tracked requires a repository directory without a glob. Use files.")
        rel = directory.relative_to(repo)
        if shallow:
            # A glob pathspec with a single star cannot cross a slash.
            prefix = "" if directory == repo else str(rel) + "/"
            if any(c in prefix for c in "*?[\\"):
                raise ValueError("Use files mode in this directory.")
            spec = ":(top,glob)" + prefix + "*"
        else:
            spec = ":(top,literal)" + str(rel) if directory != repo else "."
        return (
            ["git", "-c", "core.fsmonitor=false", "ls-files", "--cached", "--full-name", "-z", "--", spec],
            repo,
        )
    argv = ["rg", "--no-config", "--no-follow", "--no-ignore-global", "--no-ignore-parent"]
    if shallow:
        argv += ["--max-depth", "1"]
    if glob:
        if glob.startswith(("/", "!", "~")) or ".." in glob.split("/") or "\\" in glob:
            raise ValueError("Use a relative include glob without parent traversal.")
        argv += ["--glob", glob]
    for exclude in PRIVATE_EXCLUDES:
        argv += ["--iglob", "!**/" + exclude, "--iglob", "!**/" + exclude + "/**"]
    if mode == "files":
        argv += ["--files"]
    else:
        argv += ["--line-number", "--with-filename", "--max-columns", "500", "-e", pattern]
    return argv + ["--", "."], directory


def search(args, repo, roots, log):
    if not isinstance(args, dict) or args.keys() - TOOL["inputSchema"]["properties"].keys():
        raise ValueError("Unknown search argument.")
    if any(not isinstance(s, str) or len(s) > 4096 or "\0" in s for s in args.values()):
        raise ValueError("Invalid search argument.")
    mode = args.get("mode")
    pattern = args.get("pattern", "")
    if mode not in ("tracked", "files", "text") or (mode == "text") != bool(pattern):
        raise ValueError("Specify tracked, files or text. Only text requires a regex.")
    directory = (repo / Path(args.get("directory", ".")).expanduser()).resolve()
    if not any(directory.is_relative_to(r) for r in roots):
        raise edits.Refusal("permission", "Search denied. Use an authorized directory.")
    directory = canonical_dir(directory)
    if (
        (directory in broad_roots() and directory not in roots)
        or not any(directory.is_relative_to(r) for r in roots)
        or any(private_component(part) for part in directory.parts)
    ):
        raise edits.Refusal("permission", "Search denied. Use an authorized directory.")
    work = protected_work(log)
    if work is not None:
        work = work.resolve()
        # Supervisor work artifacts, including external portable storage, are never
        # searched or exposed by an ancestor grant. The repository itself is exempt
        # only when the work directory is the filtered .qwen/work location.
        if (checkout.touches_tree(directory, work) or checkout.touches_tree(work, directory)) and not (
            directory == repo and work == repo / ".qwen" / "work"
        ):
            raise edits.Refusal(
                "permission", "Search denied. The target would expose supervisor work artifacts."
            )
    if directory != repo / Path(args.get("directory", ".")).expanduser():
        raise edits.Refusal("permission", "Search denied. Use a canonical path without links or traversal.")
    if mode == "text":
        check_search_tree(directory)
    for attempt in (1, 2):
        argv, cwd = command(repo, directory, mode, pattern, args.get("glob", ""), attempt == 2)
        started = time.monotonic()
        try:
            result = execute(argv, cwd, repo)
        except TimeoutError:
            event = dict(
                event="search_timeout",
                timestamp=datetime.now(timezone.utc).isoformat(),
                tool=argv[0],
                mode=mode,
                directory=str(directory),
                attempt=attempt,
                timeout_s=TIMEOUT,
                elapsed_s=round(time.monotonic() - started, 3),
                action="retry_depth_1" if attempt == 1 else "return_error",
            )
            with log.open("a", encoding="utf-8") as out:
                print(json.dumps(event), file=out)
            continue
        if mode == "tracked":
            result = tracked_names(result)
        if attempt == 2:
            return (
                "Partial results after timeout. Direct children only. Narrow directory if needed.\n" + result
            )
        return result
    raise ValueError(
        "Search and depth-one retry timed out. Preserve edits. Use an exact file or smaller directory."
    )


QA_TOOL = {
    "name": "make_qa",
    "description": "Run the assigned formatting step and make qa. Fix diagnostics and rerun after edits.",
    "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}},
}


FAST_TOOL = dict(
    QA_TOOL,
    name="make_qa_fast",
    description="Optional read-only make qa-fast. Full make qa remains required.",
)


def makefile_id(repo):
    path = repo / "Makefile"
    for name in ("GNUmakefile", "makefile", "Makefile"):
        candidate = repo / name
        if candidate.is_symlink() or (candidate.exists() and not candidate.samefile(path)):
            raise ValueError("Unexpected makefile. Stop for review.")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def is_make_qa(argv):
    return len(argv) == 2 and Path(argv[0]).name == "make" and argv[1] == "qa"


def qa_plan(repo, checks, inspect_first, *, rules=None, bound=None, timeout=120, formatter=None, files=()):
    commands = [shlex.split(c) for c in checks]
    make = [c for c in commands if is_make_qa(c)]
    fast = validation.fast_enabled(commands)
    if bool(formatter) != bool(files) or (formatter and (inspect_first or not make)):
        raise ValueError("developer formatting requires an assigned formatter, files and full make qa")
    if formatter:
        validation.format_paths(repo, files)
    if inspect_first or not make:
        return None
    if len({c[0] for c in make}) > 1:
        raise ValueError("Use one executable per validation tool")
    if rules is None:
        rules = workspace.policy(workspace.snapshot(repo), [], [])
    return receipts.bind(
        {
            "makefile": makefile_id(repo),
            "formatter": formatter,
            "files": list(files),
            "make": make[0][0],
            "fast": fast,
            "commands": commands,
            "rules": rules,
            "checkout": bound,
            "timeout": timeout,
        },
        "initial",
    )


def checked_state(repo, plan):
    if plan["checkout"]:
        bound, revision = checkout.observe(repo)
        if bound != plan["checkout"]:
            raise ValueError("checkout changed during validation")
        if list(revision) != plan["git"]:
            raise ValueError("Git HEAD or branch changed during validation")
    state = workspace.snapshot(repo)
    workspace.verify(state, plan["rules"])
    if makefile_id(repo) != plan["makefile"]:
        raise ValueError("Makefile changed. Stop for review.")
    return state


def make_qa(args, repo, log, plan, *, fast=False):
    """No client-selected path, argument, environment or shell. Retain the worker process group."""
    if args != {} or not plan or (fast and not plan.get("fast")):
        raise ValueError("Assignment QA accepts no arguments and must be authorized.")
    receipt = log.with_suffix(".qa")
    pending = receipt.with_suffix(".pending")
    pending.touch(mode=0o600, exist_ok=False)
    count = len(receipts.read(receipt, plan))
    if fast and count >= receipts.MAX_EVENTS - 1:
        pending.unlink()
        raise ValueError("last request reserved for required full make qa")
    if count >= receipts.MAX_EVENTS:
        pending.unlink()
        raise ValueError("developer QA request limit reached")
    started = time.monotonic()
    tree = None
    try:
        files = [] if fast else plan["files"]
        before = checked_state(repo, plan)
        if files:
            journal = log.parent / "recovery"
            validation.format_paths(repo, files)
            inputs = edits.format_inputs(repo, journal, files, before)
            failure = None
            try:
                validation.developer_command(
                    [plan["formatter"], *files],
                    repo,
                    plan["timeout"] - (time.monotonic() - started),
                )
            except validation.CommandFailed as exc:
                failure = exc
            outputs = edits.format_outputs(repo, inputs)
            validation.format_paths(repo, files)
            state = checked_state(repo, plan)
            if set(workspace.changes(before, state)) - set(files):
                raise ValueError("formatter wrote outside assigned files")
            edits.formatted(repo, journal, inputs, outputs, state)
            if failure:
                raise failure
            before = state
        target = "qa-fast" if fast else "qa"
        try:
            warnings = validation.developer_command(
                [plan["make"], target],
                repo,
                plan["timeout"] - (time.monotonic() - started),
                report=log.with_suffix(f".developer-{count + 1}.log"),
            )
        finally:
            state = checked_state(repo, plan)
            if state != before:
                raise ValueError("validation changed the workspace, review before repeating QA")
        tree = workspace.digest(state)
        note = f" Elapsed {time.monotonic() - started:.2f}s."
        if warnings:
            note += f" {warnings} warning lines. Ask the supervisor to inspect private log {count + 1}."
        if fast:
            return "make qa-fast passed. Full make qa still required." + note
        return "make qa passed. Run again after any further edits." + note
    finally:
        receipts.append(
            receipt,
            plan,
            tree is not None,
            started,
            round(time.monotonic() - started, 3),
            tree,
            event=receipts.FAST if fast else receipts.EVENT,
        )
        pending.unlink()


READ_TOOL: dict = {
    "name": "read",
    "description": "Read an approved UTF-8 file. Optional 1-based start line and line count.",
    "annotations": {"readOnlyHint": True},
    "inputSchema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["path"],
        "properties": {
            "path": {"type": "string"},
            "start": {"type": "integer"},
            "count": {"type": "integer"},
        },
    },
}
WRITE_TOOL: dict = {
    "name": "write",
    "description": "Exact path. New files: create (default without old). Existing: edit replaces one unique nonempty old substring with text. Supply only changed bytes, e.g. old=Hello text=Welcome. Append only for additions, including to empty files. Never reconstruct a file. Only use replace with explicit supervisor permission. Preserve final newline state.",
    "inputSchema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["path", "text"],
        "properties": {
            **{k: {"type": "string"} for k in ("path", "text", "old")},
            "operation": {"type": "string", "enum": ["create", "edit", "append", "replace"]},
            "final_newline": {"type": "boolean"},
        },
    },
}


def exact_path(repo, name, *, create=False):
    """Check each actual directory entry, including case and Unicode spelling."""
    if (
        not isinstance(name, str)
        or not name
        or name.startswith("/")
        or "\\" in name
        or not name.isprintable()
        or any(p in ("", ".", "..", "__pycache__") or private_component(p) for p in name.split("/"))
    ):
        raise ValueError("Use a normalized, non-private checkout file")
    current = repo
    for part in name.split("/"):
        child = current / part
        if part not in os.listdir(current):
            if create and child == repo / name and not os.path.lexists(child):
                return child
            raise ValueError("Missing or aliased path. Request the exact file spelling")
        if child.is_symlink():
            raise ValueError("Refusing linked path")
        current = child
    info = current.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Expected a single-link regular file")
    return current


def file_tool(repo, policy, args, *, write=False):
    grant = "edits" if write else "reads"
    if not isinstance(args, dict) or args.get("path") not in policy[grant]:
        raise edits.Refusal(
            "permission", f"Access denied. Ask the supervisor for explicit {grant} for this file"
        )
    name = args["path"]
    if args.keys() - (WRITE_TOOL if write else READ_TOOL)["inputSchema"]["properties"].keys():
        raise ValueError("Unknown file argument")
    if write and workspace.protected({name: None}, policy["protect"]):
        raise edits.Refusal("permission", "Cannot edit validation inputs")
    path = exact_path(repo, name, create=write)
    if write:
        return edits.change(repo, policy, args)
    with (
        edits.pinned_parent(repo, name) as parent,
        os.fdopen(
            os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent), "rb"
        ) as stream,
    ):
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Unsafe read target")
        data = stream.read(edits.LIMIT + 1)
    if len(data) > edits.LIMIT or b"\0" in data:
        raise edits.Refusal("unsupported", "Expected UTF-8 up to 4 MiB")
    start, count = args.get("start", 1), args.get("count", 200)
    if type(start) is not int or start < 1 or type(count) is not int or not 1 <= count <= 500:
        raise ValueError("Use a positive start and 1-500 lines")
    lines = data.decode().splitlines(keepends=True)
    block = "".join(lines[start - 1 : start - 1 + count]).encode()
    more = len(block) > OUTPUT_LIMIT or start - 1 + count < len(lines)
    return block[:OUTPUT_LIMIT].decode(errors="replace") + (
        "\n[truncated, request a smaller range]" if more else ""
    )


def check_search_tree(directory):
    # rg does not follow symbolic links. Refuse hard-link aliases before content search.
    deadline = time.monotonic() + TIMEOUT
    for _, dirs, files, fd in os.fwalk(directory, onerror=workspace._walk_error):
        if time.monotonic() > deadline:
            raise ValueError("Search safety check timed out. Request a smaller directory")
        dirs[:] = [d for d in dirs if not private_component(d)]
        for name in files:
            info = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if stat.S_ISREG(info.st_mode) and info.st_nlink != 1:
                raise ValueError("Linked file in search tree. Request a smaller directory")


TOOL_LIMIT = 256 * 1024


def failure_category(exc, tool):
    if isinstance(exc, edits.Refusal):
        return exc.category
    if isinstance(exc, TimeoutError) or "timed out" in str(exc):
        return "timeout"
    if isinstance(exc, PermissionError):
        return "permission"
    if isinstance(exc, UnicodeError):
        return "unsupported"
    if isinstance(exc, FileExistsError):
        return "exists"
    if tool in ("make_qa", "make_qa_fast"):
        return "validation"
    if isinstance(exc, OSError):
        return "storage"
    return "arguments" if isinstance(exc, ValueError) else "internal"


def note(log, tool, args, access, category):
    """Only fixed enum names and a digest of a successful indexed range."""
    if tool not in ("search", "read", "write", "make_qa", "make_qa_fast"):
        tool = "unknown"
    span = ""
    if not category and tool == "read":
        span = edits.digest(
            json.dumps(
                [access["reads"].index(args["path"]), args.get("start", 1), args.get("count", 200)]
            ).encode()
        )
    if tool == "write" and isinstance(args, dict):
        op = args.get("operation", "edit" if "old" in args else "create")
        if op in ("create", "edit", "append", "replace"):
            tool = op
    with os.fdopen(
        os.open(log.with_suffix(".tools"), os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_APPEND, 0o600),
        "ab",
    ) as stream:
        if os.fstat(stream.fileno()).st_size < TOOL_LIMIT:
            stream.write(json.dumps([tool, category, span]).encode() + b"\n")


def tool_stats(log):
    path = log.with_suffix(".tools")
    if not path.exists():
        return {}
    calls: Counter = Counter()
    failures: Counter = Counter()
    ranges = set()
    clipped = path.stat().st_size >= TOOL_LIMIT
    with path.open("rb") as stream:
        for line in stream.read(TOOL_LIMIT + 256).splitlines():
            try:
                tool, category, span = json.loads(line)
                calls[tool] += 1
                if category:
                    failures[category] += 1
                if span:
                    ranges.add(span)
            except (ValueError, TypeError):
                clipped = True
    return dict(
        calls=dict(calls),
        failures=dict(failures),
        succeeded=sum(calls.values()) - sum(failures.values()),
        distinct_ranges=len(ranges),
        truncated=clipped,
    )


def respond(request, repo, roots, log, qa=None, access=None):
    method = request.get("method")
    if method == "initialize":
        return {
            "protocolVersion": request["params"]["protocolVersion"],
            "serverInfo": {"name": "scoped", "version": "1"},
            "capabilities": {"tools": {}},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        tools = [TOOL] if roots or access is None else []
        if access and access["reads"]:
            tools.append(READ_TOOL)
        if access and access["edits"]:
            tools.append(WRITE_TOOL)
        if qa:
            tools.append(QA_TOOL)
            if qa.get("fast"):
                tools.append(FAST_TOOL)
        return {"tools": tools}
    if method != "tools/call":
        raise ValueError("Unsupported method")
    params = request["params"]
    category = ""
    try:
        if params["name"] == "make_qa" and qa:
            content = make_qa(params.get("arguments", {}), repo, log, qa)
        elif params["name"] == "make_qa_fast" and qa and qa.get("fast"):
            content = make_qa(params.get("arguments", {}), repo, log, qa, fast=True)
        elif access and params["name"] in ("read", "write"):
            content = file_tool(repo, access, params.get("arguments"), write=params["name"] == "write")
        elif params["name"] == "search" and (roots or access is None):
            content = search(params.get("arguments"), repo, roots, log)
        else:
            raise edits.Refusal("permission", "Unknown tool")
        error = False
    except (ValueError, OSError, RuntimeError) as exc:
        category = failure_category(exc, params.get("name"))
        content, error = (
            (
                "File operation refused. Verify path and encoding."
                if isinstance(exc, (UnicodeError, OSError))
                else str(exc)
            ),
            True,
        )
    if error:
        content = "[" + category + "] " + validation.diagnostic(content)
    if access is not None:
        try:
            note(log, params.get("name"), params.get("arguments"), access, category)
        except OSError:
            pass  # Telemetry is not a validation receipt.
    return {"content": [{"type": "text", "text": content}], "isError": error}


def main():
    args = sys.argv[1:]
    qa = None
    access = None
    if args[0] == "--access":
        access = json.loads(args[1])
        args = args[2:]
    if args[0] == "--plan-file":
        data = Path(args[1]).read_bytes()
        if hashlib.sha256(data).hexdigest() != args[2]:
            sys.exit("validation plan changed")
        qa = json.loads(data)
        args = args[3:]
    repo, log, *roots = map(Path, args)
    for line in sys.stdin:
        reply: dict = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if "id" not in request:
                continue
            reply["id"] = request["id"]
            reply["result"] = respond(request, repo, roots, log, qa, access)
        except (KeyError, ValueError, TypeError):
            reply["error"] = {"code": -32601, "message": "Unsupported request"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()

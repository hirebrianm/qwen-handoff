"""Scoped search and optional fixed project validation for a single supervised Qwen pass."""

import hashlib
import json
import os
import selectors
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checkout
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
        "Results may be partial. Read exact files using read_file."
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
PRIVATE_COMPONENTS = frozenset({".git", ".qwen", ".codex", ".ssh", ".gnupg", ".aws"})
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
        raise ValueError("Search denied. Use an authorized directory.")
    directory = canonical_dir(directory)
    if (
        (directory in broad_roots() and directory not in roots)
        or not any(directory.is_relative_to(r) for r in roots)
        or any(private_component(part) for part in directory.parts)
    ):
        raise ValueError("Search denied. Use an authorized directory.")
    work = protected_work(log)
    if work is not None:
        work = work.resolve()
        # Supervisor work artifacts, including external portable storage, are never
        # searched or exposed by an ancestor grant. The repository itself is exempt
        # only when the work directory is the filtered .qwen/work location.
        if (checkout.touches_tree(directory, work) or checkout.touches_tree(work, directory)) and not (
            directory == repo and work == repo / ".qwen" / "work"
        ):
            raise ValueError("Search denied. The target would expose supervisor work artifacts.")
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
            validation.format_paths(repo, files)
            try:
                validation.developer_command(
                    [plan["formatter"], *files],
                    repo,
                    plan["timeout"] - (time.monotonic() - started),
                )
            finally:
                validation.format_paths(repo, files)
                state = checked_state(repo, plan)
                if set(workspace.changes(before, state)) - set(files):
                    raise ValueError("formatter wrote outside assigned files")
            before = state
        target = "qa-fast" if fast else "qa"
        try:
            validation.developer_command(
                [plan["make"], target], repo, plan["timeout"] - (time.monotonic() - started)
            )
        finally:
            state = checked_state(repo, plan)
            if state != before:
                raise ValueError("validation changed the workspace, review before repeating QA")
        tree = workspace.digest(state)
        if fast:
            return "make qa-fast passed. Full make qa still required."
        return "make qa passed. Run again after any further edits."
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


def respond(request, repo, roots, log, qa=None):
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
        return {"tools": [TOOL, QA_TOOL] + ([FAST_TOOL] if qa.get("fast") else []) if qa else [TOOL]}
    if method != "tools/call":
        raise ValueError("Unsupported method")
    params = request["params"]
    try:
        if params["name"] == "make_qa" and qa:
            content = make_qa(params.get("arguments", {}), repo, log, qa)
        elif params["name"] == "make_qa_fast" and qa and qa.get("fast"):
            content = make_qa(params.get("arguments", {}), repo, log, qa, fast=True)
        elif params["name"] == "search":
            content = search(params.get("arguments"), repo, roots, log)
        else:
            raise ValueError("Unknown tool")
        error = False
    except (ValueError, OSError, RuntimeError) as exc:
        content, error = str(exc), True
    return {"content": [{"type": "text", "text": content}], "isError": error}


def main():
    args = sys.argv[1:]
    qa = None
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
            reply["result"] = respond(request, repo, roots, log, qa)
        except (KeyError, ValueError, TypeError):
            reply["error"] = {"code": -32601, "message": "Unsupported request"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()

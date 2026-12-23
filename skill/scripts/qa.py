"""Authenticated, fixed Make validation tools for one worker attempt."""

import hashlib
import json
import shlex
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checkout
import receipts
import validation
import workspace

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
        inputs = workspace.make_inputs(repo)
        rules = workspace.policy(workspace.snapshot(repo, [*inputs, *files]), inputs, files)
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
    state = workspace.snapshot(repo, plan["rules"]["inputs"])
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
            failure = None
            try:
                validation.developer_command(
                    [plan["formatter"], *files],
                    repo,
                    plan["timeout"] - (time.monotonic() - started),
                )
            except validation.CommandFailed as exc:
                failure = exc
            validation.format_paths(repo, files)
            state = checked_state(repo, plan)
            if set(workspace.changes(before, state)) - set(files):
                raise ValueError("formatter wrote outside assigned files")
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


def respond(request, repo, log, qa):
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
        return {"tools": [QA_TOOL, FAST_TOOL] if qa.get("fast") else [QA_TOOL]}
    if method != "tools/call":
        raise ValueError("Unsupported method")
    params = request["params"]
    try:
        name = params["name"]
        if name not in ("make_qa", "make_qa_fast"):
            raise ValueError("Unknown validation tool")
        content = make_qa(params.get("arguments", {}), repo, log, qa, fast=name == "make_qa_fast")
        error = False
    except (ValueError, OSError, RuntimeError) as exc:
        message = (
            "Check validation inputs and private storage"
            if isinstance(exc, (UnicodeError, OSError))
            else str(exc)
        )
        content, error = validation.diagnostic(message), True
    return {"content": [{"type": "text", "text": content}], "isError": error}


def main():
    flag, path, expected, root, output = sys.argv[1:]
    data = Path(path).read_bytes()
    if flag != "--plan-file" or hashlib.sha256(data).hexdigest() != expected:
        sys.exit("validation plan changed")
    qa = json.loads(data)
    repo, log = Path(root), Path(output)
    for line in sys.stdin:
        reply: dict = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if "id" not in request:
                continue
            reply["id"] = request["id"]
            reply["result"] = respond(request, repo, log, qa)
        except (KeyError, ValueError, TypeError):
            reply["error"] = {"code": -32601, "message": "Unsupported request"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()

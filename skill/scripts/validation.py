"""Observe native Qwen QA and prepare independent project checks."""

import os
import re
import shlex
import shutil
import time
from pathlib import Path

OUTPUT_LIMIT = 1 << 20
WRITERS = ("edit", "write_file", "notebook_edit", "run_shell_command")
ENV_KEYS = ("HOME", "PATH", "LANG", "LC_ALL", "TMPDIR", "TMP", "TEMP")
GIT_ENV = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0"}


def environment(source=None):
    """Return an allowlisted COPY of the current environment plus pinned Git settings.

    Inherited MAKEFLAGS, PYTHONPATH, credentials and other ambient variables are
    never passed to a validation command. The caller's environment is not mutated.
    """
    source = os.environ if source is None else source
    env = {key: source[key] for key in ENV_KEYS if key in source}
    env.update(GIT_ENV)
    return env


def fast_enabled(commands):
    fast = [
        i for i, c in enumerate(commands) if Path(c[0]).name in ("make", "gmake") and c[1:] == ["qa-fast"]
    ]
    for i in fast:
        if [commands[i][0], "qa"] not in commands:
            raise ValueError("make qa-fast needs make qa with the same executable")
    return bool(fast)


def developer_plan(commands):
    """Check the implementation plan consistently in doctor and runner."""
    fast = fast_enabled(commands)
    full = [cmd for cmd in commands if is_make_qa(cmd)]
    if not full:
        return None, fast
    if any(cmd != full[0] for cmd in full):
        raise ValueError("choose one executable for full Make QA")
    check_make_flags()
    return full[0], fast


def diagnostic(text):
    """Best effort only. Checks must never emit secrets."""
    lines = []
    for line in text.splitlines(keepends=True):
        if re.search(
            r"(?i)authorization:|bearer\s|(?:token|password|secret|api[_-]?key)\s*[:=]|private key", line
        ):
            lines.append("[sensitive line withheld]\n")
        else:
            lines.append(re.sub(r"(?<!\w)/(?:Users|home|private|tmp|var)/\S+", "[private path]", line))
    return "".join(lines)


def is_make_qa(argv):
    return len(argv) == 2 and Path(argv[0]).name in ("make", "gmake") and argv[1] == "qa"


def permission_issue(block, requested=None):
    """Recognize native refusal messages only on failed tool results, never ordinary output."""
    if block.get("is_error") is not True:
        return None
    text = (result_text(block) or "").strip().removeprefix("[tool_call bridge refused] ").lstrip()
    prefix = f'Tool "{requested}" '
    if requested in ("list_directory", "todo_write") and text.startswith(prefix):
        detail = text.removeprefix(prefix)
        if detail.startswith(
            (
                "is a built-in tool that is disabled by default",
                "has been disabled for this workspace via the workspace tools toggle.",
            )
        ):
            return requested, "tool unavailable"
        if detail.startswith("is blocked by the permissions.deny or --exclude-tools rule "):
            return requested, "access denied"
    # A missing registry entry does not say why a tool is unavailable.
    # Match the failed request, never an arbitrary tool named in shell output.
    if requested in (
        "edit",
        "write_file",
        "notebook_edit",
        "read_file",
        "run_shell_command",
        "glob",
        "grep_search",
        "list_directory",
        "todo_write",
        "structured_output",
    ) and re.fullmatch(
        rf'Tool "{requested}" not found in registry\. Tools must use the exact names that are registered\.'
        r"(?: Did you mean one of: [^\n]+\?)?",
        text.rstrip(),
    ):
        return requested, "tool unavailable"
    for pattern, reason in (
        (r'Qwen Code could not ask the user to confirm "([^"]+)"', "needs confirmation"),
        (r'"([^"]+)" is not listed in the active core tools allowlist', "tool unavailable"),
        (r"""Tool "([^"]+)" is not allowed by this agent's execution allowlist""", "tool unavailable"),
        (r'Tool "([^"]+)" is denied by a Mod', "access denied"),
        (r"""Tool "([^"]+)" was not run: it needs the user's confirmation""", "needs confirmation"),
        (
            r'Qwen Code requires permission to use "?([^",]+)"?, but that permission was declined',
            "access declined",
        ),
        (r'This "([^"]+)" invocation was denied by permission rules', "access denied"),
        (r'Tool blocked by plan mode: "([^"]+)"', "blocked by client plan mode"),
    ):
        if match := re.match(pattern, text[:256]):
            return match[1], reason
    return None


def check_make_flags():
    """Reject known inherited GNU Make hazards. The client's effective environment is unknown."""
    modes = {
        "n": ("--dry-run", "--just-print", "--recon"),
        "i": ("--ignore-errors",),
        "t": ("--touch",),
        "q": ("--question",),
    }
    for key in ("MAKEFLAGS", "GNUMAKEFLAGS"):
        for index, word in enumerate(os.environ.get(key, "").split()):
            if word == "--":
                break
            if "=" in word:
                continue
            for flag, names in modes.items():
                if word in names or (
                    (index == 0 or word.startswith("-"))
                    and re.fullmatch(r"-?[bBdeikLnpqrRsStvw]+(?:j[0-9]*)?", word)
                    and flag in word
                ):
                    raise ValueError(f"{key} selects {names[0]}. Review the Make environment before QA")


def tool_name(block):
    name = block.get("name")
    if (
        not isinstance(name, str)
        or not name
        or name != name.strip()
        or not isinstance(block.get("input", {}), dict)
        or block.get("tool_use_id", block.get("id")) != block.get("id")
        or block.get("tool_name", name) != name
        or "is_error" in block
    ):
        raise ValueError("ambiguous tool request: malformed name or arguments")
    return name


def same_origin(record, session, parent):
    """An explicit copy cannot contradict the enclosing session or parent."""
    return record.get("session_id", session) == session and record.get("parent_tool_use_id", parent) == parent


def result_text(block):
    """Qwen can omit content entirely for an empty response. Null is not text."""
    content = block.get("content", "")
    if isinstance(content, str):
        return content
    if (
        isinstance(content, list)
        and content
        and all(
            isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)
            for b in content
        )
    ):
        return "\n".join(b["text"] for b in content)
    return None


def shell_success(block):
    """Recognize command evidence only. Even identical output can come from dry runs."""
    if block.get("is_error") is not False:
        return False
    text = (result_text(block) or "").strip()
    if not text:
        return False
    if text.startswith("Directory: ") and "\nOutput (stdout and stderr combined):" in text:
        # The client can append an artifact reminder after the status footer.
        return bool(
            re.fullmatch(
                r"Directory: [^\n]+\nOutput \(stdout and stderr combined\):.*"
                r"\nExecution Error: \(none\)\nExit Code: 0\nSignal: \(none\)"
                r"\nProcess Group PGID: (?:\(none\)|\d+)(?:\n\nIf this command [^\n]*)?",
                text,
                re.DOTALL,
            )
        )
    # The adapter can project either a native diagnostic or plain stdout.
    # Match complete terminal records, not words inside project summaries.
    exits = 0
    signal = False
    for index, raw in enumerate(text.splitlines()):
        line = raw.strip()
        if index == 0 and re.fullmatch(
            r"failed|failure|error|(?:tool |command )?(?:execution )?(?:was )?"
            r"(?:cancelled|canceled|interrupted|aborted|timed out)(?: by (?:the )?user)?[.!]?",
            line,
            re.IGNORECASE,
        ):
            return False
        if re.fullmatch(
            r"\[Operation Cancelled\] Reason: .*|Command exited with code: -?[1-9]\d*"
            r"|Command (?:(?:was )?cancelled by user|timed out after \d+(?:ms|s))"
            r"(?: before it could (?:start|complete)\..*|[.!]?)"
            r"|(?:Signal|Command terminated by signal):\s*(?:SIG[A-Z0-9]+|-?[1-9]\d*)",
            line,
            re.IGNORECASE,
        ):
            return False
        if line.startswith("Execution Error:") and not re.match(r"Execution Error:\s*\d", line):
            return False
        if line.startswith("Process Group PGID:") or line.lower() == "exit code:":
            return False
        exits += bool(re.fullmatch(r"Exit Code:\s*-?\d+", line))
        signal |= line == "Signal: (none)"
    # A single exit-code example is valid stdout. A partial footer is not.
    return exits == 0 or (exits == 1 and not signal)


class NativeQA:
    """Pair a foreground project QA call with its native client result for one attempt."""

    def __init__(self, command, state):
        self.command = shlex.join(command)
        name = Path(command[0]).name
        # Use the same spelling in the brief and when matching native evidence.
        found = shutil.which(name)
        matches = found and os.path.realpath(found) == os.path.realpath(command[0])
        self.display = name + " qa" if matches else self.command
        self.state = state
        self.pending = None
        self.success_id: str | None = None
        self.seen: dict[str, tuple[str | None, str | None, str]] = {}
        self.results: set[str] = set()
        self.writers: set[str] = set()
        self.starts: dict[str, tuple[str | None, str | None, str]] = {}
        self.eligible: str | None = None
        self.last_qa_id: str | None = None
        state.update(developer_qa_runs=0, developer_qa_failures=0, developer_qa_s=0.0)

    @property
    def succeeded(self):
        return self.success_id is not None

    def request(self, block, *, session=None, parent=None, partial=False):
        name = tool_name(block)
        tool_id = block.get("id")
        if (
            not isinstance(tool_id, str)
            or not tool_id.strip()
            or tool_id in self.seen
            or tool_id in self.results
        ):
            raise ValueError("ambiguous developer QA: missing or reused tool ID")
        # A streamed start and its complete assistant block are one call.
        # Reserve the write immediately. Only the complete call can start QA.
        start = self.starts.get(tool_id)
        identity = (session, parent, name)
        if not same_origin(block, session, parent) or (start and (partial or start != identity)):
            raise ValueError("ambiguous developer QA: conflicting tool start")
        if partial:
            self.starts[tool_id] = identity
        else:
            self.starts.pop(tool_id, None)
            self.seen[tool_id] = identity
        if name not in WRITERS:
            return False
        if not start:
            self.success_id = self.pending = None
            self.eligible = None if self.writers else tool_id
            self.writers.add(tool_id)
        if partial:
            return False
        args = block.get("input")
        if (
            tool_id != self.eligible
            or parent is not None
            or name != "run_shell_command"
            or not isinstance(args, dict)
        ):
            return False
        command = args.get("command")
        if not isinstance(command, str) or args.get("is_background", False) is not False:
            return False
        if any(args.get(key) not in (None, ".", str(Path.cwd())) for key in ("directory", "cwd")):
            return False
        if command.strip() not in (self.command, self.display):
            return False
        self.last_qa_id = tool_id
        self.pending = (tool_id, time.monotonic())
        self.state["developer_qa_runs"] += 1
        return True

    def result(self, block, *, session=None, parent=None):
        tool_id = block.get("tool_use_id")
        if not isinstance(tool_id, str) or not tool_id.strip() or tool_id in self.results:
            raise ValueError("ambiguous developer QA: missing or duplicate tool result")
        # A foreign result must never release an outstanding edit, even
        # when no QA command is pending yet.
        call = self.seen.get(tool_id)
        if not same_origin(block, session, parent) or (call and call[:2] != (session, parent)):
            raise ValueError("ambiguous developer QA: conflicting tool result origin")
        if tool_id in self.starts:
            raise ValueError("ambiguous developer QA: result before complete request")
        if block.get("id", tool_id) != tool_id or (
            call and (block.get("name", call[2]) != call[2] or block.get("tool_name", call[2]) != call[2])
        ):
            raise ValueError("ambiguous developer QA: conflicting call or writer result identity")
        if tool_id in self.writers and (
            not isinstance(block.get("is_error"), bool) or result_text(block) is None or "input" in block
        ):
            raise ValueError("ambiguous developer QA: invalid writer result")
        self.results.add(tool_id)
        self.writers.discard(tool_id)
        if not self.pending or tool_id != self.pending[0]:
            return False
        self.state["developer_qa_s"] = round(
            self.state["developer_qa_s"] + time.monotonic() - self.pending[1], 3
        )
        self.pending = None
        if shell_success(block):
            self.success_id = tool_id
            self.state.pop("developer_qa_issue", None)
        else:
            self.state["developer_qa_issue"] = (
                "client reported command failure"
                if block.get("is_error") is True
                else "interrupted, contradictory or incomplete shell result"
            )
            self.state["developer_qa_failures"] += 1
        return True

"""Observe native Qwen QA and prepare independent project checks."""

import os
import re
import shlex
import shutil
import time
from pathlib import Path

OUTPUT_LIMIT = 1 << 20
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


def permission_issue(block):
    """Recognize native refusal messages only on failed tool results, never ordinary output."""
    if block.get("is_error") is not True:
        return None
    text = block.get("content")
    if isinstance(text, list):
        text = next((b.get("text") for b in text if isinstance(b, dict) and b.get("type") == "text"), "")
    if not isinstance(text, str):
        return None
    text = text.lstrip().removeprefix("[tool_call bridge refused] ")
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


def shell_success(block):
    """Recognize command evidence only. Even identical output can come from dry runs."""
    if block.get("is_error") is not False:
        return False
    content = block.get("content")
    if isinstance(content, list):
        if not all(
            isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)
            for b in content
        ):
            return False
        content = "\n".join(b["text"] for b in content)
    text = content.strip() if isinstance(content, str) else ""
    if not text or re.fullmatch(
        r"(?i)(?:failed|failure|error|exit code:|(?:tool |command )?(?:execution )?(?:was )?"
        r"(?:cancelled|canceled|interrupted|aborted|timed out)\b.*)",
        text,
        re.DOTALL,
    ):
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
    # A single status-like line is also ordinary successful project stdout.
    return not re.search(r"(?m)^(?:Signal|Execution Error):|^Exit Code:.*\nExit Code:", text)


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
        self.seen: set[str] = set()
        self.results: set[str] = set()
        self.writers: set[str] = set()
        self.last_qa_id: str | None = None
        state.update(developer_qa_runs=0, developer_qa_failures=0, developer_qa_s=0.0)

    @property
    def succeeded(self):
        return self.success_id is not None

    def request(self, block, *, child=False):
        name = block.get("name")
        tool_id = block.get("id")
        if (
            not isinstance(tool_id, str)
            or not tool_id.strip()
            or tool_id in self.seen
            or tool_id in self.results
        ):
            raise ValueError("ambiguous developer QA: missing or reused tool ID")
        self.seen.add(tool_id)
        if name not in ("edit", "write_file", "notebook_edit", "run_shell_command"):
            return False
        self.success_id = self.pending = None
        overlapping = bool(self.writers)
        self.writers.add(tool_id)
        args = block.get("input")
        if overlapping or child or name != "run_shell_command" or not isinstance(args, dict):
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

    def result(self, block, *, child=False):
        tool_id = block.get("tool_use_id")
        if not isinstance(tool_id, str) or not tool_id.strip() or tool_id in self.results:
            raise ValueError("ambiguous developer QA: missing or duplicate tool result")
        self.results.add(tool_id)
        self.writers.discard(tool_id)
        if not self.pending or tool_id != self.pending[0]:
            return False
        if child:
            raise ValueError("ambiguous developer QA: child result for main call")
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

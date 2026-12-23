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
        if [commands[i][0], "qa"] not in commands[i + 1 :]:
            raise ValueError("make qa-fast needs a later make qa with the same executable")
    return bool(fast)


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
        self.last_qa_id: str | None = None
        state.update(developer_qa_runs=0, developer_qa_failures=0, developer_qa_s=0.0)

    @property
    def passed(self):
        return self.success_id is not None

    def request(self, block):
        name = block.get("name")
        # Edits and shell commands require a new pass, even if bytes are restored.
        # Other tools can vary by client. Compare the workspace again at handoff.
        if name not in ("edit", "write_file", "run_shell_command"):
            return False
        self.success_id = None
        self.pending = None
        args = block.get("input")
        if name != "run_shell_command" or not isinstance(args, dict):
            return False
        tool_id = block.get("id")
        command = args.get("command")
        if not isinstance(tool_id, str) or not tool_id or tool_id in self.seen:
            return False
        self.seen.add(tool_id)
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

    def result(self, block):
        tool_id = block.get("tool_use_id")
        if self.passed and tool_id == self.success_id:
            raise ValueError("ambiguous developer QA: duplicate tool result")
        if not self.pending or tool_id != self.pending[0]:
            return False
        self.state["developer_qa_s"] = round(
            self.state["developer_qa_s"] + time.monotonic() - self.pending[1], 3
        )
        self.pending = None
        content = block.get("content")
        if isinstance(content, list):
            content = "\n".join(
                b["text"] for b in content if isinstance(b, dict) and isinstance(b.get("text"), str)
            )
        # Qwen Code 0.30.6 projects successful nonempty shell output as plain
        # text. The native error flag is authoritative. Reject contradictory
        # status, blank results and incomplete verbose shell reports.
        text = content.strip() if isinstance(content, str) else ""
        codes = re.findall(r"(?m)^Exit Code:([^\r\n]*)", text)
        valid = text.casefold() not in {"", "failed", "failure", "error"}
        if codes:
            valid = codes[-1].strip() == "0"
        elif text.startswith("Directory: ") and "\nOutput (stdout and stderr combined):" in text:
            valid = False
        if block.get("is_error") is False and valid:
            self.success_id = tool_id
        else:
            self.state["developer_qa_failures"] += 1
        return True

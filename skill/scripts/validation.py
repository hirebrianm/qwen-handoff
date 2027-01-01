"""Select developer instructions, recognize refusals and prepare supervisor checks."""

import os
import re
import shlex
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


def developer_plan(commands, profile):
    """Return the legacy entry to remove and the sole developer instruction, if configured."""
    full = [cmd for cmd in commands if is_make_qa(cmd)]
    if full:
        if any(cmd != full[0] for cmd in full):
            raise ValueError("choose one executable for full Make QA")
        return full[0], f"Use run_shell_command for full QA\n{shlex.join(full[0])}"
    # Existing supervisor plans must not inherit additional worker commands.
    if commands and profile.get("verification_source") != "project":
        return None, None
    return None, profile.get("verification")


def diagnostic(text, *, investigation=False):
    """Best effort only. Checks and worker reports must never include secrets."""
    sensitive = r"authorization:|bearer\s|(?:token|password|secret|api[_-]?key)\s*[:=]|private key"
    private = r"(?<!\w)/(?:Users|home|private|tmp|var)/\S+"
    if investigation:
        # Keep line breaks and indentation, never terminal controls, bidi overrides or lone surrogates.
        text = re.sub(
            r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ud800-\udfff]", "", text
        )
        sensitive = (
            r"""bearer\s|private key|(?:authorization|token|password|secret|api[_-]?key|cookie)["']?\s*[:=]"""
        )
        private += r"|(?:~|\$HOME)/\S+"
    lines = []
    in_key = False
    for line in text.splitlines(keepends=True):
        if in_key:
            in_key = not re.search(r"-----END [\w -]{0,64}PRIVATE KEY-----", line, re.I)
            continue
        if investigation and re.search(r"-----BEGIN [\w -]{0,64}PRIVATE KEY-----", line, re.I):
            in_key = True
        if re.search(sensitive, line, re.I):
            lines.append("[sensitive line withheld]\n")
        else:
            lines.append(re.sub(private, "[private path]", line))
    return "".join(lines)


def is_make_qa(argv):
    return len(argv) == 2 and Path(argv[0]).name in ("make", "gmake") and argv[1] == "qa"


def permission_issue(block, requested=None):
    """Recognize native refusal messages only on failed tool results, never ordinary output."""
    if block.get("is_error") is not True:
        return None
    text = (result_text(block) or "").strip().removeprefix("[tool_call bridge refused] ").lstrip()
    # A missing or ambiguous identity can still carry a native diagnostic.
    # An explicit, unrelated ID is insufficient for a registry match.
    if requested == "" or (requested is None and not block.get("tool_use_id")):
        if named := re.match(r'Tool "([a-z_]+)" ', text):
            requested = named[1]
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
        r'(?: Did you mean (?:one of: [^\n]+|"[^"\n]+")\?)?',
        text.rstrip(),
    ):
        return requested, "tool unavailable"
    # These native errors omit the tool name. Bind them to the failed shell
    # request before reporting them, without guessing from the client mode.
    if requested == "run_shell_command":
        if text.startswith(
            "Plan mode blocked this shell command because it was classified as state-modifying."
        ):
            return requested, "blocked by client plan mode"
        if text.startswith(
            (
                "Plan mode could not determine whether this shell command is read-only, "
                "and no approval surface is available.",
                "Plan-mode shell approval is no longer valid because the mode, permission policy, "
                "or exact invocation changed.",
            )
        ):
            return requested, "needs confirmation"
    for pattern, reason in (
        (r'Qwen Code could not ask the user to confirm "([^"]+)"', "needs confirmation"),
        (r'"([^"]+)" is not listed in the active core tools allowlist', "tool unavailable"),
        (r"""Tool "([^"]+)" is not allowed by this agent's execution allowlist""", "tool unavailable"),
        (
            r"""Tool "([^"]+)" is not permitted by this agent's tool policy \(execution allowlist or disallowedTools blocklist\)\.""",
            "access denied",
        ),
        (r'Tool "([^"]+)" is unavailable on this CodeModeOnly call surface\.', "tool unavailable"),
        (r'Tool "([^"]+)" is denied by a Mod', "access denied"),
        (r"""Tool "([^"]+)" was not run: it needs the user's confirmation""", "needs confirmation"),
        (
            r'Qwen Code requires permission to use "?([^",]+)"?, but that permission was declined',
            "access declined",
        ),
        (r'This "([^"]+)" invocation was denied by permission rules', "access denied"),
        (r'Permission denied by hook for "([^"]+)"', "access denied"),
        (
            r'A PreToolUse hook was registered after "([^"]+)" was checked, so the call was not run\.',
            "access denied",
        ),
        (r'Tool blocked by plan mode: "([^"]+)"', "blocked by client plan mode"),
    ):
        if match := re.match(pattern, text[:256]):
            return match[1], reason
    return None


def tool_key(session, parent, tid):
    if (
        isinstance(session, str)
        and session.strip()
        and (parent is None or (isinstance(parent, str) and parent.strip()))
        and isinstance(tid, str)
        and tid.strip()
    ):
        return session, parent, tid
    return None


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
        return None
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

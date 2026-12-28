"""Optional Qwen Code 0.32 telemetry adapter. No discovery, transcript or provider access."""

import math
import os
import re
import stat
import time
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

import accounting
import config
import runtime

UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
VERSION = "0.32.0"
MAX_BYTES = 8 << 20
MAX_EVENTS = 16384
EDIT = ("edit", "write_file")
SHELL = "run_shell_command"


def for_worker(init: dict, root: Path, model: str) -> "Evidence | None":
    if (
        init.get("qwen_code_version") == VERSION
        and init.get("cwd") == str(root)
        and init.get("uuid") == init.get("session_id")
        and init.get("model") == model
    ):
        return Evidence(root)
    return None


def _events(root: Path, session: str, start: float, end: float, deadline: float):
    base = Path(os.environ.get("QWEN_RUNTIME_DIR") or os.environ.get("QWEN_HOME") or Path.home() / ".qwen")
    if (
        not base.is_absolute()
        or ".." in base.parts
        or base.is_relative_to(root)
        or time.monotonic() >= deadline
    ):
        raise ValueError
    folder = base / "projects" / re.sub("[^a-zA-Z0-9]", "-", str(root)) / "chats"
    path = folder / (session + ".telemetry.json")
    runtime._safe_components(path)
    for directory in (base, folder.parent.parent, folder.parent, folder):
        config._check_dir(directory, "native", False)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_BYTES:
        raise ValueError
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as stream:
        opened = os.fstat(stream.fileno())
        if (
            not os.path.samestat(info, opened)
            or opened.st_uid != os.getuid()
            or opened.st_nlink != 1
            or opened.st_mode & 0o077
        ):
            raise ValueError
        identities: dict = {}
        left = info.st_size
        for _ in range(MAX_EVENTS):
            if not left:
                break
            if time.monotonic() >= deadline:
                raise ValueError
            line = stream.readline(min(left, 1 << 20))
            if not line.endswith(b"\n"):
                raise ValueError
            left -= len(line)
            row = config._parse(line, "telemetry")
            if (
                row.get("type") != "system"
                or row.get("subtype") != "ui_telemetry"
                or row.get("sessionId") != session
                or row.get("cwd") != str(root)
                or row.get("version") != VERSION
            ):
                raise ValueError
            stamp = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
            if stamp.tzinfo is None or not start <= round(stamp.timestamp() * 1000) <= end:
                raise ValueError
            payload = row["systemPayload"]
            event = payload["uiEvent"]
            if (
                "backgroundTurn" in row
                or any(k.startswith("rootAgent") for k in payload)
                or any(
                    k in event
                    for k in (
                        "subagentId",
                        "subagent_id",
                        "subagent_name",
                        "permission_classifier",
                        "parent_call_id",
                    )
                )
            ):
                continue
            if not UUID.fullmatch(row["uuid"]):
                raise ValueError
            _put(
                identities,
                row["uuid"],
                (
                    event["event.name"],
                    event.get("phase"),
                    event.get("executionId"),
                    event.get("execution_id"),
                    event.get("call_id"),
                ),
            )
            # Drop bodies before correlation. Never inspect persisted arguments.
            for field in ("function_args", "response_text", "error", "error_message"):
                event.pop(field, None)
            yield event
        final = os.fstat(stream.fileno())
        if left or final.st_size != info.st_size or final.st_ctime_ns != info.st_ctime_ns:
            raise ValueError


def _put(index: dict, key, value) -> None:
    if index.setdefault(key, value) != value:
        raise ValueError


def _response(event: dict) -> dict:
    raw = dict(
        input_tokens=event.get("input_token_count"),
        output_tokens=event.get("output_token_count"),
        total_tokens=event.get("total_token_count"),
    )
    for key in ("thoughts_token_count", "thoughtsTokenCount", "reasoning_tokens", "output_tokens_details"):
        if key in event:
            raw[key] = event[key]
    counts = accounting._counts(raw)
    if "output" not in counts and counts.get("reasoning") == 0:
        return {}
    return counts


def _qa_kind(args: dict, root: Path) -> str:
    # Only project QA already distinguished by the runner. Do not interpret shell programs.
    cmd = args.get("command")
    if not isinstance(cmd, str) or not re.search(r"\bg?make[ \t]+qa\b", cmd):
        return "other"
    if args.get("is_background", False) is not False or args.get("directory", ".") not in (".", str(root)):
        return "ambiguous"
    if re.fullmatch(r"[ \t]*(?:/[\w./+-]+/)?g?make[ \t]+qa[ \t]*", cmd):
        return "direct"
    return "ambiguous"


class Evidence:
    """Keep only call identities, candidate edit targets and coarse command classes in memory."""

    def __init__(self, root: Path):
        self.root = root
        self.calls: dict[str, tuple] = {}
        self.results: dict[str, bool | None] = {}
        self.changed: set[str] | None = None
        self.uncertain = False
        self.opaque = False

    def retained(self, before: dict, after: dict) -> None:
        """Use only the existing per-attempt audit. No new reads or guessed mtimes."""
        self.changed = {
            target
            for name, target in self.calls.values()
            if name in EDIT and target in after and before.get(target) != after[target]
        }
        if not self.changed and before != after:
            self.changed = None

    def observe(self, block: dict, name: str | None) -> None:
        if name is None:
            key = block.get("tool_use_id")
            if key in self.calls:
                error = block.get("is_error")
                self.results[key] = error if key not in self.results and type(error) is bool else None
            return
        if name not in (*EDIT, SHELL, "notebook_edit"):
            if name not in (
                "read_file",
                "glob",
                "grep_search",
                "list_directory",
                "todo_write",
                "structured_output",
            ):
                self.opaque = True
            return
        key = block.get("id")
        if not key or key in self.calls:
            self.uncertain = True
            if key:
                self.calls.pop(key, None)
            return
        args = block.get("input", {})
        target = args.get("file_path")
        detail: str | None
        if name == SHELL:
            detail = _qa_kind(args, self.root)
        elif isinstance(target, str) and target and ".." not in Path(target).parts:
            path = self.root / target
            detail = str(path.relative_to(self.root)) if path.is_relative_to(self.root) else ""
        else:
            detail = None
        self.calls[key] = name, detail

    def measure(self, state: dict, deadline: float, finished: bool) -> dict:
        """Best effort only, after process cleanup. Never affect the worker disposition."""
        try:
            session, model = state["session"], state["model"]
            if not UUID.fullmatch(session) or not isinstance(model, str) or not model.strip():
                raise ValueError
            start = math.floor(state["qwen_started"] * 1000)
            end = math.ceil((state["qwen_started"] + state["qwen_s"]) * 1000)
            now = time.monotonic()
            budget = min(0.5, (deadline - now) / 10)
            events = _events(self.root, session, start, end, now + budget)
            result = self._measure(events, session, model, start, end, state["usage"], finished)
            if state.get("investigate"):
                result.pop("qa", None)
                result.pop("edit", None)
            return result
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
            return {"unavailable": True}

    def _measure(self, events, session, model, start, end, usage, finished):
        starts: dict = {}
        ends: dict = {}
        responses: dict = {}
        tools: dict = {}
        prompt = session + "########0"
        request_gap = False
        for event in events:
            kind = event["event.name"]
            if kind == "request_lifecycle":
                key = event["executionId"]
                if (
                    event["v"] != 1
                    or event["sessionId"] != session
                    or not UUID.fullmatch(key)
                    or event["kind"] != "request"
                ):
                    raise ValueError
                if event["model"] != model or event["promptId"] != prompt:
                    request_gap = True
                    continue
                when = event["startedAt"]
                if not accounting.count(when) or not start <= when <= end:
                    raise ValueError
                if event["phase"] == "started":
                    _put(starts, key, when)
                elif event["phase"] == "ended":
                    done = event["endedAt"]
                    if not accounting.count(done) or not when <= done <= end:
                        raise ValueError
                    _put(ends, key, (when, done, event["outcome"]))
                else:
                    raise ValueError
            elif kind == "qwen-code.api_response":
                key = event["execution_id"]
                if (
                    event.get("prompt_id") != prompt
                    or event.get("model") != model
                    or event.get("status_code") != 200
                    or event.get("timing_excluded")
                ):
                    request_gap = True
                    continue
                if not UUID.fullmatch(key):
                    raise ValueError
                _put(
                    responses,
                    key,
                    (_response(event), event.get("generation_ms"), event.get("output_token_count")),
                )
            elif kind == "qwen-code.tool_call" and event.get("prompt_id") == prompt:
                call = event.get("call_id")
                if call in self.calls:
                    _put(tools, call, _tool(event, start, end))
                elif event.get("function_name") in (*EDIT, SHELL, "notebook_edit"):
                    self.uncertain = True

        if not starts:
            result: dict = {"unavailable": True}
            self._tools(result, tools, start, False)
            result.pop("edit", None)
            return result
        if any(starts.get(k) != v[0] for k, v in ends.items()):
            raise ValueError
        request_gap |= bool(responses.keys() - starts.keys())
        rows = []
        matched = []
        candidates = 0
        for key, when in starts.items():
            if key not in ends or ends[key][2] != "success" or key not in responses:
                continue
            counts, duration, output = responses[key]
            rows.append(counts)
            if accounting.count(output) and output < 2**53:
                candidates += output
            if "output" in counts and accounting.count(duration) and 0 < duration <= ends[key][1] - when:
                matched.append((counts["output"], duration))
        partial = request_gap or not finished or len(rows) != len(starts)
        if "output" in usage and "output" not in usage["partial"] and candidates != usage["output"]:
            partial = request_gap = True
            if candidates > usage["output"]:
                rows, matched = [], []
        result = dict(
            candidate_tokens=candidates,
            inference_requests=len(starts),
            responses=len(rows),
            partial=partial,
            inference_partial=not finished or request_gap,
            usage=accounting.combine_usage(rows),
        )
        if matched:
            result.update(
                generation_tokens=sum(m[0] for m in matched),
                generation_ms=math.fsum(m[1] for m in matched),
                generation_responses=len(matched),
                generation_partial=len(matched) != len(starts),
            )
        self._tools(result, tools, min(starts.values()), finished)
        if request_gap:
            result.pop("edit", None)
        return result

    def _tools(self, result, tools, first, finished):
        edits = []
        unknown = self.uncertain or self.changed is None
        qa = dict(executed=0, passed=0, failed=0, interrupted=0, ambiguous=0)
        for key, (name, detail) in self.calls.items():
            tool = tools.get(key)
            if tool and (tool.name != name or tool.done < first):
                tool = None
            if name == SHELL:
                self.opaque = True
                if detail == "other":
                    continue
                if detail != "direct" or not tool:
                    qa["ambiguous"] += 1
                    continue
                status = tool.status
                if status == "cancelled":
                    qa["interrupted"] += 1
                elif self.results.get(key) is (status == "error"):
                    qa["passed" if status == "success" else "failed"] += 1
                else:
                    qa["ambiguous"] += 1
                qa["executed"] += 1
            elif not tool or name not in EDIT:
                unknown = True
            elif tool.status == "success":
                if tool.changed is None or self.results.get(key) is not False or detail is None:
                    unknown = True
                elif tool.changed and self.changed and detail in self.changed:
                    edits.append((tool.done, detail))
        if any(qa.values()):
            result["qa"] = dict(qa, partial=bool(qa["ambiguous"] or not finished or self.uncertain))
        if not unknown and edits:
            done, target = min(edits)
            result["edit"] = dict(candidate_s=(done - first) / 1000, target=target)
        elif not unknown and finished and not self.opaque and not self.changed:
            result["edit"] = "none"


class Tool(NamedTuple):
    name: str
    done: int
    status: str
    changed: bool | None


def _tool(event: dict, start: int, end: int) -> Tool | None:
    """Headless scheduler timestamps each completion before logging the whole tool batch."""
    when, duration = event.get("started_at_ms"), event.get("duration_ms")
    status = event.get("execution_status")
    if (
        event.get("tool_type") != "native"
        or status not in ("success", "error", "cancelled")
        or status != event.get("status")
        or event.get("success") is not (status == "success")
        or not accounting.count(when)
        or not accounting.count(duration)
        or not start <= when <= when + duration <= end
    ):
        return None
    meta = event.get("metadata") or {}
    diff = [meta.get("model_" + action + "_chars") for action in ("added", "removed")]
    changed = any(diff) if all(map(accounting.count, diff)) else None
    return Tool(event["function_name"], when + duration, status, changed)

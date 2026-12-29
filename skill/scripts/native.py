"""Qwen Code 0.32 worker telemetry. No discovery, transcript or provider access."""

import math
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

import accounting
import checkout
import config
import runtime
import validation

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
        and isinstance(init.get("uuid"), str)
        and UUID.fullmatch(init["uuid"])
        and init.get("uuid") == init.get("session_id")
        and init.get("model") == model
    ):
        return Evidence(root)
    return None


def _events(root: Path, session: str, start: float, end: float, deadline: float):
    base = Path(os.environ.get("QWEN_RUNTIME_DIR") or os.environ.get("QWEN_HOME") or Path.home() / ".qwen")
    if not base.is_absolute() or ".." in base.parts or time.monotonic() >= deadline:
        raise ValueError
    folder = base / "projects" / re.sub("[^a-zA-Z0-9]", "-", str(root)) / "chats"
    path = folder / (session + ".telemetry.json")
    runtime._safe_components(folder)
    if checkout.touches_tree(folder, root):
        raise ValueError
    for directory in (base, folder.parent.parent, folder.parent, folder):
        config._check_dir(directory, "native", False)
    with config._open_private(path, "telemetry") as (stream, info):
        if stream is None or not 0 < info.st_size <= MAX_BYTES:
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
            keys = ("phase", "executionId", "execution_id", "call_id")
            _put(identities, row["uuid"], (event["event.name"], *(event.get(k) for k in keys)))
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


def _context(prompt, output, total) -> int | None:
    """One response, including cached input. Never a cumulative session result."""
    if (
        all(accounting.count(n) and n < 2**53 for n in (prompt, output, total))
        and prompt
        and total == prompt + output
    ):
        return total
    return None


def _response(responses: dict, key: str, event: dict) -> None:
    output = event.get("output_token_count")
    prompt, total = event.get("input_token_count"), event.get("total_token_count")
    counts = accounting.token_counts(event, output, prompt, total)
    if "output" not in counts and counts.get("reasoning") == 0:
        counts = {}
    core = counts, event.get("generation_ms"), output, event.get("timing_excluded", False)
    peak = _context(prompt, counts.get("output"), total)
    wait = event.get("ttft_ms")
    if not accounting.count(wait):
        wait = None
    # Conflicting optional measurements cannot invalidate unrelated usage.
    if key in responses:
        previous, old_peak, old_wait = responses[key]
        if previous != core:
            raise ValueError
        if old_peak != peak:
            peak = None
        if old_wait != wait:
            wait = None
    responses[key] = core, peak, wait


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
    """Correlate identifiers and numeric evidence without retaining message or tool bodies."""

    def __init__(self, root: Path):
        self.root = root
        self.calls: dict[str, tuple] = {}
        self.results: dict[str, bool | None] = {}
        self.changed: set[str] | None = None
        self.uncertain = False
        self.opaque = False
        self.notices: dict[str, tuple | None] = {}
        self.notice_gap = False
        self.message_totals: dict[str, int | None] = {}

    def observe_main(self, msg: dict, model: str) -> None:
        """Only initialized main-session messages before the result. No watchdog changes."""
        if msg.get("type") == "assistant":
            message = msg.get("message")
            key = msg.get("uuid")
            if (
                isinstance(message, dict)
                and isinstance(key, str)
                and UUID.fullmatch(key)
                and message.get("id") == key
                and len(self.message_totals) < MAX_EVENTS
                and validation.same_origin(message, msg["session_id"], None)
                and message.get("model") == model
                and isinstance(usage := message.get("usage"), dict)
            ):
                peak = _context(
                    usage.get("input_tokens"), usage.get("output_tokens"), usage.get("total_tokens")
                )
                if self.message_totals.setdefault(key, peak) != peak:
                    self.message_totals[key] = None
            return
        kind = msg.get("subtype")
        if msg.get("type") == "system" and kind == "model_fallback":
            # Headless assistant records can retain the configured main model label.
            self.notice_gap = True
        if msg.get("type") != "system" or kind not in ("retry", "chat_compressed"):
            return
        key, data = msg.get("uuid"), msg.get("data")
        if (
            not isinstance(key, str)
            or not UUID.fullmatch(key)
            or not isinstance(data, dict)
            or not validation.same_origin(data, msg["session_id"], None)
            or len(self.notices) >= MAX_EVENTS
        ):
            self.notice_gap = True
            return
        value: tuple
        if kind == "retry" and data.get("reason") in ("retry", "model_fallback"):
            value = (data["reason"],)
        elif kind == "chat_compressed" and data.get("triggerReason") in (
            "repetitive_tool_calls",
            "stalled_tool_calls",
        ):
            before, after = data.get("originalTokenCount"), data.get("newTokenCount")
            # The native post-count is a local estimate, even on a confirmed recovery.
            pair = (
                (before, after)
                if all(accounting.count(n) and 0 < n < 2**53 for n in (before, after))
                else None
            )
            value = (data["triggerReason"], pair)
        else:
            self.notice_gap = True
            return
        if self.notices.setdefault(key, value) != value:
            self.notices[key] = None
            self.notice_gap = True

    def stream_metrics(self, result: dict, finished: bool) -> None:
        notices = [v for v in self.notices.values() if v]
        retries = notices.count(("retry",))
        fallbacks = notices.count(("model_fallback",))
        if (finished and not self.notice_gap) or notices:
            result.update(
                retry_notices=retries,
                fallback_notices=fallbacks,
                notices_partial=self.notice_gap or not finished,
            )
        if not fallbacks and not self.notice_gap and result.get("unavailable"):
            if peak := max((n for n in self.message_totals.values() if n), default=0):
                result.update(peak_context=peak, context_partial=True)
        successes = [v[1] for v in notices if len(v) == 2]
        if successes:
            pairs = [p for p in successes if p]
            result["compactions"] = dict(
                successes=len(successes),
                pairs=len(pairs),
                before=sum(p[0] for p in pairs),
                after=sum(p[1] for p in pairs),
            )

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
        key = block.get("id")
        if not key or not name:
            # The runner supplies an empty name for every reuse of an ID.
            self.uncertain = True
            if key:
                self.calls.pop(key, None)
            return
        if name not in validation.WRITERS:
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
            result = self._measure(events, state, start, end, finished)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, RuntimeError):
            result = {"unavailable": True}
        self.stream_metrics(result, finished)
        return result

    def _measure(self, events, state, start, end, finished):
        session, model = state["session"], state["model"]
        development = not state.get("investigate")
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
                    type(event["v"]) is not int
                    or event["v"] != 1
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
                ):
                    request_gap = True
                    continue
                if not UUID.fullmatch(key):
                    raise ValueError
                _response(responses, key, event)
            elif development and kind == "qwen-code.tool_call" and event.get("prompt_id") == prompt:
                call = event.get("call_id")
                if call in self.calls:
                    _put(tools, call, _tool(event, start, end))
                elif event.get("function_name") in validation.WRITERS:
                    self.uncertain = True

        result, request_gap = _requests(starts, ends, responses, state["usage"], request_gap, finished)
        if development:
            self._tools(
                result, tools, min(starts.values(), default=start), finished and bool(starts), request_gap
            )
        return result

    def _tools(self, result, tools, first, finished, request_gap):
        edits = []
        unknown = self.uncertain or self.changed is None or request_gap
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


def _requests(starts, ends, responses, usage, request_gap, finished):
    """Join each successful response once. Missing starts also invalidate the edit clock."""
    if not starts:
        return {"unavailable": True}, True
    if any(starts.get(k) != v[0] for k, v in ends.items()):
        raise ValueError
    request_gap |= bool(responses.keys() - starts.keys())
    outcomes_partial = (
        not finished
        or request_gap
        or len(ends) != len(starts)
        or any(end[2] not in ("success", "error", "cancelled", "interrupted") for end in ends.values())
        or any(k in responses and end[2] != "success" for k, end in ends.items())
    )
    rows = []
    peaks = []
    waits = []
    auxiliary = []
    candidates = tokens = milliseconds = matched = 0
    for key, when in starts.items():
        if key not in ends or ends[key][2] != "success" or key not in responses:
            continue
        (counts, duration, output, excluded), peak, wait = responses[key]
        if excluded is not False:
            if excluded is True:
                auxiliary.append((when, ends[key][1]))
            else:
                request_gap = True
            continue
        rows.append(counts)
        if peak:
            peaks.append(peak)
        if wait is not None and wait <= ends[key][1] - when:
            waits.append(wait)
        if accounting.count(output) and output < 2**53:
            candidates += output
        if "output" in counts and accounting.count(duration) and 0 < duration <= ends[key][1] - when:
            tokens += counts["output"]
            milliseconds += duration
            matched += 1
    partial = request_gap or not finished or len(rows) != len(starts)
    if "output" in usage and "output" not in usage["partial"] and candidates != usage["output"]:
        partial = request_gap = True
        if candidates > usage["output"]:
            rows, matched, peaks, waits = [], 0, [], []
    result = dict(
        candidate_tokens=candidates,
        inference_requests=len(starts),
        responses=len(rows),
        partial=partial,
        inference_partial=not finished or request_gap,
        request_failures=sum(end[2] == "error" and k not in responses for k, end in ends.items()),
        request_interruptions=sum(
            end[2] in ("cancelled", "interrupted") and k not in responses for k, end in ends.items()
        ),
        outcomes_partial=outcomes_partial,
        usage=accounting.combine_usage(rows),
    )
    if peaks:
        result.update(peak_context=max(peaks), context_partial=partial or len(peaks) != len(rows))
    if waits:
        result.update(
            ttft_ms=sum(waits), ttft_responses=len(waits), ttft_partial=partial or len(waits) != len(rows)
        )
    if auxiliary:
        auxiliary.sort()
        result["auxiliary_responses"] = len(auxiliary)
        if all(a[1] <= b[0] for a, b in zip(auxiliary, auxiliary[1:], strict=False)):
            result["auxiliary_ms"] = sum(b - a for a, b in auxiliary)
    if matched:
        result.update(
            generation_tokens=tokens,
            generation_ms=milliseconds,
            generation_responses=matched,
            generation_partial=matched != len(starts),
        )
    return result, request_gap or bool(auxiliary)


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

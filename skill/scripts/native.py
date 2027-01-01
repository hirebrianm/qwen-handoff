"""Qwen Code 0.32 worker telemetry. Bounded per-worker metadata only."""

import heapq
import math
import os
import re
import stat
import sys
import time
from collections import Counter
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


ERRORS = (OSError, ImportError, ValueError, TypeError, KeyError, AttributeError, OverflowError, RuntimeError)
RECOVERIES = ("repetitive_tool_calls", "stalled_tool_calls")
RECORD_TYPE = re.compile(rb'"type"\s*:\s*"([^"]+)"')
CHECKPOINT = re.compile(rb'"subtype"\s*:\s*"(chat_compression|rewind|branch_checkpoint)"')


def _checkpoint_mode(directories, path: Path) -> int:
    """Permit read bits only behind an owner-only boundary on known local permission models."""
    if sys.platform == "darwin":
        # macOS extended ACLs can grant access beyond the mode. ENOENT on an
        # existing path means no extended ACL. Reject even ambiguous ACLs.
        import ctypes
        import errno

        libc = ctypes.CDLL(None, use_errno=True)
        libc.acl_get_file.restype = ctypes.c_void_p
        for part in (*directories, path):
            acl = libc.acl_get_file(os.fsencode(part), 0x100)  # ACL_TYPE_EXTENDED
            if acl:
                libc.acl_free(ctypes.c_void_p(acl))
                raise ValueError
            if ctypes.get_errno() != errno.ENOENT:
                raise ValueError
    elif sys.platform != "linux":
        return 0o077
    return 0o7133 if any(not os.lstat(d).st_mode & 0o077 for d in directories) else 0o077


def _records(root, session, start, end, deadline, *, checkpoints=False):
    base = Path(os.environ.get("QWEN_RUNTIME_DIR") or os.environ.get("QWEN_HOME") or Path.home() / ".qwen")
    if (
        not base.is_absolute()
        or ".." in base.parts
        or time.monotonic() >= deadline
        or not UUID.fullmatch(session)
    ):
        raise ValueError
    folder = base / "projects" / re.sub("[^a-zA-Z0-9]", "-", str(root)) / "chats"
    path = folder / (session + (".jsonl" if checkpoints else ".telemetry.json"))
    runtime._safe_components(folder)
    if checkout.touches_tree(folder, root):
        raise ValueError
    directories = (base, folder.parent.parent, folder.parent, folder)
    for directory in directories:
        config._check_dir(directory, "native", False)
    if checkpoints:
        original = os.lstat(path)
        if not stat.S_ISREG(original.st_mode):
            raise ValueError
        mode = _checkpoint_mode(directories, path)
        source = config._open_owned(path, "checkpoint", forbidden=mode)
    else:
        source = config._open_private(path, "telemetry")
    with source as (stream, info):
        if stream is None or not 0 < info.st_size <= MAX_BYTES:
            raise ValueError
        if checkpoints and (not os.path.samestat(info, original) or original.st_ctime_ns != info.st_ctime_ns):
            raise ValueError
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
            if checkpoints:
                candidate = CHECKPOINT.search(line)
                if not candidate:
                    continue
                kind = RECORD_TYPE.search(line)
                if not kind or kind[1] != b"system":
                    continue
                # Do not decode rewinds or branch records. A flat count is ambiguous.
                if candidate[1] != b"chat_compression":
                    raise ValueError
            row = config._parse(line, "native")
            if (
                row.get("type") != "system"
                or row.get("sessionId") != session
                or row.get("cwd") != str(root)
                or row.get("version") != VERSION
                or not UUID.fullmatch(row["uuid"])
            ):
                raise ValueError
            stamp = datetime.fromisoformat(row["timestamp"].replace("Z", "+00:00"))
            ms = round(stamp.timestamp() * 1000)
            if stamp.tzinfo is None or not start <= ms <= end:
                raise ValueError
            if "backgroundTurn" not in row:
                yield row, ms
        final = os.fstat(stream.fileno())
        if checkpoints:
            for directory in directories:
                config._check_dir(directory, "native", False)
            if mode != _checkpoint_mode(directories, path):
                raise ValueError
        if (
            left
            or final.st_size != info.st_size
            or final.st_ctime_ns != info.st_ctime_ns
            or not os.path.samestat(info, os.lstat(path))
            or time.monotonic() >= deadline
        ):
            raise ValueError


def _checkpoints(root, session, start, end, deadline):
    found: dict = {}
    for row, ms in _records(root, session, start, end, deadline, checkpoints=True):
        if row["subtype"] != "chat_compression" or row.get("provenance") != "system":
            raise ValueError
        payload = row["systemPayload"]
        info = payload["info"]
        if (
            type(info["compressionStatus"]) is not int
            or info["compressionStatus"] != 1
            or not isinstance(payload["compressedHistory"], list)
            or not payload["compressedHistory"]
            or any(k in row or k in payload for k in ("agentId", "subagentId", "rootAgentId"))
            or not isinstance(payload.get("promptIds", []), list)
            or any(p not in (None, session + "########0") for p in payload.get("promptIds", []))
        ):
            raise ValueError
        entry = accounting.compaction_detail(
            dict(
                timestamp_ms=ms,
                trigger=info["triggerReason"],
                before=info["originalTokenCount"],
                after=info["newTokenCount"],
                before_estimated=info.get("originalTokenCountIsEstimated"),
                after_estimated=info.get("newTokenCountIsEstimated"),
            )
        )
        if entry is None:
            raise ValueError
        _put(found, row["uuid"], entry)
        # Keep the per-checkpoint detail within the existing private pass budget.
        if len(found) > config.MAX_FILE_BYTES // 512:
            raise ValueError
    return list(found.values())


def _events(root: Path, session: str, start: float, end: float, deadline: float):
    identities: dict = {}
    for row, stamp in _records(root, session, start, end, deadline):
        if row.get("subtype") != "ui_telemetry":
            raise ValueError
        payload = row["systemPayload"]
        event = payload["uiEvent"]
        if any(k.startswith("rootAgent") for k in payload) or any(
            k in event
            for k in (
                "subagentId",
                "subagent_id",
                "subagent_name",
                "permission_classifier",
                "parent_call_id",
            )
        ):
            continue
        if event["event.name"] == "request_lifecycle":
            recorded = event.get("endedAt", event.get("startedAt"))
            if accounting.count(recorded) and recorded > stamp:
                raise ValueError
        keys = ("phase", "executionId", "execution_id", "call_id")
        _put(identities, row["uuid"], (event["event.name"], *(event.get(k) for k in keys)))
        # Drop bodies before correlation. Never inspect persisted arguments.
        for field in ("function_args", "response_text", "error", "error_message"):
            event.pop(field, None)
        yield event


def _budget(now, deadline):
    return now + min(0.5, (deadline - now) / 10)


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


class Response(NamedTuple):
    counts: dict
    duration: int | None
    output: int | None
    excluded: bool
    peak: int | None
    wait: int | None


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
        previous = responses[key]
        if previous[:4] != core:
            raise ValueError
        if previous.peak != peak:
            peak = None
        if previous.wait != wait:
            wait = None
    responses[key] = Response(*core, peak, wait)


def _qa_kind(args: dict, root: Path) -> str:
    # Only project QA already distinguished by the runner. Do not interpret shell programs.
    cmd = args.get("command")
    if not isinstance(cmd, str) or not re.search(r"\bg?make[ \t]+qa\b", cmd):
        return "other"
    if args.get("is_background", False) is not False or args.get("directory", ".") not in (".", str(root)):
        return "context"
    if re.fullmatch(r"[ \t]*(?:/[\w./+-]+/)?g?make[ \t]+qa[ \t]*", cmd):
        return "direct"
    return "command"


class Evidence:
    """Correlate identifiers and numeric evidence without retaining message or tool bodies."""

    def __init__(self, root: Path):
        self.root = root
        self.calls: dict[str, tuple] = {}
        self.results: dict[str, bool | None] = {}
        self.changed: set[str] | None = None
        self.uncertain = False
        self.notices: dict[str, str | tuple | None] = {}
        self.retry_gap = False
        self.credited: set[str] = set()
        self.missing_credit: float | None = None

    def observe_notice(self, msg: dict) -> None:
        """Deduplicate main-session system notices without retaining bodies."""
        kind = msg.get("subtype")
        if kind not in ("retry", "chat_compressed"):
            return
        key, data = msg.get("uuid"), msg.get("data")
        if (
            not isinstance(key, str)
            or not UUID.fullmatch(key)
            or not isinstance(data, dict)
            or not validation.same_origin(data, msg["session_id"], None)
            or len(self.notices) >= MAX_EVENTS
        ):
            self.retry_gap |= kind == "retry"
            return
        value: str | tuple
        if kind == "retry":
            reason = data.get("reason")
            if reason not in ("retry", "model_fallback"):
                self.retry_gap = True
                return
            value = reason
        else:
            trigger = data.get("triggerReason")
            if trigger not in RECOVERIES:
                return
            before, after = data.get("originalTokenCount"), data.get("newTokenCount")
            if not all(accounting.count(n) and 0 < n < 2**53 for n in (before, after)):
                before = after = None
            value = (trigger, before, after)
        previous = self.notices.setdefault(key, value)
        if previous != value:
            self.notices[key] = None
            self.retry_gap |= kind == "retry" or isinstance(previous, str)

    def stream_metrics(self, result: dict, finished: bool, checkpoints=()) -> None:
        notices = self.notices.values()
        restarts = [v for v in notices if isinstance(v, str)]
        if restarts or (finished and not self.retry_gap):
            result.update(
                retry_notices=restarts.count("retry"),
                fallback_notices=restarts.count("model_fallback"),
                notices_partial=self.retry_gap or not finished,
            )
        recoveries = [v for v in notices if isinstance(v, tuple)]
        # No common ID with headless notices. Prefer recorded checkpoints.
        # Stalled-tool recovery can be labelled token_limit before notice emission.
        for c in sorted(checkpoints, key=lambda c: c["trigger"] not in RECOVERIES):
            for i, (trigger, before, after) in enumerate(recoveries):
                if trigger == c["trigger"] or (
                    trigger == "stalled_tool_calls"
                    and c["trigger"] == "token_limit"
                    and (before is None or (before, after) == (c["before"], c["after"]))
                ):
                    recoveries.pop(i)
                    break
        observations = [(c["trigger"], c["before"], c["after"]) for c in checkpoints] + recoveries
        if observations:
            pairs = [v for v in observations if v[1] is not None]
            triggers = Counter(v[0] for v in observations)
            manual = triggers["manual"]
            result["compactions"] = dict(
                successes=len(observations),
                automatic=len(observations) - manual,
                manual=manual,
                pairs=len(pairs),
                before=sum(v[1] for v in pairs),
                after=sum(v[2] for v in pairs),
                estimated=bool(recoveries)
                or any(
                    c["before_estimated"] is not False or c["after_estimated"] is not False
                    for c in checkpoints
                ),
                checkpoints=checkpoints,
                triggers=dict(triggers),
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
                self.calls[key] = name, None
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

    def activity(self, state, origin, since, now, deadline, quiet_since):
        """Exceptional observation only. Map native epoch milliseconds to the supervisor clock."""
        try:
            start = math.floor(state["qwen_started"] * 1000)
            end = math.floor((origin + now) * 1000)
            events = _events(self.root, state["session"], start, end, _budget(now, deadline))
            starts, ends, responses, _, gap = self._collect(events, state, start, end, live=True)
            if (
                gap
                or not starts
                or (responses.keys() | ends.keys()) - starts.keys()
                # Allow scheduling jitter, fail closed on wall-clock steps.
                or not abs(time.time() - time.monotonic() - origin) <= 0.1
            ):
                raise ValueError
            latest = since
            selected = None
            for key, (when, done, outcome) in ends.items():
                if starts[key] != when or (outcome != "success" and key in responses):
                    raise ValueError
                completed = done / 1000 - origin
                if outcome != "success" or completed <= latest or key in self.credited:
                    continue
                if key not in responses:
                    if self.missing_credit == quiet_since:
                        continue
                elif not responses[key].output or not responses[key].counts.get("output"):
                    continue
                latest = completed
                selected = key
            if selected is None:
                return since, "pending" if starts.keys() - ends.keys() else "no new activity"
            self.credited.add(selected)
            if selected not in responses:
                self.missing_credit = quiet_since
                return latest, "success without usage"
            return latest, "measured output"
        except ERRORS:
            return since, "unavailable"

    def measure(self, state: dict, deadline: float, finished: bool, *, stopped=False) -> dict:
        """Best effort only, after process cleanup. Never affect the worker disposition."""
        checkpoints = []
        result = {"unavailable": True}
        try:
            session, model = state["session"], state["model"]
            if not UUID.fullmatch(session) or not isinstance(model, str) or not model.strip():
                raise ValueError
            start = math.floor(state["qwen_started"] * 1000)
            end = math.ceil((state["qwen_started"] + state["qwen_s"]) * 1000)
            limit = _budget(time.monotonic(), deadline)
            try:
                events = _events(self.root, session, start, end, limit)
                result = self._measure(events, state, start, end, finished)
            except ERRORS:
                pass
            if not stopped:
                checkpoints = _checkpoints(self.root, session, start, end, limit)
        except ERRORS:
            pass
        self.stream_metrics(result, finished, checkpoints)
        return result

    def _collect(self, events, state, start, end, *, live=False):
        session, model = state["session"], state["model"]
        development = not live and not state.get("investigate")
        starts: dict = {}
        ends: dict = {}
        responses: dict = {}
        tools: dict = {}
        prompt = session + "########0"
        request_gap = False
        disputed = set()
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
                when = event.get("startedAt")
                if when is None:
                    request_gap = True
                    continue
                if not accounting.count(when) or not start <= when <= end:
                    raise ValueError
                if event["phase"] == "started":
                    _put(starts, key, when)
                elif event["phase"] == "ended":
                    done = event.get("endedAt")
                    if done is None:
                        request_gap = True
                        continue
                    if not accounting.count(done) or not when <= done <= end:
                        raise ValueError
                    if "durationMs" in event and (
                        not accounting.count(event["durationMs"]) or event["durationMs"] != done - when
                    ):
                        request_gap = True
                        continue
                    _put(ends, key, (when, done, event.get("outcome")))
                else:
                    raise ValueError
            elif kind == "qwen-code.api_response":
                key = event["execution_id"]
                if (
                    event.get("prompt_id") != prompt
                    or event.get("model") != model
                    or event.get("status_code") != 200
                ):
                    disputed.add(key)
                    request_gap = True
                    continue
                if not UUID.fullmatch(key):
                    raise ValueError
                _response(responses, key, event)
                if live and (
                    type(event.get("timing_excluded", False)) is not bool
                    or (
                        "total_token_count" in event
                        and responses[key].peak is None
                        and responses[key].counts.get("output")
                    )
                ):
                    request_gap = True
            elif kind in ("qwen-code.api_error", "qwen-code.api_cancel"):
                disputed.add(event.get("execution_id"))
            elif development and kind == "qwen-code.tool_call" and event.get("prompt_id") == prompt:
                call = event.get("call_id")
                if call in self.calls:
                    _put(tools, call, _tool(event, start, end))
                elif event.get("function_name") in validation.WRITERS:
                    self.uncertain = True

        for key in disputed.intersection(ends):
            if ends[key][2] == "success":
                request_gap = True
                del ends[key]
        return starts, ends, responses, tools, request_gap

    def _measure(self, events, state, start, end, finished):
        starts, ends, responses, tools, request_gap = self._collect(events, state, start, end)
        result, request_gap = _requests(starts, ends, responses, state["usage"], request_gap, finished)
        if not state.get("investigate"):
            self._tools(
                result, tools, min(starts.values(), default=start), finished and bool(starts), request_gap
            )
        return result

    def _tools(self, result, tools, first, finished, request_gap):
        edits = []
        unknown = self.uncertain or self.changed is None or request_gap
        opaque_from = math.inf
        qa = dict(executed=0, passed=0, failed=0, interrupted=0)
        gaps: Counter[str] = Counter()
        for key, (name, detail) in self.calls.items():
            tool = tools.get(key)
            if tool and (tool.name != name or tool.start < first):
                tool = None
            if name in EDIT:
                if not tool:
                    unknown = True
                    continue
                if self.results.get(key) is (tool.status != "success"):
                    if tool.status != "success" or tool.changed is False or detail == "":
                        continue
                    if tool.changed and self.changed and detail in self.changed:
                        edits.append((tool.done, detail))
                        continue
            # Unresolved edits, shell and opaque tools could write any time after starting.
            opaque_from = min(opaque_from, tool.start if tool else first)
            if name == SHELL:
                if detail == "other":
                    continue
                # One reason per observation. Only fixed categories, never tool arguments.
                if detail != "direct":
                    gaps[detail] += 1
                    continue
                if not tool:
                    gaps["unmatched_tool"] += 1
                    continue
                status = tool.status
                error = self.results.get(key)
                if status == "cancelled":
                    qa["interrupted"] += 1
                elif error is (status == "error"):
                    qa["passed" if status == "success" else "failed"] += 1
                else:
                    gaps["unclear_result" if error is None else "conflict"] += 1
                qa["executed"] += 1
        if gaps:
            result["qa_ambiguity"] = dict(gaps)
        qa["ambiguous"] = sum(gaps.values())
        if any(qa.values()):
            result["qa"] = dict(qa, partial=bool(qa["ambiguous"] or not finished or self.uncertain))
        if not unknown and edits:
            done, target = min(edits)
            ordered = done < opaque_from and all(t > done or path == target for t, path in edits)
            result["edit"] = dict(candidate_s=(done - first) / 1000, target=target, order_clear=ordered)
        elif not unknown and finished and opaque_from == math.inf and not self.changed:
            result["edit"] = "none"


def _union_ms(intervals):
    elapsed = last = 0
    for start, done in sorted(intervals):
        elapsed += max(0, done - max(start, last))
        last = max(last, done)
    return elapsed


def _requests(starts, ends, responses, usage, request_gap, finished):
    """Join responses once. Only request identity and lifecycle gaps invalidate the edit clock."""
    if not starts:
        return {"unavailable": True}, True
    request_gap |= bool((responses.keys() | ends.keys()) - starts.keys())
    successes = interruptions = 0
    failures = []
    missing = []
    measured = auxiliary = auxiliary_tokens = 0
    pairs = equal = 0
    rows = []
    peaks = []
    waits = []
    candidates = tokens = milliseconds = matched = 0
    for key, when in starts.items():
        if key not in ends:
            continue
        start, done, outcome = ends[key]
        if start != when:
            request_gap = True
            continue
        if outcome != "success":
            # A successful API response contradicts a non-successful terminal event.
            if key not in responses:
                if outcome == "error":
                    failures.append((when, done))
                elif outcome in ("cancelled", "interrupted"):
                    interruptions += 1
            continue
        successes += 1
        if key not in responses:
            missing.append((when, done))
            continue
        counts, duration, output, excluded, peak, wait = responses[key]
        if "output" in counts:
            measured += 1
            if excluded is True:
                auxiliary += 1
                auxiliary_tokens += counts["output"]
        if excluded is not False:
            continue
        rows.append(counts)
        if counts.get("matched_output"):
            pairs += 1
            equal += counts["matched_reasoning"] == counts["matched_output"]
        if peak:
            peaks.append(peak)
        if wait is not None and wait <= done - when:
            waits.append(wait)
        if accounting.count(output) and output < 2**53:
            candidates += output
        if "output" in counts and accounting.count(duration) and 0 < duration <= done - when:
            tokens += counts["output"]
            milliseconds += duration
            matched += 1
    outcomes_partial = request_gap or not finished
    # Headless totals can include auxiliary output excluded from ordinary usage.
    mismatch = "output" in usage and "output" not in usage["partial"] and candidates != usage["output"]
    if mismatch and candidates > usage["output"]:
        rows, matched, peaks, waits = [], 0, [], []
    partial = outcomes_partial or mismatch or len(rows) != len(starts)
    result = dict(
        candidate_tokens=candidates,
        inference_requests=len(starts),
        responses=len(rows),
        partial=partial,
        inference_partial=outcomes_partial or mismatch,
        usage=accounting.combine_usage(rows),
    )
    resolved = successes + len(failures) + interruptions
    if resolved:
        result.update(
            request_successes=successes,
            request_failures=len(failures),
            request_interruptions=interruptions,
            failed_ms=_union_ms(failures),
            measured_requests=measured,
            auxiliary_measurements=auxiliary,
            auxiliary_tokens=auxiliary_tokens,
            missing_usage=len(missing),
            missing_ms=_union_ms(missing),
            coverage_partial=outcomes_partial or resolved != len(starts) or successes != measured,
            outcomes_partial=outcomes_partial or resolved != len(starts),
        )
    # Keep only ranks, after duplicate, auxiliary and aggregate checks. A
    # missing generation window does not invalidate a measured output count.
    if rows and pairs:
        result.update(positive_pairs=pairs, equal_thoughts=equal)
    if measured > auxiliary and sum("output" in r for r in rows) == measured - auxiliary:
        result["largest_outputs"] = heapq.nlargest(
            accounting.LARGEST, (r["output"] for r in rows if "output" in r)
        )
    if peaks:
        result.update(peak_context=max(peaks), context_partial=partial or len(peaks) != len(rows))
    if waits:
        result.update(
            ttft_ms=sum(waits), ttft_responses=len(waits), ttft_partial=partial or len(waits) != len(rows)
        )
    if matched:
        result.update(
            generation_tokens=tokens,
            generation_ms=milliseconds,
            generation_responses=matched,
            generation_partial=matched != len(starts),
        )
    return result, request_gap


class Tool(NamedTuple):
    name: str
    start: int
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
    return Tool(event["function_name"], when, when + duration, status, changed)

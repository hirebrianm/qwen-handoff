"""Correlate Qwen Code retries with completed requests. No prompt or output logging."""

import json
import os
import re
import stat
import string
import time
import uuid
from collections import Counter, deque
from datetime import datetime
from pathlib import Path


def session_file(session, extension):
    """Look only in the explicit runtime or ordinary project location, without loading settings."""
    sid = str(uuid.UUID(str(session)))
    base = os.environ.get("QWEN_RUNTIME_DIR") or os.environ.get("QWEN_HOME")
    root = Path(base) if base else Path.home() / ".qwen"
    if root.parts[:1] == ("~",):
        root = Path.home().joinpath(*root.parts[1:])
    project = re.sub("[^A-Za-z0-9]", "-", str(Path.cwd()))
    return root / "projects" / project / "chats" / f"{sid}.{extension}"


def metadata(path):
    """An optional session file must not stall supervision on a pipe."""
    stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), encoding="utf-8")
    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
        stream.close()
        raise ValueError("session metadata unavailable")
    return stream


def _identifier(value):
    return isinstance(value, str) and bool(value.strip())


def _main_event(msg, session):
    return _identifier(session) and msg.get("session_id") == session and msg.get("parent_tool_use_id") is None


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("ambiguous telemetry")
    return obj


def _consistent_lifecycle(start, end, session):
    # Starts are optional. A new in-flight start can follow a confirmed
    # pair, but an observed start must agree with its own ending.
    if end.get("subagentId") is not None or (start and start.get("subagentId") is not None):
        return False
    return end.get("sessionId", session) == session and (
        start is None
        or (
            start.get("sessionId", session) == session
            and start.get("executionId") == end.get("executionId")
            and all(start.get(k, end.get(k)) == end.get(k) for k in ("promptId", "model"))
        )
    )


def responses(session, model, path=None, *, strict=False):
    """Yield valid completions or gaps. Strict readers also see tool and failed request boundaries."""
    started = ended = None
    seen: dict[str, str] = {}
    with metadata(path or session_file(session, "telemetry.json")) as events:
        for line in events:
            record = json.loads(line, object_pairs_hook=_unique)
            if strict and not _identifier(record.get("sessionId")):
                started = ended = None
                yield None
                continue
            if record.get("sessionId") != session:
                continue
            event = record["systemPayload"]["uiEvent"]
            name = event.get("event.name")
            key = event.get("executionId" if name == "request_lifecycle" else "execution_id")
            failed_end = (
                name == "request_lifecycle"
                and event.get("phase") == "ended"
                and event.get("outcome") in ("error", "interrupted")
            )
            if failed_end and _identifier(key) and seen.get(key) == "failure":
                continue
            if name == "request_lifecycle":
                if strict and ended is not None:
                    # A missing API record can never prove success. Keep a
                    # confirmed failure even if the client omitted its cause.
                    yield ended if ended["outcome"] == "error" else None
                phase = event.get("phase")
                if phase == "started":
                    if strict and started is not None:
                        yield None
                    started = event
                    ended = None
                    continue
                if phase == "ended":
                    ended = None
                    if strict and not _consistent_lifecycle(started, event, session):
                        yield None
                    elif event.get("outcome") == "success":
                        ended = event
                    elif (
                        strict
                        and failed_end
                        and _identifier(key)
                        and key not in seen
                        and _identifier(event.get("promptId"))
                        and event.get("model") == model
                    ):
                        seen[key] = "failure"
                        if event["outcome"] == "interrupted":
                            yield event
                        else:
                            ended = event
                    else:
                        yield None
                elif strict:
                    ended = None
                    yield None
                started = None
            elif name == "qwen-code.api_response":
                started = None
                if strict and not _identifier(key):
                    ended = None
                    yield None
                    continue
                if not key or key in seen:
                    if strict and ended:
                        if ended.get("executionId") != key or ended["outcome"] != "success":
                            yield None
                        ended = None
                    continue
                seen[key] = "response"
                if (
                    ended
                    and _identifier(model)
                    and ended.get("executionId") == key
                    and ended.get("model") == model
                    and event.get("model") == model
                    and type(event.get("status_code")) is int
                    and event["status_code"] == 200
                    and _identifier(event.get("prompt_id"))
                    and event["prompt_id"] == ended.get("promptId")
                ):
                    yield event
                else:
                    yield None
                ended = None
            elif name == "qwen-code.api_error":
                # Only a stream error follows its failed ending. Pre-stream
                # backoff breaks the streak but never occupies a retry position.
                failure = None
                if (
                    strict
                    and _identifier(key)
                    and event.get("subagent_id") is None
                    and event.get("model", model) == model
                ):
                    if seen.get(key) == "failure":
                        if not ended or ended.get("outcome") != "error" or ended["executionId"] != key:
                            continue  # A late duplicate must not clear a newer request.
                        if event.get("prompt_id", ended["promptId"]) == ended["promptId"]:
                            failure = event
                    else:
                        seen.setdefault(key, "failure")
                started = ended = None
                yield failure
            elif name == "qwen-code.tool_call":
                started = ended = None
                yield event if strict else None
    if strict and ended is not None:
        yield None


def thoughts_only(event: dict | None) -> bool:
    if not event:
        return False
    count = event.get("output_token_count")
    duration = event.get("duration_ms")
    return (
        type(count) is int
        and count > 0
        and type(event.get("thoughts_token_count")) is int
        and count == event["thoughts_token_count"]
        and type(duration) is int
        and duration >= 0
    )


# Telemetry is optional. A truncated or unfamiliar record must never kill a worker.
UNAVAILABLE = (
    OSError,
    StopIteration,
    ValueError,
    TypeError,
    AttributeError,
    KeyError,
    OverflowError,
    RecursionError,
)


def metrics(session, model, started):
    try:
        requests = [e for e in responses(session, model) if e]
        if not requests:
            return {}
        first = datetime.fromisoformat(requests[0]["event.timestamp"].replace("Z", "+00:00"))
        return dict(
            first_response_s=round(first.timestamp() - started, 3),
            api_responses=len(requests),
            api_s=round(sum(e["duration_ms"] for e in requests) / 1000, 3),
            api_peak_prompt=max(e["input_token_count"] for e in requests),
        )
    except UNAVAILABLE:
        return {}


def _retry_data(msg):
    """A discarded attempt, distinct from transport retries and preserved continuations."""
    data = msg.get("data")
    if not _identifier(msg.get("uuid")) or not isinstance(data, dict):
        return None
    discarded = data.get("discardedToolCalls")
    if (
        data.get("reason") != "retry"
        or data.get("preserveText") is not False
        or data.get("isContinuation", False) is not False
        or "attempt" in data
        or type(discarded) is not int
        or discarded < 0
    ):
        return None
    return data


def _stream_block(event):
    """A preview and a delta have different slots. Never use one as fallback for the other."""
    if "content_block" in event and "delta" in event:
        return None
    return event.get("content_block" if event.get("type") == "content_block_start" else "delta")


class _RetryWindow:
    """Keep only completions after the last break in the retry sequence."""

    def __init__(self, state):
        self.state = state
        self.retry_ids = set()
        self.announced = self.framed = False
        self.floor = self.observed = self.expected = 0
        self.backoffs: Counter[int] = Counter()
        self.restarts: set[int] = set()
        self.tools = 0
        self.tool_ids: set[str] = set()
        self.pending_tools: list[tuple[str | None, bool]] = []
        self.last_read = None

    def activity(self, msg):
        """Only main-worker output separates an abandonment from its restart notice."""
        kind = msg.get("type")
        if kind == "assistant":
            payload = msg.get("message")
            self.announced = False
            self.framed = isinstance(payload, dict) and _identifier(payload.get("id"))
        elif kind == "stream_event":
            event = msg.get("event")
            if isinstance(event, dict) and event.get("type") in (
                "message_start",
                "content_block_start",
                "content_block_delta",
                "message_stop",
            ):
                self.announced = False
                self.framed = True
        elif kind in ("user", "tool_result", "result") or (
            kind == "system" and msg.get("subtype") in ("init", "model_fallback", "chat_compressed")
        ):
            self.announced = self.framed = False

    def begin(self, msg, retry):
        uid = msg.get("uuid")
        if _identifier(uid):
            if uid in self.retry_ids:
                return False
            self.retry_ids.add(uid)
        data = msg.get("data")
        # Qwen Code can announce the same abandoned attempt again after
        # backoff, with a new UUID and no remaining calls to discard.
        repeated = (
            self.announced and retry is not None and not retry["discardedToolCalls"] and not _reasons(retry)
        )
        if repeated and not self.backoffs[self.expected]:
            # Two adjacent plain notices normally share a slot. If the first
            # request failed in transit, the second can be a separate attempt.
            self.restarts.add(self.expected - 1)
        if repeated and self.framed:
            self.announced = self.framed = False
            return False
        # The stream adapter emits failed results for calls discarded before
        # execution immediately before the retry. They have no tool telemetry.
        if self.pending_tools:
            n = data.get("discardedToolCalls") if isinstance(data, dict) else None
            if (
                type(n) is int
                and 0 < n <= len(self.pending_tools)
                and all(failed for _, failed in self.pending_tools[-n:])
            ):
                del self.pending_tools[-n:]
            if self.pending_tools:
                self.tools += len(self.pending_tools)
                self.tool_ids.update(tid for tid, _ in self.pending_tools if tid is not None)
                self.floor = self.expected = self.observed = 0
                self.backoffs.clear()
                self.restarts.clear()
                self.pending_tools.clear()
        if isinstance(data, dict) and data.get("reason") == "retry":
            if "attempt" in data:
                # A numbered transport failure and its plain restart share
                # one boundary. Neither produced a successful API response.
                self.announced = self.framed = type(data["attempt"]) is int and data["attempt"] > 0
                if self.announced:
                    self.backoffs[self.expected] += 1
                return True
            # Empty attempts have no message boundary. Keep their signals
            # for distinct API records without demanding a record per notice.
            if not repeated:
                self.expected += 1
            self.last_read = None
        self.announced = retry is not None and not repeated
        self.framed = bool(self.announced and (self.framed or retry["discardedToolCalls"] or _reasons(retry)))
        return True

    def queue_results(self, msg):
        """Keep IDs and failure flags. Only a batch of errors can be a synthetic discard."""
        payload = msg.get("message")
        blocks = payload.get("content") if isinstance(payload, dict) else None
        if msg.get("type") == "tool_result":
            blocks = [msg]
        elif msg.get("type") == "user" and payload is None:
            # A bare boundary can match only by position.
            self.pending_tools.append((None, False))
            return False
        if not isinstance(blocks, list) or not blocks:
            return False
        errors_only = True
        for block in blocks:
            if not isinstance(block, dict) or block.get("type") != "tool_result":
                errors_only = False
                continue
            tid = block.get("tool_use_id")
            failed = block.get("is_error") is True
            self.pending_tools.append((tid if _identifier(tid) else None, failed))
            errors_only &= failed and _identifier(tid)
        return errors_only

    def reset(self, msg=None):
        if msg:
            self.queue_results(msg)
        self.floor = self.expected

    def tail(self, signals=1):
        """Match only the announced positions, even when telemetry leads stdout."""
        session = self.state["session"]
        path = session_file(session, "telemetry.json")
        stat = path.stat()
        version = stat.st_ino, stat.st_size, stat.st_mtime_ns
        if version == self.last_read:
            return ()
        self.last_read = version
        upper = self.expected
        # Two bare notices may be a restart. Allow a second position only
        # when the first response was observed separately, never on read-ahead.
        if signals == 2 and upper == self.floor + 1 and self.observed == upper:
            upper += 1
        events: deque[dict] = deque(maxlen=2)
        backoffs = self.backoffs.copy()
        restarts = self.restarts.copy()
        count = anonymous = 0
        tool_ids: set[str] = set()

        def aligned():
            return len(tool_ids) + anonymous >= self.tools and (not tool_ids or self.tool_ids <= tool_ids)

        for item in responses(session, self.state["model"], path, strict=True):
            if item is None:
                # A gap breaks consecutiveness, not the ordinal of this turn.
                events.clear()
                continue
            if item["event.name"] in ("request_lifecycle", "qwen-code.api_error"):
                if not aligned():
                    continue
                events.clear()
                # A numbered backoff can also follow exhausted internal retries.
                # Match by position alone only if the API error is missing.
                if backoffs[count] and (
                    item.get("outcome") == "error"
                    or item.get("status_code") == 429
                    or item.get("failure_reason") in ("rate_limited", "overloaded", "service_unavailable")
                ):
                    backoffs[count] -= 1
                elif count in restarts:
                    restarts.remove(count)
                else:
                    count += 1
                continue
            if item["event.name"] == "qwen-code.tool_call":
                events.clear()
                if item.get("parent_call_id") is not None:
                    continue
                # A later tool turn may already be on disk. Wait for its
                # delivery instead of rebasing current retries onto that turn.
                if aligned():
                    return ()
                tid = item.get("call_id")
                if _identifier(tid):
                    tool_ids.add(tid)
                elif "call_id" not in item:
                    anonymous += 1
                count = 0
                continue
            count += 1
            if self.floor < count <= upper:
                events.append(item)
        if not aligned():
            return ()
        self.observed = count
        return events


class RetryGuard:
    """Count failed provider attempts, never thoughts, deltas or stderr lines."""

    def __init__(self, state):
        self.state = state
        self.thinking = self.visible = self.pending = False
        self.streak = 0
        self.counted = set()
        self.window = _RetryWindow(state)

    def observe(self, msg):
        if not _main_event(msg, self.state.get("session")):
            return
        self.window.activity(msg)
        kind = msg.get("type")
        if kind == "system" and msg.get("subtype") == "retry":
            data = _retry_data(msg)
            if not self.window.begin(msg, data):
                return
            if data is None or data["discardedToolCalls"] or self.visible:
                self.reset()
                return
            if self.thinking:
                self.pending = True
                self.streak = min(self.streak + 1, 2)
                self.thinking = False
            # Repeated retry notifications without new output are not completions.
            return
        if kind in ("user", "result", "tool_result") or (
            kind == "system" and msg.get("subtype") in ("init", "model_fallback", "chat_compressed")
        ):
            self.reset(msg)
            return
        thinking_type = "thinking"
        if kind == "assistant":
            payload = msg.get("message")
            blocks = payload.get("content") if isinstance(payload, dict) else None
            if not isinstance(blocks, list):
                self.visible = True
                blocks = []
        elif kind == "stream_event":
            event = msg.get("event")
            if not isinstance(event, dict):
                self.reset()
                return
            if event.get("type") not in ("content_block_start", "content_block_delta"):
                return
            if event["type"] == "content_block_delta":
                thinking_type = "thinking_delta"
            blocks = [_stream_block(event)]
        else:
            return
        for block in blocks:
            key = block.get("type") if isinstance(block, dict) else None
            if key == thinking_type:
                if not isinstance(block.get("thinking"), str):
                    self.visible = True
                elif block["thinking"].strip():
                    # A new stream supersedes any unconfirmed earlier signal.
                    self.pending = False
                    self.thinking = True
            elif key in ("text", "text_delta"):
                self.visible |= bool(str(block.get("text", "")).strip())
            elif key != "signature_delta":
                self.visible = True
        if self.visible and self.streak:
            self.break_streak()

    def break_streak(self, msg=None):
        self.streak = 0
        self.pending = False
        self.window.reset(msg)

    def reset(self, msg=None):
        self.break_streak(msg)
        self.thinking = self.visible = False

    def confirmed(self):
        """Called at retry boundaries and during backoff if metadata is still flushing."""
        if not self.pending:
            return False
        try:
            events = self.window.tail()
            if not events or not thoughts_only(events[-1]):
                return False
            last = events[-1]
            # The sidecar can flush ahead of several buffered stdout messages.
            # Require two independent signals from each channel in the same turn.
            consecutive = (
                self.streak >= 2
                and len(events) >= 2
                and thoughts_only(events[-2])
                and events[-2]["prompt_id"] == last["prompt_id"]
            )
            for item in events if consecutive else [last]:
                key = item["execution_id"]
                if key not in self.counted:
                    self.counted.add(key)
                    self.state["reasoning_only"] = len(self.counted)
                    self.state["reasoning_tokens"] = (
                        self.state.get("reasoning_tokens", 0) + item["output_token_count"]
                    )
                    self.state["reasoning_ms"] = self.state.get("reasoning_ms", 0) + item["duration_ms"]
            # At retry two the first response may have only just arrived.
            # Keep waiting for a changed file until progress or the pair settles it.
            self.pending = self.streak == 2 and not consecutive
        except UNAVAILABLE:
            return False
        if consecutive:
            # Includes client scheduling. Never report this as measured server time.
            def timestamp(event):
                return datetime.fromisoformat(event["event.timestamp"].replace("Z", "+00:00"))

            try:
                gap = timestamp(last) - timestamp(events[-2])
                self.state["retry_gap_s"] = round(gap.total_seconds() - last["duration_ms"] / 1000, 3)
            except UNAVAILABLE:
                pass
        return bool(consecutive)


LIMIT_REASONS = {"length", "max_tokens", "max_output_tokens"}


def _reasons(event):
    keys = ("finish_reason", "stop_reason", "finishReason", "stopReason")
    return [event[key] for key in keys if event.get(key) is not None]


def output_limit_evidence(event, retry_reason, fallback=None):
    """An explicit finish supersedes inference from token counts. Fail open on ambiguity.

    Only an exact count against telemetry or an operator-verified cap can substitute.
    """
    count = event.get("output_token_count")
    reasons = _reasons(event)
    if retry_reason is not None:
        reasons.append(retry_reason)
    if reasons:
        if all(isinstance(r, str) and r.lower() in LIMIT_REASONS for r in reasons):
            return "finish_reason"
        return None
    limit = event.get("max_output_tokens", event.get("max_tokens", fallback))
    if "max_tokens" in event and (type(event["max_tokens"]) is not int or event["max_tokens"] != limit):
        return None
    if type(limit) is int and limit > 0 and type(count) is int and count == limit:
        return "token_count"
    return None


class OutputLimitGuard:
    """Pair abandoned attempts on stdout with distinct local transport completions.

    Retain only IDs and the last two retry reasons. A subsequent request may already be streaming
    before the telemetry writer finishes the prior line.
    """

    def __init__(self, state, verified_limit=None, verified_model=None):
        self.state = state
        # An operator cap is detection metadata for one exact model, never a request setting.
        self.verified_limit, self.verified_model = verified_limit, verified_model
        self.window = _RetryWindow(state)
        self.next_check = 0.0
        self.reset()

    def reset(self):
        self.window.reset()
        self.retries = []
        self.calls: list[str] = []
        self.finish = None
        self.tool = False
        self.state["output_limit_streak"] = 0
        self.state.pop("output_limit_evidence", None)

    def observe(self, msg):
        if not _main_event(msg, self.state.get("session")):
            return
        self.window.activity(msg)
        kind = msg.get("type")
        if kind in ("user", "tool_result"):
            # The adapter emits error results before disclosing discarded calls.
            if not self.window.queue_results(msg):
                self.reset()
            self.tool = False
        elif kind == "result":
            self.reset()
        elif kind == "system":
            if msg.get("subtype") == "retry":
                self.retry(msg)
            elif msg.get("subtype") in ("init", "model_fallback", "chat_compressed"):
                self.reset()
        elif kind == "assistant":
            payload = msg.get("message") or {}
            blocks = payload.get("content") if isinstance(payload, dict) else None
            if not isinstance(blocks, list) or any(
                not isinstance(b, dict)
                or b.get("type") not in ("thinking", "text", "tool_use")
                or (b.get("type") == "text" and str(b.get("text", "")).strip())
                for b in blocks
            ):
                self.reset()
            else:
                calls = [b.get("id") for b in blocks if b.get("type") == "tool_use"]
                if calls:
                    if not all(map(_identifier, calls)) or len(set(calls)) != len(calls):
                        self.reset()
                        return
                    self.tool = True
                    self.calls = calls
                    # The adapter labels all tool-only messages this way, even
                    # before execution. Keep any actual provider finish reason.
                    if len(calls) == len(blocks) and payload.get("stop_reason") == "tool_use":
                        payload = {k: v for k, v in payload.items() if k != "stop_reason"}
                self.remember(payload)
        elif kind == "stream_event":
            event = msg.get("event")
            if not isinstance(event, dict):
                self.reset()
                return
            if event.get("type") not in ("message_delta", "content_block_start", "content_block_delta"):
                return
            block = _stream_block(event)
            if not isinstance(block, dict):
                self.reset()
            elif block.get("type") in ("tool_use", "input_json_delta"):
                # Only a later explicit discard can classify a buffered call as failed.
                self.tool = True
            else:
                self.remember(block)

    def remember(self, event):
        for reason in _reasons(event):
            if not isinstance(reason, str) or reason.lower() not in LIMIT_REASONS:
                self.finish = False
            elif self.finish is None:
                self.finish = reason

    def retry(self, msg):
        delivered = self.window.tools
        count = len(self.calls)
        matched = (
            self.window.pending_tools[-count:] == [(tid, True) for tid in self.calls] if count else False
        )
        data = _retry_data(msg)
        if not self.window.begin(msg, data):
            return
        if self.window.tools != delivered:
            # A real tool (even a failed one) separates the two attempts.
            self.retries.clear()
            self.state["output_limit_streak"] = 0
        self.calls.clear()
        if data is None or (self.tool and not data["discardedToolCalls"]):
            self.reset()
            return
        if count and data["discardedToolCalls"] and (not matched or count != data["discardedToolCalls"]):
            self.reset()
            return
        self.remember(data)
        if self.finish is False:
            self.reset()
            return
        self.retries = (self.retries + [self.finish])[-2:]
        self.tool = False
        self.finish = None
        self.next_check = 0.0

    def confirmed(self):
        # No sidecar I/O during normal work. Poll only while a retry is unpaired,
        # including when the client immediately starts streaming another attempt.
        if not self.retries or self.tool or self.window.pending_tools or time.monotonic() < self.next_check:
            return False
        # One snapshot at the first retry is enough. Only a pair needs a recheck
        # for a delayed flush. Never scan the session on each token.
        self.next_check = float("inf") if len(self.retries) == 1 else time.monotonic() + 0.25
        try:
            model = self.state["model"]
            if not model:
                return False
            fallback = self.verified_limit if self.verified_model == model else None
            events = self.window.tail(len(self.retries))
            if not events:
                return False
            streak: list[dict] = []
            evidence = []
            # Drop unflushed retries from the right before pairing. Otherwise
            # a later finish reason can be credited to an earlier completion.
            missing = max(0, self.window.expected - self.window.observed)
            reasons = self.retries[: max(0, len(self.retries) - missing)]
            for item, reason in zip(reversed(events), reversed(reasons), strict=False):
                if not item or (streak and item["prompt_id"] != streak[0]["prompt_id"]):
                    break
                source = output_limit_evidence(item, reason, fallback)
                if not source:
                    break
                streak.append(item)
                evidence.append(source)
            self.state["output_limit_streak"] = len(streak)
            if len(streak) == 2:
                self.state["output_limit_evidence"] = evidence[::-1]
                return True
        except UNAVAILABLE:
            pass
        return False


class RepetitionGuard:
    """Count a single run in live main-worker thinking deltas, never message replays."""

    LIMIT = 2048

    def __init__(self, state):
        self.state = state
        self.reset()

    def reset(self):
        self.index = None
        self.last = None
        self.count = 0

    def observe(self, msg):
        if not _main_event(msg, self.state.get("session")):
            return False
        event = msg.get("event")
        if (
            msg.get("type") != "stream_event"
            or not isinstance(event, dict)
            or event.get("type") != "content_block_delta"
        ):
            self.reset()
            return False
        delta = _stream_block(event)
        index = event.get("index")
        if (
            type(index) is not int
            or index < 0
            or not isinstance(delta, dict)
            or delta.get("type") != "thinking_delta"
            or not isinstance(delta.get("thinking"), str)
        ):
            self.reset()
            return False
        if index != self.index:
            self.reset()
            self.index = index
        for char in delta["thinking"]:
            if char not in string.punctuation:
                self.count = 0
                self.last = None
            else:
                code = ord(char)
                self.count = self.count + 1 if code == self.last else 1
                self.last = code
                if self.count == self.LIMIT:
                    self.state.update(repetitive_generation=1, repeated_characters=self.count)
                    self.reset()
                    return True
        return False

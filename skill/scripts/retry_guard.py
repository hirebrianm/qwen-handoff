"""Correlate Qwen Code retries with completed requests. No prompt or output logging."""

import json
import os
import re
import stat
import string
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import NamedTuple, TypeGuard


def session_file(session, extension):
    """Look only in the explicit runtime or ordinary project location, without loading settings."""
    sid = str(uuid.UUID(str(session)))
    base = os.environ.get("QWEN_RUNTIME_DIR") or os.environ.get("QWEN_HOME")
    root = Path(base) if base else Path.home() / ".qwen"
    if root.parts[:1] == ("~",):
        root = Path.home().joinpath(*root.parts[1:])
    # The client's JavaScript regexp replaces each UTF-16 code unit.
    project = re.sub("[^A-Za-z0-9]", lambda m: "--" if ord(m[0]) > 0xFFFF else "-", str(Path.cwd()))
    return root / "projects" / project / "chats" / f"{sid}.{extension}"


def metadata(path):
    """An optional session file must not stall supervision on a pipe."""
    stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), encoding="utf-8")
    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
        stream.close()
        raise ValueError("session metadata unavailable")
    return stream


def _identifier(value: object) -> TypeGuard[str]:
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
    return end.get("sessionId", session) == session and (
        start is None
        or (
            start.get("sessionId", session) == session
            and start.get("executionId") == end.get("executionId")
            and all(start.get(k, end.get(k)) == end.get(k) for k in ("promptId", "model"))
        )
    )


_UNALIGNED = object()


class _Failure(NamedTuple):
    pre_stream: bool
    plain: bool
    numbered: bool


def _failure(event, identified=False, *, stream=False):
    """Classify possible observations. No provider directive is recorded."""
    reason = event.get("failure_reason")
    # Sparse events can expose throttling only as a status. This identifies
    # numbered notifications, never whether the provider retried internally.
    throttled = reason == "rate_limited" or (reason is None and event.get("status_code") == 429)
    capacity = reason in ("service_unavailable", "overloaded")
    numbered = throttled or capacity or reason is None
    transport = (
        not stream
        and identified
        and reason in ("network_error", "timeout", "server_error", "invalid_request")
    )
    plain = not throttled and (stream or not (transport or capacity))
    return _Failure(not stream, plain, numbered)


# Project before buffering. In particular, never retain tool arguments,
# output, prompts or error messages. An auxiliary response can identify
# a whole interleaved lifecycle only when its final record arrives.
_FIELDS = frozenset(
    """
    event.name event.timestamp executionId execution_id phase outcome sessionId
    promptId prompt_id model failure_reason status_code call_id duration_ms
    input_token_count output_token_count thoughts_token_count max_tokens
    max_output_tokens finish_reason stop_reason finishReason stopReason
""".split()
)


def _main_records(events, session):
    records: list[tuple[object, dict]] = []
    excluded = set()
    for line in events:
        record = json.loads(line, object_pairs_hook=_unique)
        if not _identifier(record.get("sessionId")):
            records.append((None, {}))
            continue
        if record["sessionId"] != session:
            continue
        event = record["systemPayload"]["uiEvent"]
        name = event.get("event.name")
        if name not in (
            "request_lifecycle",
            "qwen-code.api_error",
            "qwen-code.api_response",
            "qwen-code.tool_call",
        ):
            continue
        key = event.get("executionId" if name == "request_lifecycle" else "execution_id")
        if (
            event.get("parent_call_id") is not None
            or event.get("subagentId") is not None
            or event.get("subagent_id") is not None
            or event.get("permission_classifier") is True
            or event.get("timing_excluded") is True
        ):
            if _identifier(key) and name != "qwen-code.tool_call":
                excluded.add(key)
            continue
        records.append((key, {k: v for k, v in event.items() if k in _FIELDS}))
    for key, event in records:
        if not _identifier(key) or key not in excluded:
            yield key, event


def responses(session, model, path=None, *, strict=False):
    """Yield valid completions or gaps.

    Strict readers also see tools and request endings. None breaks a streak
    without consuming a notice. _UNALIGNED invalidates the current tool turn.
    """
    started = ended = None
    seen: set[str] = set()
    with metadata(path or session_file(session, "telemetry.json")) as events:
        for key, event in _main_records(events, session):
            name = event.get("event.name")
            if not name:
                if strict:
                    started = ended = None
                    yield _UNALIGNED
                continue
            # Duplicates of a settled request cannot clear the next start
            # or ending. A stream error can still be awaiting its API error.
            if name in ("request_lifecycle", "qwen-code.api_response") and _identifier(key) and key in seen:
                continue
            if name == "request_lifecycle":
                if strict and ended is not None:
                    # A known ending without its API record still occupies a
                    # position. An orphan start has no such interpretation.
                    yield ended
                phase = event.get("phase")
                if phase == "started":
                    if strict and started is not None:
                        yield _UNALIGNED
                    started = event
                    ended = None
                    continue
                if phase == "ended":
                    ended = None
                    if strict and not _consistent_lifecycle(started, event, session):
                        yield _UNALIGNED if started else None
                    elif event.get("outcome") == "success":
                        ended = event
                    elif event.get("outcome") not in ("error", "interrupted"):
                        yield _UNALIGNED if strict else None
                    elif (
                        strict
                        and _identifier(key)
                        and _identifier(event.get("promptId"))
                        and event.get("model") == model
                    ):
                        seen.add(key)
                        if event["outcome"] == "interrupted":
                            yield event
                        else:
                            ended = event
                    else:
                        yield None
                elif strict:
                    ended = None
                    yield _UNALIGNED
                started = None
            elif name == "qwen-code.api_response":
                started = None
                if strict and not _identifier(key):
                    yield ended or _UNALIGNED
                    ended = None
                    continue
                if not key:
                    continue
                seen.add(key)
                if (
                    ended
                    and ended.get("outcome") == "success"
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
                    yield (ended or _UNALIGNED) if strict else None
                ended = None
            elif name == "qwen-code.api_error":
                # Before a stream opens the client logs the error first.
                # Only the outer retry loop emits a notice in this case.
                paired = ended and ended["outcome"] == "error" and ended["executionId"] == key
                if _identifier(key) and key in seen and not paired:
                    continue  # A late duplicate must not clear a newer request.
                if strict and ended:
                    if (
                        paired
                        and event.get("model", model) == model
                        and event.get("prompt_id", ended["promptId"]) == ended["promptId"]
                    ):
                        yield _failure(event, stream=True)
                    else:
                        yield _UNALIGNED
                else:
                    if strict and _identifier(key):
                        seen.add(key)
                    if strict:
                        identified = (
                            started
                            and started.get("sessionId") == session
                            and started.get("executionId") == key
                            and started.get("promptId") == event.get("prompt_id")
                            and started.get("model") == event.get("model") == model
                        )
                        yield _failure(event, identified)
                    else:
                        yield None
                started = ended = None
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


# Qwen Code 0.30.6 can exhaust its inner connection loop on attempt seven.
# This only enables a possible replay. No number of errors proves one.
_INNER_LIMIT = 7


def _align(items, notices, signals, qualify):
    """Keep the weakest qualifying suffix at each reachable notice position.

    Once all notices have been consumed, later executions can only veto
    the result via another alignment. Never use them to complete that path.
    """
    end = len(notices)
    floor = end - len(signals)
    paths: dict[tuple[int, bool, int], tuple] = {(0, False, 0): ()}
    answer = None

    def advance(cursor, nested=False, tail=(), silent=0):
        nonlocal answer
        key = (cursor, nested, silent)
        if cursor == end:
            if answer is None or len(tail) < len(answer):
                answer = tail
        elif key not in following or len(tail) < len(following[key]):
            following[key] = tail

    for item in items:
        if not paths:
            break
        following: dict[tuple[int, bool, int], tuple] = {}
        for (i, nested, pre), prior in paths.items():
            notice = notices[i]
            numbered = notice in ("backoff", "stream_backoff")
            restart = i + 1 < end and notices[i + 1] == "plain"
            if item is None:
                advance(i, nested)
                continue
            if isinstance(item, _Failure):
                if item.pre_stream:
                    advance(i, nested, silent=min(_INNER_LIMIT - 1, pre + 1))
                    # Neither recovery nor exhaustion can account for fresh frames.
                    exhausted = not item.numbered and pre + 1 >= _INNER_LIMIT
                    if notice == "plain" and (item.plain or exhausted) and not nested:
                        advance(i + 1)
                elif not numbered and item.plain:
                    advance(i + 1)
                if numbered and item.numbered and (not item.pre_stream or notice == "backoff"):
                    advance(i + 1 + int(restart))
                continue
            if item.get("outcome") == "error":
                if not numbered:
                    return ()  # Missing cause. Even the order of the error is uncertain.
                advance(i + 1 + int(restart))
                continue
            if item.get("outcome") == "interrupted":
                if not numbered:
                    advance(i + 1)
                continue
            if numbered:
                continue
            if notice == "boundary":
                advance(i + 1)
                continue
            tail: tuple = ()
            if i >= floor and item.get("outcome") != "success":
                evidence = qualify(item, signals[i - floor])
                if evidence:
                    if prior and prior[-1][0]["prompt_id"] == item["prompt_id"]:
                        tail = prior[-1:]
                    tail += ((item, evidence),)
            # The outer loop announces a restart. Escalation and its
            # nested retries announce only once, even for empty responses.
            if restart and not nested:
                advance(i + 2, False, tail)
            advance(i + 1, True, tail)
        paths = following
    if answer is not None:
        return answer
    # The sidecar can lag stdout. Expose at most one provisional observation.
    return min(paths.values(), key=len, default=())[-1:]


class _RetryWindow:
    """Keep only completions after the last break in the retry sequence."""

    def __init__(self, state):
        self.state = state
        self.retry_ids = set()
        self.framed = False
        self.notices: list[str] = []
        self.tools = 0
        self.tool_ids: set[str] = set()
        self.pending_tools: list[tuple[str | None, bool]] = []
        self.version = None
        self.items: tuple = ()
        self.checked: set[str] = set()

    def activity(self, msg):
        """A restart has no intervening main-worker output."""
        kind = msg.get("type")
        if kind == "assistant":
            self.framed = True
        elif kind == "stream_event":
            event = msg.get("event")
            if isinstance(event, dict) and event.get("type") in (
                "message_start",
                "content_block_start",
                "content_block_delta",
                "content_block_stop",
                "message_delta",
                "message_stop",
            ):
                self.framed = True
        # Synthetic errors are followed immediately by retry. New model
        # output after a result belongs to the next tool turn.
        if self.pending_tools and kind in ("assistant", "stream_event"):
            self.deliver()
            self.framed = True
            return True
        return False

    def deliver(self):
        self.tools += len(self.pending_tools)
        self.tool_ids.update(tid for tid, _ in self.pending_tools if tid is not None)
        self.notices.clear()
        self.pending_tools.clear()
        self.framed = False

    def begin(self, msg, retry):
        uid = msg.get("uuid")
        if _identifier(uid):
            if uid in self.retry_ids:
                return False
            self.retry_ids.add(uid)
        data = msg.get("data")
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
                self.deliver()
        # Keep the order until we know which executions actually failed.
        # Only an unframed, unqualified notice can be a second announcement.
        if retry is not None:
            kind = "attempt" if self.framed or retry["discardedToolCalls"] or _reasons(retry) else "plain"
        elif isinstance(data, dict) and type(data.get("attempt")) is int and data["attempt"] > 0:
            kind = "stream_backoff" if self.framed else "backoff"
        else:
            kind = "boundary"
        self.notices.append(kind)
        self.framed = False
        self.checked.clear()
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

    def turn(self, path):
        """Ignore earlier tool turns. A future turn on disk suspends matching."""
        tool_ids: set[str] = set()
        anonymous = 0

        aligned = self.tools == 0
        for item in responses(self.state["session"], self.state["model"], path, strict=True):
            if isinstance(item, dict) and item["event.name"] == "qwen-code.tool_call":
                if aligned:
                    raise ValueError("tool result not yet delivered")
                tid = item.get("call_id")
                if _identifier(tid):
                    tool_ids.add(tid)
                elif "call_id" not in item:
                    anonymous += 1
                aligned = len(tool_ids) + anonymous >= self.tools and (
                    not tool_ids or self.tool_ids <= tool_ids
                )
            elif aligned:
                if item is _UNALIGNED:
                    raise ValueError("ambiguous request order")
                yield item

    def tail(self, kind, signals, qualify):
        path = session_file(self.state["session"], "telemetry.json")
        stat = path.stat()
        version = stat.st_ino, stat.st_size, stat.st_mtime_ns, self.tools
        if version != self.version:
            # Share one validated turn across both guards. Never cache the
            # raw session or use a partial read as evidence.
            self.items = tuple(self.turn(path))
            self.version = version
            self.checked.clear()
        if kind in self.checked:
            return None
        self.checked.add(kind)
        return _align(self.items, self.notices, signals, qualify)


class RetryGuard:
    """Count failed provider attempts, never thoughts, deltas or stderr lines."""

    def __init__(self, state, limits=None):
        self.state = state
        self.thinking = self.visible = self.pending = False
        self.retries: list[bool] = []
        self.counted = set()
        self.limits = limits or OutputLimitGuard(state)
        self.window = self.limits.window

    def observe(self, msg):
        if not _main_event(msg, self.state.get("session")):
            return
        # Observe main output, tool results and notice IDs exactly once.
        data = self.limits.observe_main(msg)
        kind = msg.get("type")
        if kind == "system" and msg.get("subtype") == "retry":
            if data is False:  # Duplicate notice.
                return
            if data is None or data["discardedToolCalls"] or self.visible:
                self.reset()
                return
            self.retries.append(self.thinking)
            if self.thinking:
                self.pending = True
                self.thinking = False
            # Repeated retry notifications without new output are not completions.
            return
        if kind in ("user", "result", "tool_result") or (
            kind == "system" and msg.get("subtype") in ("init", "model_fallback", "chat_compressed")
        ):
            self.reset()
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
        if self.visible and self.retries:
            self.break_streak()

    def break_streak(self):
        self.retries.clear()
        self.pending = False

    def reset(self):
        self.break_streak()
        self.thinking = self.visible = False

    def confirmed(self):
        """Called at retry boundaries and during backoff if metadata is still flushing."""
        if not self.pending:
            return False
        try:
            events = self.window.tail(
                "reasoning", self.retries, lambda item, thinking: thinking and thoughts_only(item)
            )
            if not events:
                return False
            for item, _ in events:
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
            self.pending = len(self.retries) >= 2 and len(events) < 2
        except UNAVAILABLE:
            return False
        if len(events) < 2:
            return False

        # Includes client scheduling. Never report this as measured server time.
        def timestamp(event):
            return datetime.fromisoformat(event["event.timestamp"].replace("Z", "+00:00"))

        try:
            (first, _), (last, _) = events
            gap = timestamp(last) - timestamp(first)
            self.state["retry_gap_s"] = round(gap.total_seconds() - last["duration_ms"] / 1000, 3)
        except UNAVAILABLE:
            pass
        return True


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

    Retain only IDs and retry metadata. A subsequent request may already be streaming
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
        self.retries = []
        self.calls: list[str] = []
        self.finish = None
        self.tool = False
        self.state["output_limit_streak"] = 0
        self.state.pop("output_limit_evidence", None)

    def observe(self, msg):
        if not _main_event(msg, self.state.get("session")):
            return
        self.observe_main(msg)

    def observe_main(self, msg):
        if self.window.activity(msg):
            self.reset()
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
                delivered = self.window.tools
                count = len(self.calls)
                matched = len(set(self.calls)) == count and self.window.pending_tools[-count:] == [
                    (tid, True) for tid in self.calls
                ]
                data = _retry_data(msg)
                if not self.window.begin(msg, data):
                    return False
                if self.window.tools != delivered:
                    self.reset()
                self.retry(data, count, matched)
                return data
            if msg.get("subtype") in ("init", "model_fallback", "chat_compressed"):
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
                self.finish = False
            else:
                calls = [b.get("id") for b in blocks if b.get("type") == "tool_use"]
                if calls:
                    if not all(map(_identifier, calls)):
                        self.reset()
                        self.finish = False
                        return None
                    self.tool = True
                    self.calls.extend(calls)
                    # The adapter labels all tool-only messages this way, even
                    # before execution. Keep any actual provider finish reason.
                    if len(calls) == len(blocks) and payload.get("stop_reason") == "tool_use":
                        payload = {k: v for k, v in payload.items() if k != "stop_reason"}
                self.remember(payload)
        elif kind == "stream_event":
            event = msg.get("event")
            if not isinstance(event, dict):
                self.reset()
                return None
            if event.get("type") not in ("message_delta", "content_block_start", "content_block_delta"):
                return None
            block = _stream_block(event)
            if not isinstance(block, dict):
                self.reset()
            elif block.get("type") in ("tool_use", "input_json_delta"):
                # Only a later explicit discard can classify a buffered call as failed.
                self.tool = True
            else:
                self.remember(block)

        return None

    def remember(self, event):
        for reason in _reasons(event):
            if not isinstance(reason, str) or reason.lower() not in LIMIT_REASONS:
                self.finish = False
            elif self.finish is None:
                self.finish = reason

    def retry(self, data, count, matched):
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
        self.retries.append(self.finish)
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
            events = self.window.tail(
                "limit", self.retries, lambda item, reason: output_limit_evidence(item, reason, fallback)
            )
            if events is None:
                return False
            self.state["output_limit_streak"] = len(events)
            if len(events) == 2:
                self.state["output_limit_evidence"] = [source for _, source in events]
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

"""Correlate Qwen Code retries with completed requests. No prompt or output logging."""

import json
import os
import re
import stat
import string
import time
import uuid
from collections import deque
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


def responses(session, model, path=None, *, strict=False):
    """Read only this session's metadata. Yield None on an intervening tool or error."""
    ended = None
    seen = set()
    with metadata(path or session_file(session, "telemetry.json")) as events:
        for line in events:
            record = json.loads(line)
            if record.get("sessionId") != session:
                continue
            event = record["systemPayload"]["uiEvent"]
            name = event.get("event.name")
            if name == "request_lifecycle":
                if strict and ended is not None:
                    # A successful lifecycle without its API record is a gap.
                    yield None
                if event.get("phase") == "started":
                    ended = None
                elif event.get("phase") == "ended":
                    ended = event if event.get("outcome") == "success" else None
                    if not ended:
                        yield None
            elif name == "qwen-code.api_response":
                key = event.get("execution_id")
                if strict and (not isinstance(key, str) or not key):
                    ended = None
                    yield None
                    continue
                if not key or key in seen:
                    continue
                seen.add(key)
                if (
                    ended
                    and ended.get("executionId") == key
                    and ended.get("model") == model
                    and event.get("model") == model
                    and event.get("status_code") == 200
                    and event.get("prompt_id")
                    and event["prompt_id"] == ended.get("promptId")
                ):
                    yield event
                else:
                    yield None
                ended = None
            elif name in ("qwen-code.tool_call", "qwen-code.api_error"):
                ended = None
                yield None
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
        and count == event.get("thoughts_token_count")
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


class RetryGuard:
    """Count failed provider attempts, never thoughts, deltas or stderr lines."""

    def __init__(self, state):
        self.state = state
        self.thinking = self.visible = self.pending = False
        self.streak = 0
        self.counted = set()
        self.retry_ids = set()
        self.last_read = None
        self.barrier = set()

    def observe(self, msg):
        if msg.get("parent_tool_use_id") or not self.state.get("session"):
            return
        if msg.get("session_id") != self.state["session"]:
            return
        kind = msg.get("type")
        if kind == "system" and msg.get("subtype") == "retry":
            uid = msg.get("uuid")
            if isinstance(uid, str):
                if uid in self.retry_ids:
                    return
                self.retry_ids.add(uid)
            data = msg.get("data")
            if (
                not isinstance(data, dict)
                or data.get("reason") != "retry"
                or data.get("preserveText") is not False
                or data.get("discardedToolCalls") != 0
                or "attempt" in data
                or self.visible
            ):
                self.reset()
            elif self.thinking:
                self.pending = True
                self.streak += 1
                self.last_read = None
                self.thinking = False
            # Repeated retry notifications without new output are not completions.
            return
        if kind in ("user", "result"):
            self.reset()
            return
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
            blocks = [event.get("content_block") or event.get("delta")]
        else:
            return
        for block in blocks:
            key = block.get("type") if isinstance(block, dict) else None
            if key in ("thinking", "thinking_delta"):
                if block.get("thinking"):
                    # A new stream supersedes any unconfirmed earlier signal.
                    self.pending = False
                    self.thinking = True
            elif key in ("text", "text_delta"):
                self.visible |= bool(str(block.get("text", "")).strip())
            elif key != "signature_delta":
                self.visible = True
        if self.visible and self.streak:
            self.break_streak()

    def break_streak(self):
        self.streak = 0
        self.pending = False
        self.barrier.update(self.counted)

    def reset(self):
        self.break_streak()
        self.thinking = self.visible = False

    def confirmed(self):
        """Called at retry boundaries and during backoff if metadata is still flushing."""
        if not self.pending:
            return False
        try:
            path = session_file(self.state["session"], "telemetry.json")
            stat = path.stat()
            version = (stat.st_ino, stat.st_mtime_ns, stat.st_size)
            if self.last_read == version:
                return False
            self.last_read = version
            events = list(responses(self.state["session"], self.state["model"], path))
            if not events or not thoughts_only(events[-1]):
                return False
            last = events[-1]
            if last["execution_id"] in self.barrier:
                return False
            # The sidecar can flush ahead of several buffered stdout messages.
            # Require two independent signals from each channel in the same turn.
            consecutive = (
                self.streak >= 2
                and len(events) >= 2
                and thoughts_only(events[-2])
                and events[-2]["execution_id"] not in self.barrier
                and events[-2]["prompt_id"] == last["prompt_id"]
            )
            for item in events[-2:] if consecutive else [last]:
                key = item["execution_id"]
                if key not in self.counted:
                    self.counted.add(key)
                    self.state["reasoning_only"] = len(self.counted)
                    self.state["reasoning_tokens"] = (
                        self.state.get("reasoning_tokens", 0) + item["output_token_count"]
                    )
                    self.state["reasoning_ms"] = self.state.get("reasoning_ms", 0) + item["duration_ms"]
                    self.pending = False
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
        self.retry_ids = set()
        self.blocked = set()
        self.matched = set()
        self.last_read = None
        self.next_check = 0.0
        self.reset()

    def reset(self):
        self.blocked.update(self.matched)
        self.matched.clear()
        self.retries = []
        self.finish = None
        self.tool = False
        self.state["output_limit_streak"] = 0
        self.state.pop("output_limit_evidence", None)

    def observe(self, msg):
        session = self.state.get("session")
        if not session or msg.get("session_id") != session or msg.get("parent_tool_use_id"):
            return
        kind = msg.get("type")
        if kind in ("user", "result", "tool_result"):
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
                or b.get("type") not in ("thinking", "text")
                or (b.get("type") == "text" and str(b.get("text", "")).strip())
                for b in blocks
            ):
                self.reset()
            else:
                self.remember(payload)
        elif kind == "stream_event":
            event = msg.get("event") or {}
            if not isinstance(event, dict):
                self.reset()
                return
            block = event.get("content_block") or event.get("delta") or {}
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
        uid, data = msg.get("uuid"), msg.get("data")
        if not isinstance(uid, str) or not uid or not isinstance(data, dict):
            self.reset()
            return
        if uid in self.retry_ids:
            return
        self.retry_ids.add(uid)
        discarded = data.get("discardedToolCalls")
        if (
            data.get("reason") != "retry"
            or data.get("preserveText") is not False
            or data.get("isContinuation")
            or "attempt" in data
            or type(discarded) is not int
            or discarded < 0
            or (self.tool and not discarded)
        ):
            self.reset()
            return
        self.remember(data)
        if self.finish is False:
            self.reset()
            return
        self.retries = (self.retries + [self.finish])[-2:]
        self.tool = False
        self.finish = self.last_read = None
        self.next_check = 0.0

    def confirmed(self):
        # No sidecar I/O during normal work. Poll only while a retry is unpaired,
        # including when the client immediately starts streaming another attempt.
        if not self.retries or self.tool or time.monotonic() < self.next_check:
            return False
        # One snapshot at the first retry is enough. Only a pair needs a recheck
        # for a delayed flush. Never scan the session on each token.
        self.next_check = float("inf") if len(self.retries) == 1 else time.monotonic() + 0.25
        try:
            session, model = self.state["session"], self.state["model"]
            path = session_file(session, "telemetry.json")
            stat = path.stat()
            version = stat.st_ino, stat.st_size, stat.st_mtime_ns
            if version == self.last_read:
                return False
            self.last_read = version
            if not model:
                return False
            fallback = self.verified_limit if self.verified_model == model else None
            events = deque(responses(session, model, path, strict=True), maxlen=2)
            streak: list[dict] = []
            evidence = []
            for item, reason in zip(reversed(events), reversed(self.retries), strict=False):
                if (
                    not item
                    or item["execution_id"] in self.blocked
                    or (streak and item["prompt_id"] != streak[0]["prompt_id"])
                ):
                    break
                if not isinstance(item["prompt_id"], str):
                    break
                source = output_limit_evidence(item, reason, fallback)
                if not source:
                    break
                self.matched.add(item["execution_id"])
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
        session = self.state.get("session")
        if not session or msg.get("session_id") != session or msg.get("parent_tool_use_id"):
            return False
        event = msg.get("event")
        if (
            msg.get("type") != "stream_event"
            or not isinstance(event, dict)
            or event.get("type") != "content_block_delta"
        ):
            self.reset()
            return False
        delta = event.get("delta")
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

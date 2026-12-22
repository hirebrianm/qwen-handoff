"""Signed private validation receipts for developer QA runs.

``bind(plan, attempt)`` returns a copy of a JSON plan dict carrying the
supervisor's unique ``attempt`` string and a fresh random ``receipt_key``
(32 bytes of hex, unique even for the same attempt). ``append(path, plan,
passed, started, elapsed_s, tree)`` writes one signed JSON object line to a
private append-only file (regular, owner-only 0600, never a symlink, FIFO or
extra link). Each signature is HMAC-SHA256 over canonical JSON binding the
entire plan except the key, the attempt, a sequential chain index and the
previous signature, plus the event fields ``event``, ``passed``, ``started``,
``elapsed_s`` and ``tree``; neither the plan nor the key is stored.
``read(path, plan)`` returns verified events with exact field types and
fails closed with ValueError on duplicates, blank, malformed, truncated,
nonfinite, oversize, reordered or altered records; a missing file yields an
empty list. Limits: 8 events and 32 KiB. Ordinary valid failures (``passed``
false, ``tree`` null) never raise. This module claims no process isolation
and cannot detect truncation rollback without external state; the supervisor
separately checks the last passed timestamp and tree.
"""

import copy
import hmac
import json
import math
import os
import re
import secrets
import stat

EVENT = "developer_qa"
FAST = "developer_qa_fast"
MAX_EVENTS = 8
MAX_BYTES = 32 * 1024
_HEX64 = re.compile(r"[0-9a-f]{64}")
_KEYS = frozenset({"event", "passed", "started", "elapsed_s", "tree", "index", "prev", "sig"})


def bind(plan, attempt):
    """Return a copy of ``plan`` bound to ``attempt`` with a fresh key."""
    if not isinstance(plan, dict):
        raise ValueError("plan must be a JSON object")
    if not isinstance(attempt, str) or not attempt:
        raise ValueError("attempt must be a nonempty string")
    bound = copy.deepcopy(plan)
    bound["attempt"] = attempt
    bound["receipt_key"] = secrets.token_hex(32)
    return bound


def _key_of(plan):
    if not isinstance(plan, dict):
        raise ValueError("plan must be a JSON object")
    key = plan.get("receipt_key")
    if not isinstance(key, str) or not _HEX64.fullmatch(key):
        raise ValueError("plan is not bound: receipt_key must be 64 hex characters")
    return bytes.fromhex(key)


def _number(value, name):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or value < 0
        or value > 1e25
        or not math.isfinite(value)
    ):
        raise ValueError(f"{name} must be a nonnegative finite number")


def _validate(passed, started, elapsed_s, tree):
    if not isinstance(passed, bool):
        raise ValueError("passed must be a bool")
    _number(started, "started")
    _number(elapsed_s, "elapsed_s")
    if tree is None:
        if passed:
            raise ValueError("tree is required when passed is true")
    elif not isinstance(tree, str) or not _HEX64.fullmatch(tree):
        raise ValueError("tree must be null or 64 hex characters")


def _check_file(info):
    if not stat.S_ISREG(info.st_mode):
        raise ValueError("receipt path must be a regular file")
    if info.st_nlink != 1:
        raise ValueError("receipt file must have a single link")
    if info.st_uid != os.getuid():
        raise ValueError("receipt file must be owned by the current user")
    if stat.S_IMODE(info.st_mode) & 0o077:
        raise ValueError("receipt file must be owner-only (0600)")


def _signature(key: bytes, record: dict, plan: dict) -> str:
    payload = {name: record[name] for name in ("event", "passed", "started", "elapsed_s", "tree")}
    payload.update(
        index=record["index"],
        prev=record["prev"],
        attempt=plan.get("attempt"),
        plan={k: v for k, v in plan.items() if k != "receipt_key"},
    )
    message = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hmac.digest(key, message.encode("utf-8"), "sha256").hex()


def _parse(text: str, key: bytes, plan: dict) -> list[dict]:
    if text and not text.endswith("\n"):
        raise ValueError("truncated receipt")
    records = []
    previous = None
    for position, line in enumerate(text.splitlines()):
        if not line.strip():
            raise ValueError(f"blank receipt line {position}")
        try:
            record = json.loads(line)
        except (ValueError, RecursionError) as exc:
            raise ValueError(f"malformed receipt line {position}") from exc
        if not isinstance(record, dict) or set(record) != _KEYS:
            raise ValueError(f"receipt line {position} has unexpected keys")
        if record["event"] != EVENT and not (
            record["event"] == FAST and plan.get("fast") and position < MAX_EVENTS - 1
        ):
            raise ValueError(f"receipt line {position} is not {EVENT}")
        _validate(record["passed"], record["started"], record["elapsed_s"], record["tree"])
        if json.dumps(record, sort_keys=True, separators=(",", ":")) != line:
            raise ValueError("noncanonical receipt or duplicate field")
        if not isinstance(record["index"], int) or isinstance(record["index"], bool):
            raise ValueError(f"index on line {position} must be an int")
        if record["prev"] is not None and (
            not isinstance(record["prev"], str) or not _HEX64.fullmatch(record["prev"])
        ):
            raise ValueError(f"prev on line {position} must be null or 64 hex characters")
        if not isinstance(record["sig"], str) or not _HEX64.fullmatch(record["sig"]):
            raise ValueError(f"sig on line {position} must be 64 hex characters")
        if record["index"] != position:
            raise ValueError(f"receipt index on line {position} is not sequential")
        if record["prev"] != previous:
            raise ValueError(f"receipt chain on line {position} does not follow the previous signature")
        if not hmac.compare_digest(_signature(key, record, plan), record["sig"]):
            raise ValueError(f"receipt signature on line {position} does not verify")
        records.append(record)
        previous = record["sig"]
    if len(records) > MAX_EVENTS:
        raise ValueError(f"receipt file exceeds {MAX_EVENTS} events")
    return records


def read(path, plan):
    """Return verified receipt events, or an empty list when the file is missing."""
    key = _key_of(plan)
    try:
        fd = os.open(os.fspath(path), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise ValueError(f"receipt file cannot be opened: {exc}") from None
    try:
        info = os.fstat(fd)
        _check_file(info)
        if info.st_size > MAX_BYTES:
            raise ValueError(f"receipt file exceeds {MAX_BYTES} bytes")
        data = os.read(fd, MAX_BYTES + 1)
        if len(data) != info.st_size:
            raise ValueError("receipt changed during read")
        text = data.decode("utf-8")
    except OSError as exc:
        raise ValueError(f"receipt file cannot be read: {exc}") from None
    finally:
        os.close(fd)
    return _parse(text, key, plan)


def append(path, plan, passed, started, elapsed_s, tree, *, event=EVENT):
    """Sign and append one QA event; valid failures never raise."""
    key = _key_of(plan)
    _validate(passed, started, elapsed_s, tree)
    try:
        fd = os.open(
            os.fspath(path), os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600
        )
    except OSError as exc:
        raise ValueError(f"receipt file cannot be opened: {exc}") from None
    try:
        info = os.fstat(fd)
        _check_file(info)
        if info.st_size > MAX_BYTES:
            raise ValueError(f"receipt file exceeds {MAX_BYTES} bytes")
        data = os.read(fd, MAX_BYTES + 1)
        if len(data) != info.st_size:
            raise ValueError("receipt changed during read")
        text = data.decode("utf-8")
        records = _parse(text, key, plan)
        if len(records) >= MAX_EVENTS:
            raise ValueError(f"receipt file exceeds {MAX_EVENTS} events")
        if event != EVENT and not (event == FAST and plan.get("fast") and len(records) < MAX_EVENTS - 1):
            raise ValueError("unauthorized operation or final slot reserved for make qa")
        record = {
            "event": event,
            "passed": passed,
            "started": started,
            "elapsed_s": elapsed_s,
            "tree": tree,
            "index": len(records),
            "prev": records[-1]["sig"] if records else None,
        }
        record["sig"] = _signature(key, record, plan)
        line = (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        if len(text.encode("utf-8")) + len(line) > MAX_BYTES:
            raise ValueError(f"receipt file exceeds {MAX_BYTES} bytes")
        if os.write(fd, line) != len(line):
            raise ValueError("incomplete receipt write")
    finally:
        os.close(fd)

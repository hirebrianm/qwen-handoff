"""Numeric worker observations and host-side summaries of explicitly linked attempts."""

import json
import math
import os
import re
import tempfile
from pathlib import Path
from typing import Any, TypeGuard

import config
import runtime
import validation


def count(value: Any) -> TypeGuard[int]:
    return type(value) is int and value >= 0


def _counts(raw: Any) -> dict:
    """Keep candidate output separate unless the reasoning convention is known."""
    if not isinstance(raw, dict):
        return {}
    output, prompt, total = (raw.get(key) for key in ("output_tokens", "input_tokens", "total_tokens"))
    details = raw.get("output_tokens_details")
    nested = details.get("reasoning_tokens") if isinstance(details, dict) else None
    reasoning = raw.get("reasoning_tokens", nested)
    counts = {}
    # Native adapters can initialize both input and output to zero without any usage.
    if count(output) and (output or (count(prompt) and prompt and count(total) and total == prompt)):
        counts["output"] = output
    if not count(reasoning) or (nested is not None and nested != reasoning):
        return counts
    counts["reasoning"] = reasoning
    if count(output) and "output" in counts:
        # Responses details are inclusive. A separate count needs corroborating totals.
        if count(prompt) and count(total) and total:
            if nested is None and total == prompt + output + reasoning:
                output += reasoning
                counts["output"] = output
            elif total != prompt + output:
                return counts
        elif nested is None and reasoning:
            return counts
        if reasoning > output:
            counts.pop("reasoning")
        else:
            counts.update(matched_output=output, matched_reasoning=reasoning)
    return counts


def combine_usage(rows: list[dict]) -> dict:
    result: dict = {"partial": []}
    pairs = [
        row
        for row in rows
        if count(row.get("matched_output"))
        and count(row.get("matched_reasoning"))
        and row["matched_reasoning"] <= row["matched_output"]
    ]
    for field in ("output", "reasoning", "matched_output", "matched_reasoning"):
        source = pairs if field.startswith("matched_") else rows
        values = [row[field] for row in source if count(row.get(field))]
        if values:
            result[field] = sum(values)
            if len(values) != len(rows) or any(field in row.get("partial", []) for row in rows):
                result["partial"].append(field)
    return result


class Usage:
    """Prefer the native session result. Never add snapshots to a cumulative total."""

    def __init__(self) -> None:
        self.messages: dict[str, dict] = {}
        self.current: str | None = None
        self.result: dict | None = None

    def observe(self, msg: dict) -> None:
        kind = msg.get("type")
        if self.result is not None:
            return
        session = msg.get("session_id")
        if kind == "result":
            self.result = _counts(msg.get("usage"))
            return
        if kind == "assistant":
            message = msg.get("message")
        elif kind == "stream_event" and isinstance(msg.get("event"), dict):
            event = msg["event"]
            if not validation.same_origin(event, session, None):
                return
            if event.get("type") == "message_start":
                message = event.get("message")
                self.current = message.get("id") if isinstance(message, dict) else None
            elif event.get("type") == "message_delta":
                message = {"id": event.get("message_id", self.current), "usage": event.get("usage")}
            else:
                if event.get("type") == "message_stop":
                    self.current = None
                return
        else:
            return
        if isinstance(message, dict) and validation.same_origin(message, session, None):
            key = message.get("id")
            if isinstance(key, str) and key.strip() and (counts := _counts(message.get("usage"))):
                previous = self.messages.setdefault(key, {})
                previous.pop("matched_output", None)
                previous.pop("matched_reasoning", None)
                previous.update(counts)

    def snapshot(self) -> dict:
        subset = combine_usage(list(self.messages.values()))
        subset["partial"] = [key for key in subset if key != "partial"]
        if self.result is None:
            return dict(subset, source="stream" if self.messages else "no result usage")
        for key, value in self.result.items():
            subset[key] = value
            if key in subset["partial"]:
                subset["partial"].remove(key)
        return dict(subset, source="result" if self.result else "missing result counts")


def load(work: Path, name: str) -> tuple[dict, bytes | None]:
    """Use only the selected private work directory. Never discover a batch by recency."""
    if not re.fullmatch(r"development-[0-9a-f]{32}\.json", name):
        raise ValueError("invalid checkpoint name")
    runtime._private_dir(work, create=False)
    raw = config._read_file(work / name, "checkpoint")
    return (config._parse(raw, "checkpoint") if raw is not None else {}, raw)


def save(work: Path, name: str, record: dict, reviewed: bytes | None) -> bytes:
    """Caller holds locked_checkout across reconciliation and this compare-and-replace."""
    data = json.dumps(record, allow_nan=False, separators=(",", ":")).encode()
    if len(data) > config.MAX_FILE_BYTES:
        raise ValueError("checkpoint exceeds private file limit")
    if load(work, name)[1] != reviewed:
        raise ValueError("checkpoint changed since review")
    fd, path = tempfile.mkstemp(dir=work)
    temp = Path(path)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(work / name)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
    if load(work, name)[1] != data:
        raise ValueError("checkpoint verification failed")
    return data


def _attempts(folder: Path) -> list[dict]:
    """Use status only for a missing pass. A stale live snapshot cannot establish timing."""
    records: dict[tuple[int, int], dict] = {}
    runtime._private_dir(folder, create=False)
    if not folder.exists():
        return [{}]
    for path in [*folder.glob("pass-*-*.json"), folder / "status.json"]:
        try:
            raw = config._read_file(path, "attempt")
            if raw is None:
                continue
            row = config._parse(raw, "attempt")
        except ValueError:
            records.setdefault((0, 0), {})
            continue
        part, attempt = row.get("part"), row.get("attempt")
        if not (count(part) and part and count(attempt) and attempt):
            records.setdefault((0, 0), {})
            continue
        key = part, attempt
        if path.name == "status.json":
            if key in records:
                continue
            # Older runners could advance part before launch and carry a prior pass forward.
            if row.get("session") and any(
                row["session"] == old.get("session") and row.get("qwen_s") == old.get("qwen_s")
                for old in records.values()
            ):
                records.setdefault((0, 0), {})
                continue
            row["snapshot"] = True
        elif path.name != f"pass-{part}-{attempt}.json":
            raise ValueError("conflicting attempt identity")
        records[key] = row
    # Gaps need a marker, never synthetic elapsed time or a guessed launch.
    previous = (0, 0)
    for part, attempt in sorted(records):
        if (part, attempt) not in ((previous[0], previous[1] + 1), (previous[0] + 1, 1)):
            records.setdefault((0, 0), {})
            break
        previous = part, attempt
    return list(records.values()) or [{}]


def _seconds(value: Any) -> bool:
    return type(value) in (float, int) and value >= 0 and math.isfinite(value)


def totals(rows: list[dict], *, start=None, end=None) -> dict:
    """Summarize recorded evidence. Keep partial sums, suppress unsupported shares."""
    launches = [r for r in rows if r.get("launched") is True or r.get("session")]
    corrections = [r for r in launches if r.get("kind") == "correction"]
    timed = [r for r in rows if _seconds(r.get("qwen_s"))]
    seconds = math.fsum(r["qwen_s"] for r in timed)
    intervals = sorted(
        (r["qwen_started"], r["qwen_started"] + r["qwen_s"]) for r in timed if _seconds(r.get("qwen_started"))
    )
    complete = len(intervals) == len(rows) and all(
        a[1] <= b[0] for a, b in zip(intervals, intervals[1:], strict=False)
    )
    elapsed = end - start if _seconds(start) and _seconds(end) and end > start else None
    outside = share = None
    if elapsed and complete and seconds <= elapsed and all(start <= a <= b <= end for a, b in intervals):
        outside, share = elapsed - seconds, 100 * seconds / elapsed
    usage = combine_usage(
        [
            r["usage"] if isinstance(r.get("usage"), dict) else {}
            for r in rows
            if r.get("launched") is not False or r.get("snapshot")
        ]
    )
    denominator = usage.get("matched_output")
    if denominator:
        usage["think_pct"] = 100 * usage["matched_reasoning"] / denominator
    efforts = {r.get("requested_reasoning_effort", "Default") for r in launches}
    classified = all(r.get("kind") in ("initial", "correction", "recovery") for r in launches) and (
        len(launches) + sum(r.get("launched") is False and not r.get("snapshot") for r in rows) == len(rows)
    )
    requests = [r["tool_requests"] for r in launches if isinstance(r.get("tool_requests"), dict)]
    correction_times = [r["qwen_s"] for r in corrections if _seconds(r.get("qwen_s"))]
    correction_time = math.fsum(correction_times)
    return dict(
        effort="Mixed" if len(efforts) > 1 else next(iter(efforts), None),
        launches=len(launches),
        corrections=len(corrections),
        recoveries=sum(r.get("kind") == "recovery" for r in launches),
        partial_activity=not classified
        or len(requests) != len(launches)
        or any(r.get("snapshot") or r.get("outcome") == "interrupted" for r in rows),
        tool_requests=sum(sum(v for v in tools.values() if count(v)) for tools in requests)
        if requests or not rows
        else None,
        usage=usage,
        elapsed_s=elapsed,
        qwen_s=seconds if timed or not rows else None,
        timing_complete=complete,
        outside_s=outside,
        qwen_pct=share,
        correction_s=correction_time if correction_times or (classified and not corrections) else None,
        correction_pct=100 * correction_time / seconds if classified and complete and seconds else None,
    )


def report(work: Path, record: dict) -> dict:
    """Fold explicit host decisions and attempt references, without modifying either."""
    units = record["items"]
    items = {n: dict(unit=unit, state="unfinished") for n, unit in enumerate(units, 1) if unit is not None}
    grouped: dict[int, list] = {n: [] for n in (0, *items)}
    linked: set[str] = set()
    current = record["sessions"][-1]
    accepted_here = set()
    prior = set()
    all_rows: list[dict] = []
    for session in record["sessions"]:
        rows: list[dict] = []
        for name, number in session.get("runs", {}).items():
            if not re.fullmatch(r"batch-[a-z0-9_]+", name) or not count(number) or number not in grouped:
                raise ValueError("invalid runner reference")
            if name in linked:
                raise ValueError("runner already linked")
            linked.add(name)
            attempts = _attempts(work / "assignments" / name)
            if any(r.get("dir") and Path(r["dir"]).name != name for r in attempts):
                raise ValueError("conflicting runner identity")
            grouped[number].extend(attempts)
            rows.extend(attempts)
        all_rows.extend(rows)
        for number, state, *quality in session.get("decisions", []):
            if (
                not count(number)
                or number not in items
                or state not in ("accepted", "unfinished", "failed", "abandoned")
            ):
                raise ValueError("invalid item decision")
            item = items[number]
            item["state"] = state
            if state == "accepted":
                if session is current and number not in prior:
                    accepted_here.add(number)
                if session is not current:
                    prior.add(number)
                item["quality"] = quality[0] if quality else "unknown"
            else:
                accepted_here.discard(number)
                item.pop("quality", None)
    for number, item in items.items():
        item.update(totals(grouped[number]))
    accepted = [item["quality"] for item in items.values() if item["state"] == "accepted"]
    first = accepted.count("first") + accepted.count("unchanged")
    partial = record.get("partial", False) or len(items) != len(units)
    return dict(
        item=len(units),
        undertaken=len(items),
        done=len(accepted),
        partial=partial,
        accepted_here=len(accepted_here),
        first=first,
        first_pct=100 * first / len(accepted)
        if accepted and not partial and all(q in ("first", "unchanged", "defect", "repair") for q in accepted)
        else None,
        items=items,
        preparation=totals(grouped[0]),
        session=totals(rows, start=current.get("start"), end=current.get("end")),
        batch=totals(all_rows),
    )

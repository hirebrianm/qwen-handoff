"""Numeric worker observations and host-side summaries of explicitly linked attempts."""

import heapq
import json
import math
import os
import re
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, TypeGuard

import config
import runtime
import validation

LARGEST = 5  # Rank samples retained per pass, independent of model and output size.
KINDS = ("initial", "correction", "recovery")


def count(value: Any) -> TypeGuard[int]:
    return type(value) is int and value >= 0


def _counts(raw: Any) -> dict:
    """Keep candidate output separate unless the reasoning convention is known."""
    if not isinstance(raw, dict):
        return {}
    output, prompt, total = (raw.get(key) for key in ("output_tokens", "input_tokens", "total_tokens"))
    return token_counts(raw, output, prompt, total)


def token_counts(raw: dict, output, prompt, total) -> dict:
    """Validate the same thought representations and totals for both sources."""
    details = raw.get("output_tokens_details")
    nested = details.get("reasoning_tokens") if isinstance(details, dict) else None
    aliases = [raw[k] for k in ("reasoning_tokens", "thoughts_token_count", "thoughtsTokenCount") if k in raw]
    if nested is not None:
        aliases.append(nested)
    reasoning = aliases[0] if aliases else None
    counts = {}
    # Native adapters can initialize both input and output to zero without any usage.
    if (
        count(output)
        and output < 2**53
        and (output or (count(prompt) and prompt and count(total) and total == prompt))
    ):
        counts["output"] = output
    if not count(reasoning) or reasoning >= 2**53 or any(not count(n) or n != reasoning for n in aliases):
        return counts
    counts["reasoning"] = reasoning
    if (
        count(output)
        and output == 0
        and nested is None
        and reasoning
        and count(prompt)
        and count(total)
        and total == prompt + reasoning
    ):
        counts["output"] = 0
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
    if "reasoning" in result:
        # The client can estimate thoughts internally, even with detailed native records.
        result["reasoning_source"] = "native-reported"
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
        subset["partial"] = [key for key in subset if count(subset[key])]
        if self.result is None:
            return dict(subset, source="stream" if self.messages else "no result usage")
        for key, value in self.result.items():
            subset[key] = value
            if key in subset["partial"]:
                subset["partial"].remove(key)
        if "reasoning" in subset:
            subset["reasoning_source"] = "native-reported"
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


def _seconds(value: Any) -> TypeGuard[float]:
    if type(value) is int:
        return 0 <= value < 2**53
    return type(value) is float and value >= 0 and math.isfinite(value)


def reconcile(usage: dict, observed: dict) -> dict:
    """Supplement per field, replacing a matched pair only as a unit."""
    extra = observed.get("usage")
    if not isinstance(extra, dict) or not isinstance(extra.get("partial"), list):
        return usage
    result = dict(usage)
    partial = set(usage.get("partial", []))
    # Candidate-only results can exclude thoughts. Normalize only a complete,
    # corroborated population, leaving the original attempt usage intact.
    if (
        not observed.get("partial")
        and extra.get("matched_output") == extra.get("output")
        and count(extra.get("output"))
        and count(usage.get("output"))
        and observed.get("candidate_tokens") == usage["output"]
        and extra["output"] > usage["output"]
        and "matched_output" not in usage
        and not extra["partial"]
    ):
        result["output"] = extra["output"]
    for fields in (("output",), ("reasoning",), ("matched_output", "matched_reasoning")):
        key = fields[0]
        if not all(count(extra.get(k)) for k in fields):
            continue
        limited = observed.get("partial") or key in extra["partial"]
        if key in result and (key not in partial or limited and result[key] >= extra[key]):
            continue
        if key == "matched_output":
            pair = extra[key], extra["matched_reasoning"]
            totals = result.get("output", 0), result.get("reasoning", 0)
            if (not limited and pair != totals) or any(a > b for a, b in zip(pair, totals, strict=True)):
                continue
        for field in fields:
            result[field] = extra[field]
            if limited:
                partial.add(field)
            else:
                partial.discard(field)
    return dict(result, partial=sorted(partial))


COMPACTION_TRIGGERS = (
    "repetitive_tool_calls",
    "stalled_tool_calls",
    "token_limit",
    "image_overflow",
    "payload_overflow",
    "manual",
)


def compaction_detail(data):
    """Only scalar checkpoint measurements may enter a pass or its diagnostic report."""
    if not isinstance(data, dict) or data.get("trigger") not in COMPACTION_TRIGGERS:
        return None
    result = {"trigger": data["trigger"]}
    for key in ("timestamp_ms", "before", "after"):
        value = data.get(key)
        if not count(value) or not 0 < value < 2**53:
            return None
        result[key] = value
    for key in ("before_estimated", "after_estimated"):
        flag = data.get(key)
        if flag is not None and type(flag) is not bool:
            return None
        result[key] = flag
    return result


def _request_time(row, ms) -> tuple[int, float] | None:
    duration = row.get("qwen_s")
    if (
        count(ms)
        and ms < 2**53
        and _seconds(duration)
        and duration > 0
        and ms / 1000 <= duration
        and _seconds(row.get("qwen_started"))
        and not row.get("snapshot")
    ):
        return ms, duration
    return None


def _request_metrics(rows: list[dict], overlap: bool, worker_s: float | None) -> dict:
    """Use only classified outcomes and match each time share to the same workers."""
    result: dict = {}
    outcomes = ("request_successes", "request_failures", "request_interruptions")
    notices = ("retry_notices", "fallback_notices")
    classified = []
    partial = False
    timed = []
    timed_failures = 0
    coverage = []
    missing_times = []
    clean_workers = 0
    fields = ("measured_requests", "missing_usage", "auxiliary_measurements")
    restarts = []
    peaks = []
    waits = []
    compactions = []
    for row in rows:
        native = row.get("native")
        if not isinstance(native, dict):
            continue
        if all(count(native.get(k)) for k in notices):
            restarts.append(native)
        requests = native.get("inference_requests")
        if count(requests) and all(count(native.get(k)) for k in outcomes):
            resolved = sum(native[k] for k in outcomes)
            if 0 < resolved <= requests < 2**53:
                classified.append(native)
                partial |= resolved != requests or bool(native.get("outcomes_partial") or row.get("snapshot"))
                if (
                    all(count(native.get(k)) for k in fields)
                    and native["auxiliary_measurements"] <= native["measured_requests"]
                    and native["measured_requests"] + native["missing_usage"] <= native["request_successes"]
                ):
                    coverage.append(native)
                    missing_time = _request_time(row, native.get("missing_ms"))
                    if native["missing_usage"] and missing_time:
                        missing_times.append(missing_time[0])
                    elif missing_time and missing_time[0] == 0:
                        clean_workers += 1
                failure_time = _request_time(row, native.get("failed_ms"))
                if failure_time and (not failure_time[0] or native["request_failures"]):
                    timed.append(failure_time)
                    timed_failures += native["request_failures"]
        peak = native.get("peak_context")
        if count(peak) and 0 < peak < 2**53:
            peaks.append((peak, native.get("context_partial")))
        wait, responses = native.get("ttft_ms"), native.get("ttft_responses")
        if count(wait) and wait < 2**53 and count(responses) and 0 < responses < 2**53:
            waits.append((wait, responses, native.get("ttft_partial")))
        event = native.get("compactions")
        if (
            isinstance(event, dict)
            and all(
                count(event.get(k)) and event[k] < 2**53 for k in ("successes", "pairs", "before", "after")
            )
            and event["successes"] >= event["pairs"]
            and event["successes"]
            and bool(event["before"]) == bool(event["after"]) == bool(event["pairs"])
        ):
            compactions.append(event)

    if restarts:
        result.update({k: sum(n[k] for n in restarts) for k in notices})
        result["notices_partial"] = len(restarts) != len(rows) or any(
            n.get("notices_partial") for n in restarts
        )
    if classified:
        result.update({k: sum(n[k] for n in classified) for k in outcomes})
        partial |= len(classified) != len(rows)
        result["outcomes_partial"] = partial
        if coverage:
            result.update({k: sum(n[k] for n in coverage) for k in fields})
            auxiliary = [n for n in coverage if n["auxiliary_measurements"]]
            if auxiliary and all(count(n.get("auxiliary_tokens")) for n in auxiliary):
                result["auxiliary_tokens"] = sum(n["auxiliary_tokens"] for n in auxiliary)
            missing = [n for n in coverage if n["missing_usage"]]
            if missing and len(missing_times) == len(missing) and not overlap:
                result["missing_usage_s"] = sum(missing_times) / 1000
                # Use the report's full supervision time, including setup before a failed launch.
                if (
                    worker_s
                    and not partial
                    and clean_workers + len(missing) == len(rows)
                    and result["measured_requests"] + result["missing_usage"] == result["request_successes"]
                ):
                    result["missing_usage_pct"] = 100 * result["missing_usage_s"] / worker_s
            result["coverage_partial"] = (
                partial
                or len(coverage) != len(rows)
                or any(n.get("coverage_partial") for n in coverage)
                or result["measured_requests"] != result["request_successes"]
            )
            result.update(_distribution(coverage, result["coverage_partial"]))
        decided = result["request_successes"] + result["request_failures"]
        if decided:
            result["failure_pct"] = 100 * result["request_failures"] / decided
        # Timed clean workers cannot supply zero duration for failures elsewhere.
        if timed and not overlap and (timed_failures or not result["request_failures"]):
            seconds = sum(ms for ms, _ in timed) / 1000
            worker = math.fsum(duration for _, duration in timed)
            result["failure_time"] = dict(
                failures=timed_failures,
                seconds=seconds,
                worker_s=worker,
                pct=100 * seconds / worker,
                partial=partial or len(timed) != len(rows),
            )
    if peaks:
        result["peak_context"] = max(p[0] for p in peaks)
        result["context_partial"] = len(peaks) != len(rows) or any(p[1] for p in peaks)
    if waits:
        ms = sum(w[0] for w in waits)
        samples = sum(w[1] for w in waits)
        result["ttft"] = dict(
            mean_ms=ms / samples,
            responses=samples,
            partial=len(waits) != len(rows) or any(w[2] for w in waits),
        )
    if compactions:
        # Earlier records covered only automatic tool recoveries.
        summary: dict = {k: sum(c[k] for c in compactions) for k in ("successes", "pairs", "before", "after")}
        if all(count(c.get("manual", 0)) and c.get("manual", 0) <= c["successes"] for c in compactions):
            summary["manual"] = sum(c.get("manual", 0) for c in compactions)
            summary["automatic"] = summary["successes"] - summary["manual"]
        if summary["pairs"]:
            saved = summary["before"] - summary["after"]
            summary.update(
                reduction=saved,
                reduction_pct=100 * saved / summary["before"],
                estimated=any(c.get("estimated") is not False for c in compactions),
            )
        else:
            del summary["before"], summary["after"]
        if len(rows) == 1:
            details = compactions[0].get("checkpoints")
            if isinstance(details, list) and 0 < len(details) <= summary["successes"]:
                summary["checkpoints"] = [c for d in details if (c := compaction_detail(d))]
        result["compactions"] = dict(summary, partial=True)
    return result


def _distribution(coverage, partial):
    """Merge bounded ranks only with the native populations that supplied them."""
    ranked = []
    requests = tokens = pairs = equal = 0
    for native in coverage:
        size = native["measured_requests"] - native["auxiliary_measurements"]
        if not size:
            continue
        matched, same = native.get("positive_pairs"), native.get("equal_thoughts")
        if count(matched) and count(same) and same <= matched <= size:
            pairs += matched
            equal += same
        largest = native.get("largest_outputs")
        usage = native.get("usage")
        total = usage.get("output") if isinstance(usage, dict) else None
        # Every omitted response must fit below or tie the smallest retained rank.
        if not (
            isinstance(largest, list)
            and len(largest) == min(size, LARGEST)
            and all(count(n) for n in largest)
            and count(total)
            and 0 <= total - sum(largest) <= (size - len(largest)) * min(largest)
        ):
            partial = True
            continue
        ranked.extend(largest)
        partial |= bool(native.get("inference_partial"))
        requests += size
        tokens += total
    result: dict = {}
    if pairs:
        result.update(positive_pairs=pairs, equal_thoughts=equal)
    if ranked:
        top = heapq.nlargest(LARGEST, ranked)
        result["concentration"] = dict(
            largest=top,
            requests=requests,
            tokens=tokens,
            partial=partial,
            pct=100 * sum(top) / tokens if tokens else None,
        )
    return result


QA_COUNTS = "QA: {} passed, {} failed, {} interrupted"
_QA_PREFIX = re.compile(QA_COUNTS.replace("{}", r"([0-9]{1,15})") + r"(?:\.(?: |$)| \()")
_QA_GAPS = {"context", "command", "unmatched_tool", "unclear_result", "conflict"}


def _expenditure(groups):
    """Partition confirmed launches, using the same reconciled output as the report."""
    result = {}
    for label, group in groups.items():
        outputs = [v for _, v, _ in group if count(v)]
        timed = [r["qwen_s"] for r, _, _ in group if _seconds(r.get("qwen_s"))]
        result[label] = dict(
            launches=len(group),
            output=sum(outputs) if outputs else None,
            qwen_s=math.fsum(timed) if timed else None,
            time_partial=len(timed) != len(group) or any(r.get("snapshot") for r, _, _ in group),
            output_partial=len(outputs) != len(group) or any(partial for _, _, partial in group),
        )
    return result


def _performance(rows: list[dict]) -> dict:
    """Retain the populations behind each independent ratio, including partial results."""
    usage = []
    by_kind: dict[str, list] = {}
    by_effort: dict[str, list] = {}
    requests = []
    incomplete = False
    qa = []
    gaps: Counter[str] = Counter()
    qa_partial = False
    reported = []
    differences = 0
    outcomes = ("executed", "passed", "failed", "interrupted", "ambiguous")
    generation = []
    effective = []
    for row in rows:
        native = row["native"] if isinstance(row.get("native"), dict) else {}
        counts = reconcile(row["usage"] if isinstance(row.get("usage"), dict) else {}, native)
        usage.append(counts)
        if len(rows) > 1 and (row.get("launched") is True or row.get("session")):
            kind = row.get("kind")
            limited = (
                "output" in counts.get("partial", [])
                or native.get("coverage_partial")
                or row.get("snapshot")
                or row.get("outcome") == "interrupted"
            )
            entry = row, counts.get("output"), limited
            by_kind.setdefault(kind if kind in KINDS else "Unknown", []).append(entry)
            by_effort.setdefault(row.get("requested_reasoning_effort", "Default"), []).append(entry)
        if count(native.get("inference_requests")):
            requests.append(native["inference_requests"])
        incomplete |= bool(native.get("inference_partial"))
        checks = native.get("qa")
        observed = None
        if isinstance(checks, dict) and all(count(checks.get(k)) for k in outcomes):
            qa.append(checks)
            detail = native.get("qa_ambiguity")
            if (
                isinstance(detail, dict)
                and detail.keys() <= _QA_GAPS
                and all(count(n) and n > 0 for n in detail.values())
                and sum(detail.values()) == checks["ambiguous"]
            ):
                gaps.update(detail)
            counts_qa = checks["passed"], checks["failed"], checks["interrupted"]
            if (
                checks.get("partial")
                or checks["ambiguous"]
                or row.get("snapshot")
                or sum(counts_qa) != checks["executed"]
            ):
                qa_partial = True
            elif checks["executed"]:
                observed = counts_qa
        # Read only explicit per-attempt claims from sanitized structured reports.
        if (
            row.get("summary_source") == "qwen"
            and row.get("worker_status") in ("ready", "blocked")
            and not row.get("investigate")
            and isinstance(summary := row.get("summary"), str)
            and (match := _QA_PREFIX.match(summary))
        ):
            claim = tuple(map(int, match.groups()))
            reported.append(claim)
            # Compare paired attempts only. Totals can conceal offsetting discrepancies.
            if observed is not None and claim != observed:
                differences += 1

        tokens, ms = native.get("generation_tokens"), native.get("generation_ms")
        if count(tokens) and _seconds(ms) and ms > 0:
            generation.append((tokens, ms, native.get("partial") or native.get("generation_partial")))
        tokens, duration = counts.get("output"), row.get("qwen_s")
        if count(tokens) and _seconds(duration) and duration > 0:
            effective.append((tokens, duration, "output" in counts.get("partial", []) or row.get("snapshot")))

    combined = combine_usage(usage)
    if combined.get("matched_output"):
        combined["think_pct"] = 100 * combined["matched_reasoning"] / combined["matched_output"]
    result: dict = dict(
        usage=combined,
        inference_requests=sum(requests) if requests else None,
        inference_partial=incomplete or len(requests) != len(rows),
    )
    for key, groups in (("by_kind", by_kind), ("by_effort", by_effort)):
        if len(groups) > 1:
            result[key] = _expenditure(groups)
    for metric, pairs, scale in (("generation", generation, 1000), ("effective", effective, 1)):
        seconds = math.fsum(p[1] for p in pairs) / scale
        output = sum(p[0] for p in pairs)
        result[metric + "_tps"] = output / seconds if seconds else None
        if seconds:
            result[metric + "_coverage"] = dict(
                tokens=output,
                seconds=seconds,
                attempts=len(pairs),
                population=len(rows),
                partial=len(pairs) != len(rows) or any(p[2] for p in pairs),
            )
    if differences:
        result["qa_count_differences"] = differences
    if reported:
        passed, failed, interrupted = map(sum, zip(*reported, strict=True))
        result["reported_qa"] = dict(
            passed=passed,
            failed=failed,
            interrupted=interrupted,
            attempts=len(reported),
            partial=len(reported) != len(rows) or any(r.get("snapshot") for r in rows),
        )
    if qa:
        result["developer_qa"] = {key: sum(q[key] for q in qa) for key in outcomes}
        result["developer_qa"]["partial"] = len(qa) != len(rows) or qa_partial
        # Older attempts may have counts without reasons. Never imply full attribution.
        if gaps and sum(gaps.values()) == result["developer_qa"]["ambiguous"]:
            result["qa_ambiguity"] = dict(gaps)
    return result


def totals(rows: list[dict], *, start=None, end=None) -> dict:
    """Summarize recorded evidence. Keep partial sums, suppress unsupported shares."""
    launches = [r for r in rows if r.get("launched") is True or r.get("session")]
    corrections = [r for r in launches if r.get("kind") == "correction"]
    timed = [r for r in rows if _seconds(r.get("qwen_s"))]
    seconds = math.fsum(r["qwen_s"] for r in timed)
    intervals = sorted(
        (r["qwen_started"], r["qwen_started"] + r["qwen_s"]) for r in timed if _seconds(r.get("qwen_started"))
    )
    overlap = any(a[1] > b[0] for a, b in zip(intervals, intervals[1:], strict=False))
    complete = len(intervals) == len(rows) and not overlap and not any(r.get("snapshot") for r in rows)
    elapsed = end - start if _seconds(start) and _seconds(end) and end > start else None
    outside = share = None
    if elapsed and complete and seconds <= elapsed and all(start <= a <= b <= end for a, b in intervals):
        outside, share = elapsed - seconds, 100 * seconds / elapsed
    applicable = [r for r in rows if r.get("launched") is not False or r.get("snapshot")]
    efforts = {r.get("requested_reasoning_effort", "Default") for r in launches}
    classified = all(r.get("kind") in KINDS for r in launches) and (
        len(launches) + sum(r.get("launched") is False and not r.get("snapshot") for r in rows) == len(rows)
    )
    requests = [r["tool_requests"] for r in launches if isinstance(r.get("tool_requests"), dict)]
    correction_times = [r["qwen_s"] for r in corrections if _seconds(r.get("qwen_s"))]
    correction_time = math.fsum(correction_times)
    performance = _performance(applicable)
    groups = performance.get("by_kind", {})
    if classified and "correction" in groups and "recovery" in groups:
        # Reuse the reconciled populations. Failed launch setup still contributes to elapsed worker time.
        followups = groups["correction"], groups["recovery"]
        duration = math.fsum(g["qwen_s"] for g in followups) if complete else None
        outputs = [g["output"] for g in followups if g["output"] is not None]
        output = sum(outputs) if outputs else None
        total = performance["usage"].get("output")
        performance["followup"] = dict(
            qwen_s=duration,
            time_pct=100 * duration / seconds if duration is not None and seconds else None,
            output=output,
            output_pct=100 * output / total if output is not None and total else None,
            output_partial=any(g["output_partial"] for g in groups.values()),
        )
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
        **performance,
        **_request_metrics(applicable, overlap, seconds if complete else None),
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
    all_rows: list[dict] = []
    per_run: dict[str, list[dict]] = {}
    sessions: dict[str, dict] = {}
    seen = set()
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
            for i, row in enumerate(attempts):
                sid = row.get("session")
                if isinstance(sid, str) and sid:
                    start = row.get("qwen_started")
                    key = (sid, start if _seconds(start) else None)
                    if key in seen:
                        attempts[i] = {}  # Replays can also lack a native summary.
                        continue
                    seen.add(key)
                    previous = sessions.setdefault(sid, row)
                    if previous is not row:
                        # Distinct launches, ambiguous native owner.
                        previous.pop("native", None)
                        row.pop("native", None)
            per_run[name] = attempts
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
            if state == "accepted":
                if session is current and item["state"] != "accepted":
                    accepted_here.add(number)
                item["quality"] = quality[0] if quality else "unknown"
            else:
                accepted_here.discard(number)
                item.pop("quality", None)
            item["state"] = state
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
        attempts={
            name: {
                f"{row['part']}-{row['attempt']}": dict(
                    totals([row]),
                    edit=row["native"].get("edit") if isinstance(row.get("native"), dict) else None,
                )
                for row in attempts
                if "part" in row
            }
            for name, attempts in per_run.items()
        },
        preparation=totals(grouped[0]),
        session=totals(rows, start=current.get("start"), end=current.get("end")),
        batch=totals(all_rows),
    )

# Waiting in Codex Code Mode

Wait on one foreground worker at a time. Keep its execution session and
batch directory so STOP reaches the right worker. Use the longest practical
interruptible blocking wait the host supports. Continue the same session
after a yield. Where supported, handle routine yields and phase events in
the host without returning to the model. Avoid short polling loops, log
replays and extra checks just to report time.

Wake the host on a `permission` event, a blocker, STOP or a decision that
needs review. Forward access issues immediately. Keep routine phase events private.
Across yields, retain the current attempt's requested effort. Include
`Effort VALUE` after the item in every [live update](../SKILL.md#report-useful-progress)
when recorded, including while waiting. Use existing evidence only.
Never wake the model solely for a routine update. Handle
warnings promptly and surface issues that need action. Host limits can
affect timing. A runner cannot reopen a closed conversation.

## Schedule the next assignment

For an agreed plan, “continue development until” sets a dispatch target
unless the operator specifies a hard limit. State the interpretation.
Treat “stop by” as binding. Clarify ambiguous timing before relying on
permission to continue past a stated time. Follow the
[scheduling policy](../SKILL.md#schedule-assignments) even when the
total number of assignments is unknown.

Before dispatch, compare the scope and complexity with similar completed
assignments. Use durations already known from the session. Existing
`duration_s` values cover individual attempts, including supervisor checks.
Allow for differences in hardware, model, provider, inference speed, project
size and QA cost. With little history, choose a cohesive, independently
testable change and leave room for uncertainty. Reassess at the next
dispatch using what actually took time.

When a target applies, launch one assignment at a time. The runner processes
`--next` parts automatically, so keep independent work out of that queue.
At or after the target, start no new batch. Let the active assignment
finish implementation, formatting, full QA and bounded in-scope corrections
within its existing limits. Review the evidence and checkpoint. If more
work needs a fresh batch, record the gap and stop. Never claim validation
without evidence.

## Resolve and preserve the deadline

Each batch defaults to 14,400 seconds. Explicit `--limit` seconds replace
that default and override the client setting via `--max-wall-time`.
Keep any stricter native limit. Native retries, parts, checks and corrections all consume
that time. A new launch starts a new batch, so preserve the session cutoff.

Resolve the requested date and zone from operator context, including the
day after midnight. State the resolved target or deadline with date, zone and offset.
Clarify skipped or repeated hours. Use the host-side standard-library
[budget helper](../scripts/budget.py) in a persistent host calculation.
It needs system IANA zone data. A missing zone requires clarification or
a verified explicit UTC offset. Never guess an offset.

1. Call `resolve(local_datetime, zone)` with an explicit naive date and
   time. Supply fold 0 or 1 only after verifying the intended occurrence.
   Create `Budget.start(cutoff)` once for a hard deadline. Use
   `Budget.start(None)` if there is only a scheduling target or no cutoff.
   Keep that object across the session. It converts absolute instants to
   monotonic time. Never restart the clock for a correction.
2. Before each new launch call `limit(reserve=..., minimum=..., cap=...)`
   on that budget. Use `minimum` to decide whether the work fits, including
   discovery, edits, formatting, QA, checks and likely corrections.
   Reserve time for launch overhead, cleanup, review and checkpointing.
   Use `cap` only for an actual batch limit. Never turn an estimate or
   target into a timeout.
   Preserve any stricter authorized or native limit. Pass the
   returned positive seconds as `--limit`, omit it for None and skip the
   launch on TimeoutError. Account for the default batch limit even when
   the helper returns None. Leave room for any enabled repairs.
   The supervisor checks the same batch deadline before each worker launch.
   Quiet warnings never renew time.
3. STOP and cancellation override all budgets. At the hard deadline
   interrupt safely if still needed. Confirm process and lock cleanup,
   preserve edits and mark incomplete review or validation clearly.
   Record a durable owner-only checkpoint
   outside the project with actual time and zone, cutoff, branch, HEAD,
   checkout identity, scope, accepted items, unit, current item and attempt,
   unresolved edits, evidence paths, blockers and the next safe step.
   Send the [final engineering report](../SKILL.md#finish-the-session)
   even after an early stop if the host can still report.
4. Require explicit new authority before resuming. Recheck checkout,
   branch, HEAD, live processes, scope and evidence. Keep item numbers,
   invalidate stale QA and use a newly authorized cutoff. The helper's
   `resume` only constructs a fresh budget after host confirmation.
   It cannot grant permission, schedule a job or resume a worker.

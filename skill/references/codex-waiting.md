# Waiting in Codex Code Mode

Wait on one foreground worker at a time. Keep its execution session and
batch directory so STOP reaches the right worker. Use the longest practical
interruptible blocking wait the host supports. Continue the same session
after a yield. Where supported, handle routine yields and phase events in
the host without returning to the model. Avoid short polling loops, log
replays and extra checks just to report time.

Wake the host on a `permission` event, a blocker, STOP or a decision that
needs review. Forward access issues immediately. Keep routine phase events private. Follow the
[reporting guidance](../SKILL.md#report-useful-progress) for chat.
Never wake the model solely for a routine update. Handle
warnings promptly and surface issues that need action. Host limits can
affect timing. A runner cannot reopen a closed conversation.

## Resolve and preserve the deadline

Each batch defaults to 14,400 seconds. Explicit `--limit` seconds replace
that default and override the client setting via `--max-wall-time`.
Keep any stricter native limit. Native retries, parts, checks and corrections all consume
that time. A new launch starts a new batch, so preserve the session cutoff.

Resolve the requested date and zone with the user, including which day
after midnight. Confirm the resolved cutoff with date, zone and offset.
Clarify skipped or repeated hours. Use the host-side standard-library
[budget helper](../scripts/budget.py) in a persistent host calculation.
It needs system IANA zone data. A missing zone requires clarification or
a verified explicit UTC offset. Never guess an offset.

1. Call `resolve(local_datetime, zone)` with an explicit naive date and
   time. Supply fold 0 or 1 only after verifying the intended occurrence.
   Create `Budget.start(cutoff)` once or use None for no session cutoff. Keep
   that object across the session. It converts absolute instants to
   monotonic time. Never restart the clock for a correction.
2. Before each new launch call `limit(reserve=..., minimum=..., cap=...)`
   on that budget with realistic seconds based on validation, cleanup,
   independent review and checkpoint costs. Include all planned internal
   checks and corrections in the minimum. Keep any stricter cap. Pass the
   returned positive seconds as `--limit`, omit it for None and skip the
   launch on TimeoutError. Disable automatic repairs when time is tight.
   The supervisor checks the same batch deadline before each worker launch.
   Quiet warnings never renew time. Do useful authorized work that fits
   even when the total is unknown. Never pad the session.
3. STOP overrides all budgets. At cutoff interrupt safely if still needed,
   confirm process and lock cleanup, preserve edits and mark incomplete
   review or validation clearly. Record a durable owner-only checkpoint
   outside the project with actual time and zone, cutoff, branch, HEAD,
   checkout identity, scope, accepted items, unit, current item and attempt,
   unresolved edits, evidence paths, blockers and the next safe step.
4. Require explicit new authority before resuming. Recheck checkout,
   branch, HEAD, live processes, scope and evidence. Keep item numbers,
   invalidate stale QA and use a newly authorized cutoff. The helper's
   `resume` only constructs a fresh budget after host confirmation.
   It cannot grant permission, schedule a job or resume a worker.

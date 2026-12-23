# Waiting in Codex Code Mode

Wait on one foreground worker at a time. Stream its JSON lines. With
`--item`, phase changes emit `progress` events. Wait on the same execution
session after a yield. Return to chat for useful progress, warnings and
each item transition. Never enclose a whole backlog in one silent wait.

During a healthy long step, use blocking waits between updates. Avoid
repeated transcript reads. Keep the tool session identifier and current
batch directory so STOP reaches the correct worker. A runner event can
inform a chat message only while a host is actively handling it. No
background service can reopen a closed conversation.

## Resolve and preserve the deadline

Resolve the requested date and zone with the user, including which day
after midnight. Confirm the resolved cutoff with date, zone and offset.
Clarify skipped or repeated hours. Use the host-side standard-library
[budget helper](../scripts/budget.py) in a persistent host calculation.
It needs system IANA zone data. A missing zone requires clarification or
a verified explicit UTC offset. Never guess an offset.

1. Call `resolve(local_datetime, zone)` with an explicit naive date and
   time. Supply fold 0 or 1 only after verifying the intended occurrence.
   Create `Budget.start(cutoff)` once or use None for no deadline. Keep
   that object across the session. It converts absolute instants to
   monotonic time. Never restart the clock for a retry.
2. Before each new launch call `limit(reserve=..., minimum=..., cap=...)`
   on that budget with realistic seconds based on validation, cleanup,
   independent review and checkpoint costs. Include all planned internal
   checks and corrections in the minimum. Keep any stricter cap. Pass the
   returned positive seconds as `--limit`, omit it for None and skip the
   launch on TimeoutError. Disable automatic repairs when time is tight.
   The supervisor checks the same batch deadline before every retry.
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

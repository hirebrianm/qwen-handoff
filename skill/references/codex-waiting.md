# Waiting in Codex Code Mode

In Codex Code Mode, keep the wait loop within one tool call. Adapt the command and required permission
fields to the actual batch. Use a long yield for both exec and wait. A host time cap can still return
early.

```js
// @exec: {"yield_time_ms": 9000000}
let r = await tools.exec_command({
  cmd: "python3 -I -B /path/to/skill/scripts/run.py /path/to/task --model MODEL_ID --final-check 'make qa'",
  yield_time_ms: 30000, max_output_tokens: 500
})
while (r.session_id) {
  if (r.output.trim()) { text(r.output); await yield_control() }
  r = await tools.write_stdin({session_id:r.session_id, chars:"", yield_time_ms:60000, max_output_tokens:500})
}
text([r.exit_code, r.output])
```

Continue a yielded cell with `functions.wait` and a long yield. Do not relaunch, request transcripts,
or make periodic model calls for normal progress. This relies on a live Codex turn. No hook,
background service or chat notification can be assumed to reopen a closed turn.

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

# Waiting in Codex Code Mode

Use the longest practical interruptible blocking wait on one foreground
worker. Retain its execution session, batch directory for STOP and requested
effort. Where supported, let the host absorb routine yields and phase events.
If the host returns early, continue the same session silently. Never relaunch
or inspect status just because a wait yielded. Never use a host timeout,
a shorter idle threshold or a discretionary stop to pace work.

Return promptly on completion, warnings, decisions, STOP or user questions.
Relay permission issues and blockers immediately. Use the
[full live header](../SKILL.md#report-useful-progress) with recorded effort.
Never shorten waits or wake the model for updates or metrics. A runner
cannot reopen a closed conversation.

## Assess worker health

Elapsed time can prompt a check at an existing decision point. Start with
the warning or last useful event. Consult private `status.json` only if it
adds evidence. A health assessment alone needs no chat update.

- A process can exist while hung. Ongoing inference can produce a stream
  without converging. Use phase, `idle_s`, `elapsed_s` and per-attempt
  `tool_requests` as context. Counts cannot show what was learned,
  whether edits succeeded or whether QA ran.
  Snapshots show changes at operation boundaries. Treat live files as provisional.
- Continue when evidence shows a narrowing cause, a new reproduction,
  relevant edits or advancing verification. Investigation can progress before
  any edit. Protect active editing, QA and structured completion from premature
  interruption. Time, throughput, tokens, request counts or lack of edits
  alone never justify a discretionary stop.
- Intervene promptly on unsafe activity, confirmed hangs or failures,
  material drift or demonstrated repetition without progress. For example,
  distinguish testing a new hypothesis from repeating a disproved approach.
  Apply [stop and review safeguards](../SKILL.md#review-or-correct) before
  redirecting work. Never infer native retry state. STOP, cancellation,
  refusal, deadlines, inactivity and repetition safeguards remain binding
  even during QA. A silent tool can reach the idle limit while still working.

If a decision depends on retained work, use the smallest authorized read-only
check. Avoid polling, repeated diffs, token surveillance and transcript
inspection. If evidence is inconclusive and no concrete risk requires action,
resume the blocking wait within existing limits.

## Schedule the next assignment

For an agreed plan, “continue development until” sets a dispatch target
unless the operator specifies a hard limit. State the interpretation.
Treat “stop by” as binding. Clarify ambiguous timing before relying on
permission to continue past a stated time. Follow the
[scheduling policy](../SKILL.md#schedule-assignments) even when the
total number of assignments is unknown.

Estimate scope from complexity and comparable work when available.
Attempt `duration_s` includes supervisor checks. Allow for model and
context size, provider latency, hardware, concurrent workloads and QA cost.
Use known conditions without probing resources. With little history choose
cohesive, independently testable scope. Adjust planning at the next dispatch
using actual experience. Check fit against binding limits only. Narrow scope
within authority or defer work that cannot credibly fit. Never rush or
reduce required verification.

When a target applies, launch one assignment at a time. The runner processes
`--next` parts automatically, so keep independent work out of that queue.
At or after the target, start no new batch. Let the active assignment
finish implementation, formatting, full QA and bounded in-scope corrections
within its existing limits. Review the evidence and checkpoint. If more
work needs a fresh batch, record the gap and stop. Never claim validation
without evidence.

## Resolve and preserve the deadline

The four-hour (14,400-second) supervisor default bounds unattended activity
without overriding native settings. Explicit `--limit` replaces it and sends
remaining whole seconds via `--max-wall-time` at each worker launch,
overriding the client's setting. Preserve stricter native and authorized
limits. Preflight, native retries, parts, checks and automatic repairs share
one batch deadline. Activity and warnings never renew it.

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
2. Immediately before **each new batch** call
   `limit(reserve=..., minimum=..., cap=...)` on the same budget.

   - `minimum` is a launch threshold. Budget execution for discovery, edits,
     formatting, regression tests, full developer QA, separate structured
     completion and required checks.
   - `reserve` covers proportionate time outside execution for launch overhead,
     cleanup, independent acceptance, authorized Git work, reporting and
     established obligations. Reassess what remains. Count each cost once.
     Avoid withholding time for speculative failures.
   - If the owner imposed neither a hard deadline nor a batch maximum,
     omit `cap`. The helper returns `None` even with a reserve. Omit `--limit`
     and check fit against existing limits. Never allocate time slices.
   - Otherwise cap only at the owner's batch maximum, any stricter native
     limit and the four-hour safeguard unless a longer batch is expressly
     authorized. A hard cutoff gives remaining whole seconds less reserve,
     subject to that cap. Without a cutoff the helper returns the cap itself.
     Pass positive seconds as `--limit`. Skip launch on `TimeoutError`.

   For example, 58 minutes left less ten reserved gives 2,880 seconds.
   A five-minute correction with 25 minutes available after reserve gets
   1,500 seconds absent tighter limits. Move on immediately if it finishes early.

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

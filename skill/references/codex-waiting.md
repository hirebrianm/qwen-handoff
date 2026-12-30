# Waiting in Codex Code Mode

Use the longest practical interruptible blocking wait on one foreground
worker. Retain its execution session, batch directory for STOP and requested
effort. Where supported, let the host absorb routine yields and phase events.
On a routine yield continue the same session silently. Never relaunch
or inspect status just because a wait yielded. Never use a host timeout,
a shorter idle threshold or a discretionary stop to pace work.

Return promptly on completion, warnings, decisions, owner pauses, STOP or questions.
Relay permission issues and blockers immediately. Use the
[full live header](../SKILL.md#report-useful-progress) with recorded effort.
Never shorten waits or wake the model for updates or metrics. A runner
cannot reopen a closed conversation.

## Assess worker health

Elapsed time can prompt a check at an existing decision point. Start with
the warning or last useful event. Consult private `status.json` only if it
adds evidence. A health assessment alone needs no chat update.

- A large checkout can spend time listing paths and hashing before launch
  or review. Reuse prior observations when applicable. Let the scan finish
  within its limits. An incomplete scan needs reconciliation before relying
  on it. Avoid exclusions or new per-project requirements to force a pass.
- During silent inference the runner inspects native evidence at the warning,
  midpoint and before an idle stop (normally 10, 20 and 30 minutes).
  Relay material decisions. Output or one success missing usage per silence
  can extend activity from completion. Pending requests and
  retries do not extend activity. No credit changes the batch deadline.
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
- Intervene promptly on unsafe activity, confirmed operational failure,
  hangs, material drift or demonstrated repetition without progress.
  Leave ordinary in-scope test failures to the developer. For example,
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
   Record actual stop time and zone, cutoff, scope, accepted items, current
   attempt, blockers and next safe step privately. For unfinished work use the
   [assignment checkpoint](#assignment-checkpoint).
   Preserve separate [acceptance updates](../SKILL.md#report-assignment-outcomes)
   for completed items. Send the [final engineering report](../SKILL.md#finish-the-session)
   even after an early stop if the host can still report.
4. Require explicit new authority before resuming. Recheck checkout,
   branch, HEAD, live processes, scope and evidence. Preserve item identity and plan,
   invalidate stale QA and use a newly authorized cutoff. The helper's
   `resume` only constructs a fresh budget after host confirmation.
   It cannot grant permission, schedule a job or resume a worker.

## Assignment checkpoint

Codex maintains one private Markdown file per [qualifying item](../SKILL.md#delegate-one-behavior).
It guides decisions. It never establishes authorization, verification or acceptance.
Only one authorized supervisor writes. Establish handover before switching conversations.
Keep discoveries privately during a batch. Save between batches at preparation,
consequential findings, review, correction, interruption, recovery, resumption,
reopening and final acceptance when something changed. If starting late,
link relevant earlier attempts from the index and restore original acceptance
cases before dispatch. Never delay STOP or alerts.

### Keep only what changes decisions

- Identity and state. Record the filename, checkout identity, branch, baseline
  and current HEAD, retained changes, item, unit, requested effort and reasons for changes.
- Durable requirements and exclusions. Keep verified architecture, reproductions,
  defects, failed approaches and findings that constrain the remaining work.
- Cumulative checklist. For each consequential case keep expected behavior,
  environment or mode, disposition and evidence reference or limitation.
  Preserve named controls, regression coverage and blind spots even after a fix.
- Decision and next action. Link relevant batches and attempts, including repairs
  and reopened work. Distinguish unresolved requirements from new authorized scope.
  For material rework note demonstrated defects or missed requirements,
  ambiguous briefs, new scope, refinements, unrelated verification failures,
  interruptions or uncertainty. Link repeated failures and changed hypotheses.
  Report causes only for material rework, intervention or owner decisions.

Replace obsolete detail. Exclude secrets, transcripts, prompt copies and duplicate
statistics. Keep records private for reopening until owner-authorized cleanup.
Never give Qwen the record or its path.

### Find and update safely

Use isolated Python (`-I -B`) with only the trusted absolute installed `scripts`
directory added to `sys.path`. Import `checkout`, `config` and `runtime` there.
Use the same authorized profile and storage as the runner.

1. Get `identity, (head, branch) = checkout.observe(root)`. For a selected
   profile use `profile = config.load_profile(name)`, require an exact match
   with `profile["identity"]` and use its merged `artifact_root` if present.
   Otherwise use `None` for the default base. Resolve
   `runtime.work_directory(identity, artifact_root, create=False)`.
   Require durable private storage outside checkouts, Git, installations and
   temporary roots. Never redirect silently.
2. Directly there, alongside `assignments/`, use `item-N-UUID.md` with the
   positive item number and a fresh `uuid.uuid4().hex` once per logical item.
   Carry its exact basename and storage location in private handovers. Validate
   the basename before joining paths. If unknown, check only authorized
   `item-N-*.md` candidates here. Check for an existing match before creation.
   Match identity, unit, baseline and scope, never number or recency alone.
   Read with `config._read_file(path, "checkpoint")`. Retain the SHA-256 of
   the exact bytes reviewed. Reconcile with live branch, HEAD, edits, permissions
   and relevant batch evidence since the save before continuing. If storage
   moved, use only authorized prior references. Never search unrelated history.
3. With no worker active and cleanup confirmed, hold
   `with checkout.locked_checkout(root, identity):` across the entire update.
   Recheck profile, work directory (`create=True` only for creation), branch,
   HEAD, retained work and matching candidates. Repeat the private read.
   Require the reviewed digest, or absence and no existing match for first
   creation. On contention or discrepancy stop and reconcile. Never retry
   a stale write.
4. Under that lock write concise UTF-8 (at most 64 KiB) to a same-directory
   `tempfile.mkstemp` file (0600 in private 0700 storage). Flush, `os.fsync`,
   close, then `os.replace` the destination. Verify bytes and refresh the digest.
   Clean up only your unpromoted temporary file. Release before launching.

The lock coordinates cooperating writers only during the transaction. If a
record is unexpectedly missing, stale, ambiguous or contradictory, reconcile
against the checkout and original evidence with the active supervisor before
writing or dispatching. Never recreate blindly. If storage or permission fails,
report the gap, retain references and next steps in authorized private session
context and defer unsafe continuation. Never bypass restrictions.

## Development batch accounting

A development batch is the agreed work across supervision sessions. Each
runner batch is one invocation, possibly with several parts or repairs.
Use [accounting.py](../scripts/accounting.py) in the same isolated host
as the [checkpoint procedure](#find-and-update-safely). Keep one small
index in the verified work directory. It holds item identity, review
decisions and references. Leave measurements in the original attempts
and detailed requirements in qualifying item notes.

1. For new work choose `name = f"development-{uuid.uuid4().hex}.json"`
   once. Preserve this exact name, work directory, checkout, scope, branch
   and baseline in private handovers. Use `started = time.time()` captured
   before preflight for `record = {"items": [], "sessions": [{"start": started}]}`.
   On explicit resume use
   `record, reviewed = accounting.load(work, name)`. Verify identity,
   authority, last state and intervening work before appending a session.
   Use one session per actual supervision interval. Reuse it across
   yields, compaction and repeated reconciliation. Never select by recency.
2. Append a unit to `items` once when starting a deliverable. Its one-based
   position is permanent within this index. Supply it with `--item` and the
   unit with `--unit`. Link each invocation once by exact directory basename
   in the launching session's `runs` dictionary. Map supporting work to 0.
   Retain the active directory from progress or status. After interruption
   reconcile any outstanding launch with its exact private evidence.
   Never assume no work occurred because an update was missed.
3. Append only changed review decisions in order. For example, after an
   infrastructure interruption and a verified unchanged recovery the
   index might contain the following sessions.

   ```json
   {
     "items": ["pagination"],
     "sessions": [
       {"start": 1000, "end": 1300, "runs": {"batch-abc12345": 1}},
       {"start": 7000, "end": 7300, "runs": {"batch-def12345": 1},
        "decisions": [[1, "accepted", "unchanged"]]}
     ]
   }
   ```

   An item starts unfinished. Record `[1, "unfinished"]` to reopen, or use
   `failed` or `abandoned` for actual dispositions. For acceptance apply
   [first-pass rules](../SKILL.md#session-performance) to the full history.
   Use `first`, `unchanged`, `defect`, `repair` or `unknown`. Preserve earlier
   decisions. Record `end` in Unix seconds at [final sign-off](../SKILL.md#finish-the-session)
   after applicable verification and repository reconciliation. A missing
   boundary stays unknown. Keep allowance and commit evidence session-local.
4. Use `accounting.report(work, record)` to reconcile before saving and
   reporting. Check the linked item, unit, timing and review evidence.
   Resolve contradictory or duplicate references. Between launches, under
   the same checkout lock and rechecks as item notes, call
   `reviewed = accounting.save(work, name, record, reviewed)` with the
   original reviewed bytes (`None` only for verified creation). Save at
   dispatch, review and handover boundaries when changed. Never hold the
   lock through dispatch. No worker reads or writes the index.

Reuse the report within a review. `item` gives the highest assigned number,
`done` the currently accepted count and `accepted_here` distinct items
that entered acceptance this session and remain accepted, including after
explicit reopening. Repeated decisions do not increase these counts.
For assignment outcomes use `attempts[run]["part-attempt"]` (for example
`"1-2"`) and `items[number]`. Use the relevant number during follow-ups. The host delivers the
[briefing](../SKILL.md#report-useful-progress) and each
[acceptance update](../SKILL.md#report-assignment-outcomes) from verified
state. Counts cannot establish message delivery.
`items`, `preparation` and `batch` are cumulative. `session` covers the
last interval. Flag `partial_activity`, incomplete timing, material gaps
and partial usage. Status can recover an otherwise missing attempt. Never
add it to the corresponding pass or infer a duration from a live status.

Read `generation_tps`, `effective_tps` and their respective `_coverage`
fields, `inference_requests`, `inference_partial` and `usage` directly.
Use `request_successes`, `request_failures`,
`request_interruptions` and `failure_pct` with `outcomes_partial`.
`failure_time` gives timed failures, seconds, matched `worker_s`, pct
and partial status. Flag any untimed failures.
Check coverage independently for `peak_context`, `ttft`, `retry_notices`,
`fallback_notices` and `compactions`. Use `measured_requests` (including
`auxiliary_measurements`), `missing_usage`, `missing_usage_s` and
`coverage_partial`. Never add `auxiliary_tokens` to client output.
Checkpoint timestamps supply no start or cost.
Compare `developer_qa` (direct Make QA and ambiguous observations) with
`reported_qa` (explicit per-attempt summary counts) and the approved plan.
Apply the [attempt evidence rules](../SKILL.md#optional-attempt-evidence)
to edit candidates and gaps. No tool observation establishes final-file
verification or acceptance.

For legacy work preserve the original Markdown, mappings and reports.
Link only established runs and decisions. Use `null` for unknown earlier
positions and `"partial": true` for incomplete history. Retain known
subtotals and label gaps, including unlinked activity. With no reliable
index reconstruct only from authorized evidence. Do not infer acceptance
from numbers, commits or worker outcomes. If a checkpoint is unavailable,
report the gap and preserve the known state privately. Optional metrics
never gate work. Resolve any uncertainty affecting safe continuation first.

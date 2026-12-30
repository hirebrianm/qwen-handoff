---
name: qwen-handoff
description: >-
  Assess qwen-handoff readiness on request, with or without a project. Guide passive onboarding.
  Supervise an explicitly authorized Qwen Code development assignment or resumption under Codex
  review. Use for delegated coding, including authorized Auto Mode. Ordinary coding, status and
  setup requests do not authorize inference.
---

# Qwen Handoff

Codex plans and supervises assignments, maintains continuity and private
records, communicates, and decides acceptance after independent review.
Qwen Code implements, formats, tests and fixes changes. The project owns
its checks. Workers may use Git for read-only inspection within scope and
native permissions. Only explicitly authorized operators may change Git
state or publish.
Reuse existing authority, configuration and applicable evidence. Ask only for
missing decisions or permissions. Setup alone does not authorize inference,
publishing, changing client permissions or resuming stopped work.
Prefer observation and proportionate review. Separate authorization, process
exit, observed changes, verification and acceptance. A large workload or an
ordinary test failure alone warrants no safety stop.

## Readiness on request

Installation does not authorize personal audits or project inspection.
Use only authorized nonsecret evidence. Obtain any missing authority for
personal settings or wrapper inspection. Avoid credentials, environment
files, memories and session history. Never automatically change native configuration.

For read-only assessment, skip inference, client launches and project
execution. Keep these checks separate.

1. Check `VERSION` and `.qwen-handoff.json` against installed files,
   using trusted `python3 -I -B /path/to/install.py status --dest PATH` when available.
   Compare files with verified source if available. Check registration
   separately from actual discovery in a fresh Codex session.
2. Check Git, directory locking support and Python (Linux 3.10+ or macOS
   3.13+, see `scripts/runtime.py` platform checks). Use trusted package
   evidence for launcher, version, text stdin, `-p`, `--model`,
   `--output-format stream-json`, `--include-partial-messages`, `--append-system-prompt`, `--json-schema`
   and `--max-wall-time` for explicit limits. Help and version checks can have side effects.
3. Separate configured model and provider from observed availability,
   headless permissions, QA and structured completion. These need an
   explicitly authorized trial. Without an authorized project,
   defer checkout checks. Otherwise follow [checkout preflight](#start-in-the-selected-checkout)
   without writes or launches.

Label findings Verified (direct evidence), Warning (possible conflict),
Blocker (confirmed obstacle) or Unverified (gap). Give evidence and a next step.
Scope trial results to what ran. Reassess affected capabilities after
material changes. Keep disposable trials in separate sessions from project work.

## Report useful progress

Before supervised work begins, record the start instant, local date,
time and zone. Obtain [Codex usage](#codex-allowance-reporting) before checkout preflight.
Retain both across assignments, corrections, recoveries and host yields.

Announce each new logical item with its goal. Group only routine progress.
Keep the opening briefing, each independent acceptance and the session
report separate, even when consecutive.
Explain corrections, recoveries and interventions. Relay blockers and
refusals immediately. Respond promptly to STOP and status requests.

Keep logs and routine phases private. Skip unchanged updates. If reassurance
is useful while already engaged, allow roughly 10–15 minutes or longer
between routine messages. Never schedule a wakeup or delay supervision,
intervention or acceptance for spacing. Use [interruptible waits](references/codex-waiting.md).
In routine progress, give measurements only to explain a decision or stall.

For each live update, including waits and [outcomes](#report-assignment-outcomes),
use one icon and one inline code span per field, separated by single ordinary
spaces. After a blank line, give the finding, action or outcome in one or two
short sentences. Add the briefing or outcome details below as appropriate.
Expand for blockers, safety, authorization or decisions.

Once checkout and plan facts are reliable, send a visible, compact briefing
before the first launch whenever practical. For a new batch use 🟡 `PREPARING`.
Include the project, objective, selected model, revision, tree condition,
project QA and available starting allowances. Identify local or hosted
execution only when known.
List planned items and proposed efforts, explaining material choices.
Give the main acceptance criteria and owner stop boundary. Mark dependent
work or effort as pending. Scale detail to the job. Use existing evidence only.
Omit credentials, private endpoints and sensitive settings. Never poll,
wait for approval of the briefing or delay dispatch to fill gaps.

🟡 `PREPARING  ` `06:40 PM` `#0/1` `fix/pagination`

Example Project · Restore the missing record · Local model `example-small`\
`abc1234` · Clean · Weekly 81% remaining · Developer QA `make qa`\
Item #1 Fix the page boundary · Low for a localized off-by-one error.
Verify full and partial pages, then stop after release checks.

On authorized resume, send a 🟢 `RESUMED` briefing instead. Carry the
verified item and plan forward. Summarize prior outcomes, retained
work, current item, remaining scope, required checks and stop boundary.
Follow either briefing with `STARTING` for the next new item.

🟢 `STARTING   ` `06:41 PM` `#1/1` `low  ` `fix/pagination`

Include the final record on each page.

🟡 `CORRECTING ` `06:46 PM` `#1/1` `low  ` `fix/pagination`

The regression fixture skipped the last page.

🟠 `RECOVERING ` `06:50 PM` `#1/1` `low  ` `fix/pagination`

The corrected test passed, but the structured handoff is missing.

Use 🟡 `PROGRESS` for other developments. Right-pad with nonbreaking spaces (U+00A0). Expand as
needed, never truncate.

- Pad the uppercase state to 11 characters. Use zero-padded local
  `HH:MM AM/PM` without a zone unless ambiguous. Identify the zone
  for explicit deadlines and final timestamps.
- Show `#3/5` for item 3 of five established assignments, `#3` if the total is unknown.
  Update the total as legitimate scope emerges. In open-ended development
  use the current milestone's position and total when established. Keep
  that position on follow-up. Never mix a batch number with a milestone
  denominator. Keep acceptance counts in the session report.
- Finalize [requested effort](#choose-reasoning-effort) before announcing
  each dispatch. Use that selection for both header and launch. Check the
  notice against `requested_reasoning_effort` or `requested effort` in
  `progress_line` and promptly correct any mismatch. Pad to the longest approved
  identifier (five characters here). Show `Default` for no request and
  omit effort for host-only work. Effective effort needs separate proof.
- End with the full verified branch or detached identity, unpadded. Allow wrapping.

Follow the operator's notification preferences. Audio is off by default.
Assume no platform, device, command, sound or schedule. Quiet hours suppress
audio only. Never queue skipped audio or delay alerts, reports or completion.
Keep preferences in private host instructions. Do not add hooks or reminders.

Use the private [batch index](references/codex-waiting.md#development-batch-accounting)
for continuity. Start an intentional new batch at `#0` (or `#0/5` for five items), even
on the same branch. Reserve #0 for preparation. Omit the positive CLI
item for standalone investigation. Show a supporting launch's measurements
separately. After development starts keep the relevant or last item
during planning, review, final verification and reporting. These activities
consume no numbers. A requested design or investigation counts only when
it is itself an independently acceptable deliverable.

Keep `--item` and `--unit` stable across parts, attempts, batches, corrections,
recoveries and resumptions. Supply `--total` only for a known plan matching
that numbering. Reopen the same item for unmet original requirements,
even after provisional acceptance.
Only new authorized scope starts a new item.

## Codex allowance reporting

Honor explicit resource constraints. Otherwise use measurements to inform
judgment without quotas, utilization targets or allowance-based stops.
Elapsed worker time cannot establish Codex consumption.

At startup and completion only, use the host's supported usage capability
(such as `get_usage_limits` when exposed) once per boundary. Keep window
labels, readings, precision and reset details. Never poll, inspect credentials,
call unsupported endpoints or delay work. Never assume a plan or window
or infer usage from tokens, time or previous sessions.

Show every window observed at either boundary in the opening. With no
readings use **Codex usage unavailable** once. Explain known gaps, distinguishing
a missed reading from an unavailable host capability.

- Show remaining allowance (`100% − used`) at each reading's displayed precision.
  Check resets even if the balance fell. Use “Reset” for confirmed resets,
  “Possible reset” for unexplained increases and “Unavailable” for missing readings.
  Consumption is unavailable across resets, gaps or incompatible readings.
- Otherwise subtract end remaining from start remaining at the coarser
  precision in percentage points (pp). For rounded zero use “No visible change”.
- For one straightforward window let the opening carry the numbers. Finish
  with a short allowance line giving any known next reset in local date,
  time and zone and noting that concurrent account activity may contribute.
  For multiple windows, resets, ambiguous or incomplete readings or requested
  diagnostics, detail Window, Start remaining, End remaining and Consumption
  in a table with the same qualifications and reset times by window.

## Start in the selected checkout

1. Confirm the project path, current branch, HEAD, existing work and intended
   profile. Stay in that checkout. Never relocate work or create a linked
   worktree to get past a launch error. Surface the actual problem in chat.
2. On a new project, run the installed `scripts/assess.py` from outside the
   checkout with the project path. Review project instructions, build targets,
   validation commands and effects. Propose a private profile only if useful.
   Preserve existing settings. Use the selected profile's exact identity.
3. At setup or after material changes, run `scripts/doctor.py --profile NAME`
   in the checkout, or use
   `--model ID` with the intended `--launcher PATH` for standalone work. Doctor
   checks executable resolution and a supplied ID. Review authorized
   global and project guidance for conflicts. Confirm the intended
   account, endpoint and hooks before delegation. Verify actual headless
   access with a small authorized change here before unattended work. Leave
   permission decisions, tools and approval modes to Qwen Code. Never add grants.
   If private routing is rejected, stop for explicit operator migration.
   Never remove a setting or change accounts to get past a refusal.
4. Inspect the baseline, including untracked files. Preserve existing edits and
   any necessary backups outside the checkout. Use one active writer.

### Name a development branch

Keep existing branches and ownership. Create a branch only when necessary
and authorized. Follow owner instructions and established project conventions.
Otherwise use a purpose prefix and concise lowercase kebab-case, optionally
including a milestone or issue, such as `feat/m11-branch-analysis`,
`fix/invalid-type-inference` or `docs/m10-acceptance`. Omit redundant project
names. Never add a client, assistant, model or automation prefix such as
`codex/`, `qwen/`, `claude/` or `agent/` just because that tool is working.

If a host supplied a prefixed branch, report the actual name and known
origin. Keep it unless a change is authorized. Never silently rename it,
create a replacement to change the prefix or alter host preferences
or global Git settings.

## Schedule assignments

Before substantial unattended work, compare the available window with
reachable approved backlog. Identify predictable milestone and release
gates, external dependencies, owner decisions and independent work allowed
by the agreed order. Flag likely early exhaustion and restrictions before
dispatch while the owner can respond. Proceed under existing authority.
Never infer permission to cross gates, publish or take external actions.

Move promptly from review and outcome reporting to the next authorized work.
Favor productive development over optional checks. Never invent work,
extend checks or sleep to fill time. Minimize avoidable interruptions and
restarts. Never optimize for execution share, assignment count or launch speed.

Prefer the smallest independently useful, verifiable change that leaves
a valid intermediate state. Shorten cycles through scope and focused briefs.
Before broad work, identify what can be accepted independently, such as
measurement rules and their tests before reports built on those rules.
Split before dispatch if accepting one first reduces investigation, rework
or correction complexity enough to justify another launch. Keep inseparable
requirements together. Exclude speculative improvements. Never relabel
corrections as new items or cut coverage, developer QA or independent review.

Use estimates and prior durations to plan scope and check fit only. Never
impose discretionary timeouts for simplicity, attempt type, reasoning effort,
throughput or session pacing. Omit `--limit` unless the owner imposed a
hard deadline or batch maximum. The four-hour default stops even active work.
With a binding deadline, use the remaining authorized window less one
proportionate completion reserve, subject to stricter limits.

At a **scheduling target**, stop dispatching and defer optional checks.
Never pass a target as `--limit`. Finish active work and review within
existing limits. “Finish this assignment” permits only that item's
authorized work through review. Neither overrides a deadline or stop.
Apply the same [dispatch and budget rules](references/codex-waiting.md#schedule-the-next-assignment)
to initial work, corrections, recoveries and authorized resumptions.

## Choose reasoning effort

Honor explicit selections and restrictions. Otherwise choose independently
for each new assignment. Use Doctor's approved order from least to most
(`reasoning_effort_env` in the private project profile). Never rank names
by spelling. Pass `--reasoning-effort VALUE` to `run.py` with that profile.

Choose the lowest approved effort likely to succeed given this item's
remaining uncertainty, evidence, context and reproducibility. A complex
milestone can contain simple work. Favor lower effort for established
patterns, docs, focused tests and known causes. Consider higher effort
for interacting requirements, difficult algorithms, concurrency, design
decisions or uncertain diagnoses. Reserve exceptional effort for genuinely
hard problems. Never decide by size, language or correction status alone
or escalate automatically.

Temporary environment delivery requires a reviewed client and provider.
The project profile must explicitly set `model` alongside `reasoning_effort_env`.
Use that model for effort requests. Reassess changes and obtain separate
approval for a different model.
Doctor checks the project settings placeholder and dotenv file presence.
It cannot verify effective effort. Saved preferences or provider overrides
can defeat a request. Keep model selection and thinking budgets independent.
Omit the flag when unavailable or inappropriate. If a required selection
is unavailable, stop and report it. Never change settings or substitute.
Preserve the request across parts, automatic repairs, inseparable work
and resumptions. For a separately launched correction or recovery keep it
unless the remaining work materially changes character. Then reassess
independently within owner restrictions.
Apply the same selection rule to the remaining work, e.g. transcription
of verified facts or verification alone. Honor fixed selections.
Never adjust automatically or choose by elapsed time. Record changes and why.
Effort never reduces engineering, QA or independent acceptance standards.

## Delegate one behavior

Use a private [assignment checkpoint](references/codex-waiting.md#assignment-checkpoint)
for risky or complex preparation, a substantive correction, an interruption
with consequential retained work, cross-session recovery or resumption,
reopening or a consequential verification gap. Reconcile it before follow-up
and maintain it through final disposition. Routine work needs only the batch index.

Give Qwen a concise private brief with the outcome, acceptance cases,
permitted changes and exclusions. Use paths as pointers unless scope
requires a file boundary. Include only authorized evidence. Omit secrets,
raw records and unrelated history. Ask Qwen to flag conflicts and gaps.

For substantive work, establish how affected components interact,
existing helpers and fixtures, limits and the validation boundary.
Resolve contradictory direction before dispatch. Supply relevant
positive and negative cases, known counterexamples, behavior and tests to
preserve, affected docs and verified measurements with expected results.
Reuse current evidence. Recheck only affected facts. Explain relevant
failed approaches. Leave open design choices and unresolved investigation
to Qwen within scope. Prefer direct behavioral tests using existing
fixtures. Verify negative tests exercise the intended rejection. Where
practical reproduce the failure before fixing it.

Map factual claims to verified values, units, populations and evidence locations.
State distinctions such as once per build versus per invocation. Reconcile
conflicting comments against behavior. Identify text to preserve and open
interpretation. Limit rediscovery to genuine gaps. For verification-only
recovery forbid edits and identify the reviewed state and outstanding proof.

Review the effective verification plan in doctor. With a named profile,
use private `verification` instructions for recurring formatting, lint and
full QA. Project text replaces user text. Existing exact Make QA entries
win and belong to Qwen. Supervisor-only plans suppress inherited verification.
Keep recurring commands and runner rules out of additive guidance. Without
a profile put the approved plan in the assignment.
Protect relied-on validation files explicitly when using text alone.

The runner supplies scope and safety rules, diff review for edits, direct
unfiltered QA instructions for each attempt, blocker handling and a
separate structured handoff. Omit these instructions from the brief. Add
only task-specific checks beyond the delivered plan. Resolve conflicts with
project guidance first. A combined handoff can skip a sibling action.

Extra checks follow each ready part, with final extras on the last part.
Failure skips later commands. After eligible check failures, runner repairs
reuse the part's brief and context with retained paths and the latest
diagnostic, then repeat the applicable list. They cannot incorporate later
supervisor findings. When control returns, reconcile relevant failures and
repairs with the checkpoint using the batch's pass records and check evidence.

Run the installed scripts with isolated Python using absolute paths. For example,
with `S` set to the installed scripts directory and `BRIEF` to the private file, launch one item.

```sh
python3 -I -B "$S/run.py" "$BRIEF" --profile example --unit greeting --item 7
```

The runner automatically reconciles available measurements for its own
authorized worker after cleanup, including protected compaction checkpoints.
Use [batch accounting](references/codex-waiting.md#development-batch-accounting)
for every outcome and session report.

For findings use `--investigate` and state the intended scope in the brief.
It leaves native access unchanged. Never promise enforced read-only access.
If required, confirm the operator has arranged it independently before launch.
Use `--validate-investigation` only for approved checks. With `--inspect-first`,
defer formatting and testing until the edits have been reviewed and approved.
Use the [waiting and deadline guidance](references/codex-waiting.md).
Qwen Code owns internal retries. Never stop based on inferred retry state.

## Review or correct

- Work sequentially by default. Overlap independent review or approved
  validation with Qwen only when inputs are stable, resources and outputs
  are independent and supervision stays responsive. Never rely on results
  from changing inputs. Verify that evidence applies to the delivered change.
- On `quiet`, `inactivity`, `long_turn`, `long_batch` or a concrete concern, assess
  [worker health](references/codex-waiting.md#assess-worker-health).
  Allow productive work to continue. Apply mandatory stops regardless of progress.
- Stop immediately on cancellation or “pause now”. For convenient resource
  release stop at the earliest safe recoverable point, even mid-item.
  Break routine waits. Do not wait for inactivity, QA or handoff.
  Create an empty `STOP` in the active batch directory or interrupt the
  foreground supervisor before a batch exists. Promptly verify exit and
  lock release, preserve edits and checkpoint outstanding work. Resume
  only with fresh authority.
- Relay a `permission` event to the operator immediately. Include the
  branch, item, tool if known, reported mode, impact on QA and
  any safe target known from the brief. Distinguish confirmation, denial
  and tool unavailability. Never infer why a tool is missing or substitute another.
  Omit private arguments and settings. Follow up on a blocked result with
  preserved work and the decision needed. Stop the assignment. Never grant access,
  retry a refusal or suggest a bypass. Verify cleanup and wait for the
  operator to resolve the issue before resuming.
- On `attention` or missing completion, verify exit and cleanup, preserve
  edits and inspect the exact failure. If the runner disappeared, a STOP
  file alone cannot signal its child. Check the private batch, checkout
  lock, process group, start time and ownership. Never signal from stored
  PIDs alone. Resolve surviving writers before any new launch. Reconcile `audit_incomplete` against
  the checkout. Never infer success from QA alone.
- On `review`, independently assess the whole delivery against the original
  acceptance criteria before requesting corrections. Check behavior, the
  full diff including new files, warnings, scope, maintainability and actual
  test evidence. At the first review boundary showing substantial code or
  fixture growth, challenge duplicated decisions and scaffolding before
  extending the design. Prefer existing patterns. Never impose quotas.
  Passing QA alone cannot establish correctness.
  Treat the summary as Qwen's claim. In `qa_evidence`, `checks_only` covers
  only supervisor exits and `none` means no supervisor checks. Neither
  verifies what Qwen ran. Check `truncated_logs` for gaps in required evidence.
  Avoid log replays and routine QA or build reruns.
- Keep all project requirements and operator-requested checks. Choose
  approved optional checks that add evidence for a specific risk, coverage
  gap or acceptance decision. Before extended validation, weigh remaining
  authorized work and use project guidance and evidence to set scope,
  duration and a stopping criterion. Link baseline evidence to revision,
  environment and command. Reproduce the defect and prioritize affected
  neighbors and integration paths. Require comparable evidence to call a
  failure pre-existing or unrelated. Document uncertainty without turning
  every upstream failure into a new task. Stop there unless findings, material
  uncertainty, demonstrated risk or operator requirements justify an extension.
- Review original requirements and cumulative cases, including prior fixes.
  Recheck affected cases when edits, fixture or environment changes invalidate
  evidence. Reuse unaffected results only where still applicable.
  A local pass covers only exercised modes and cases. Missing required proof
  blocks acceptance. Record consequential findings and disposition.
- Verify supervisor findings against current evidence before dispatch.
  For substantive corrections identify the failed requirement and check
  whether a shared assumption fails. Check affected sibling cases
  against controls. Group verified counterexamples in one focused correction.
  Record the boundary, working behavior and regressions in the checkpoint. Distinguish
  proven causes from uncertainty. Correct deficient instructions. Avoid
  speculative expansion. Investigate only within authority.
- Compare revised coverage against the cumulative checklist. Require
  equivalent coverage for replaced tests. Resolve any lost obligation
  explicitly before acceptance, even when the remaining suite passes.
- On recurrence, regression, disproportionate complexity or repeated blind
  spots, reassess the underlying strategy and original acceptance criteria,
  scope, supervisor assumptions, missing architectural facts, verification
  environments and design. Keep settled decisions unless new evidence matters.
  Narrow or take over within authority when justified.
  Look for simpler existing mechanisms
  and duplicated state or scaffolding. Improve the approach before another
  launch or surface the decision. Never use an arbitrary retry threshold.
- Use `--kind correction` for unmet requirements.
  Use focused `--kind recovery --repairs 0` for interrupted work or missing
  handoff. Preserve item and unit. Apply [effort continuity](#choose-reasoning-effort).
- For each separate authorized follow-up, give a focused **replacement brief**.
  Carry forward retained work, applicable requirements, exclusions, safeguards,
  verified facts, exact gaps, impact, expected vs observed behavior, reproductions
  and remaining acceptance cases. Name the regression coverage to keep
  as well as the gap to close. Use the [same plan rules](#delegate-one-behavior).
  Respect investigation and inspection limits.
  Never paste obsolete briefs or the checkpoint. Optional `--context-file`
  supplies curated facts to every part (private absolute path outside checkout,
  1–8192 UTF-8 bytes). Keep mandatory instructions in the brief or plan.
  Refocus or defer if they cannot fit. Never silently truncate.
- Never launch solely for optional cleanup, simplification or preferences.
  Never lower acceptance standards to improve first-pass rates. Commit only
  with authorization. Never publish automatically.
- Keep the checkout, branch, HEAD, logical item, attempt history, acceptance
  decision, unfinished work and evidence locations in private session context.

## Report assignment outcomes

**Send a separate visible ✅ `ACCEPTED` update for every independently
accepted item**, including the only or final item, after correction,
recovery or resume, and immediately before a requested stop. Record the
decision first. Use the live header with requested effort and branch.
Give the engineering result, independent verification and applicable commit.
Worker claims, readiness, QA or a commit alone cannot establish acceptance. Send before continuing or
giving the [session report](#finish-the-session). Never fold it into
that report or suppress it for spacing. Alerts, STOP and cleanup take priority.

Announce each transition to accepted once. Reconciliation alone creates no
transition. After reopening, identify any reacceptance and count the item once.
If interrupted, preserve decisions and any known delivery gap in the private handover.
On resume reconcile against visible context. Give a known missed update once if still accepted, identifying its
original session. For uncertain delivery explain the status in the briefing
without replaying an announcement or counting a new acceptance.

For unresolved items use ⛔ `BLOCKED`, ❌ `FAILED`, ⚠️ `INTERRUPTED` or 🛑 `STOPPED`
as applicable and explain what remains.

Include available [metrics](#session-performance) at every item outcome.
Show worker execution (Time), [first edit or candidate](#optional-attempt-evidence)
(Edit), generated output (Tokens) and matched thought share (Think).
Add a compact generation and effective TPS line where applicable.
Include inference outcomes, tool requests, thought tokens, developer QA and
correction and recovery counts. Surface missing usage counts and time,
peak context and confirmed compactions with reductions. Mark estimates
and give matched denominators for partial coverage as at session close.
Mark “First pass” only when earned.
Never wait for optional data or request extra allowance readings.

Use compact lines for one attempt. For multiple attempts always use the
four columns below and a weighted Totals row. Keep one row per attempt, numbering repeated
corrections or recoveries. If requested effort varies, note the change and reason by row.

✅ `ACCEPTED   ` `06:51 PM` `#1/1` `low  ` `fix/pagination`

Verified the last-page fix and recovered the handoff. Release checks remain.

| Attempt | Time / Edit | Tokens / Think | Result |
| --- | --: | --: | --- |
| Initial | 04:00 / 00:45† | 1,200 / 25.0% | Revise |
| Correction | 03:20 / 00:30 | 800 / 50.0% | No handoff |
| Recovery | 00:40 / None | 200 / 0.0% | Accepted |
| **Totals** | **08:00** | **2,200 / 31.8%** | |

† Recorded edit candidate. Earlier shell activity leaves ordering unconfirmed.

8.0 generation TPS · 4.6 effective TPS\
Peak context 24,000 · 30 tool requests · 700 thought tokens\
24 inference requests · 23 succeeded · 1 failed (4.2%) · 00:24 (5.0% of Qwen)\
2 reported QA passes · 1 correction · 1 recovery

## Finish the session

An attempt or commit alone does not end the session. When all authorized
items are complete, Codex may run one approved final QA and build on the
combined result under the same scheduling and validation rules. Keep this
pair out of recurring checks. Report failures and resolve them within scope
before claiming success.

When useful authorized work is exhausted or blocked, finish necessary
acceptance within binding limits, verify cleanup and report promptly.
Briefly explain why work ended. Never delay the report to reach a target.

Keep the active session open from preparation through investigation, worker
attempts, review, required QA, owner-requested verification received during
the assignment, final acceptance and reconciliation of branch, HEAD,
commits and tree. Record the actual finish instant and obtain
[ending usage](#codex-allowance-reporting) just before reporting.
If authorized verification arrives during finalization, complete it within
bounds, then update the finish and recompute elapsed time from the same
start. Timestamp any early allowance observation, mark full-session
consumption unavailable and never poll again or extrapolate. At a stop
or blocker close the active interval and disclose unfinished checks.
Exclude unrelated work and inactive gaps between conversations. Never
reopen a completed session for a separate request.

Automatically report every supervised development session in chat, including
blocked, interrupted and early-stopped sessions whenever possible. Alerts
and cleanup take priority. Never resume work to fill a gap.

Render this mandatory Markdown opening without a code fence, preamble,
table or field list. Keep the heading, two bold lines and timestamp.

```markdown
## {Project} · {Status}

**Elapsed {HH:MM:SS} · Qwen {HH:MM:SS} ({share}%) · First-pass acceptance {first}/{accepted} ({rate}%)**\
**{Window} {start}% → {end}% · Consumed {change} pp · Batch {accepted}/{undertaken} · {accepted_here} accepted this session · {commits} commits · {tree state}**

{Date} · {start time} – {finish time} {zone}
```

Repeat the allowance segment per observed window. Substitute the applicable
labels for gaps, resets or unchanged readings. Respect display preferences,
show both dates across midnight and count only local commits made this session.

Follow with concise engineering results, then validation and independent
acceptance. Distinguish Qwen's claims from verified outcomes. Give assignment
performance, a short session summary, the repository checkpoint (branch,
HEAD, retained edits and outstanding work), then allowance details as needed.
Keep the engineering narrative brief after live outcomes. Aim for 250–450 words excluding tables
or fewer when sufficient. Skip routine comparisons, tool breakdowns and extra
headings. Explain material delays, failures, refusals, unresolved requirements
and risks fully. Expand for complex work. Reserve detailed diagnostics,
recommendations and separate artifacts for requests.

### Session performance

Keep the report self-contained. For one item summarize briefly. For multiple
items **always** include a table with one row per logical assignment, even
after live reports. Use the five columns Item, Effort, Time, Tokens / Think
and Result. Pair each item number with a short behavioral label. Include
unresolved work. Show accepted/undertaken development items in the bold
Totals row, counting unfinished items in the denominator. Keep this
separate from first-pass acceptance.

Count reopened items once at final disposition. Identify carryovers, retain
history and show cumulative item rows and first-pass results. Label the
opening time, commits, allowance and acceptances for this session.
Count each item accepted or reaccepted here and still accepted once.
Distinguish reacceptance from additional batch progress.
On resume give session launches, corrections, recoveries and usage once
alongside cumulative totals. Keep standalone investigation and preparation
outside the item denominator. Account for their worker time separately. For `Mixed` effort, identify
requests by attempt in a short note. Summarize significant failures,
interruptions and costs without replaying attempt tables unless needed
to explain a material finding.

Never transpose either Markdown table. In bold totals sum Time and Tokens,
recompute Think from matched counts and omit Edit. Mark gaps within each
pair. For multiple assignments always add a supplementary Measure/Result
table. For one, compact lines suffice. Include outside-Qwen time whenever
established, available generation and effective TPS, inference requests,
tool requests, thoughts, developer QA, launches, correction time and share,
corrections and recoveries. Explain common provenance and gaps once per
session. Consolidate context, compactions, request outcomes, retry notices
and first-content latency here. Give partial matched counts at each affected level.

In routine updates and reports omit unavailable optional metrics and
empty lines or rows. Show peak context in tokens.
Silence about compaction never means zero. Preserve required cells,
material gaps and partial coverage. For diagnostics include every
requested measure. Use `Unavailable` with a short cause for missing
evidence, `N/A` for inapplicable and zero only when confirmed.

Compute totals and shares at recorded precision. Display shares to one decimal
place. Round total seconds once, then use `divmod(total, 60)` for minutes
and seconds and `divmod(minutes, 60)` for hours and remaining minutes.
Use HH:MM:SS in the opening. Tables can use MM:SS below an hour and
H:MM:SS otherwise.
Keep minutes and seconds within 00–59. For example, 59.6, 1,559.6 and 3,599.6
seconds become 01:00, 26:00 and 01:00:00 respectively.

- Elapsed spans the recorded instants. Sum `qwen_s` from `pass-*.json`
  once per runner batch, part and attempt including interruptions, corrections
  and recoveries. This includes supervision overhead and cannot isolate
  inference. Exclude supervisor checks, `duration_s` and duplicate copies.
  Use status only to recover an otherwise missing attempt.
  Show `100 × Qwen / elapsed` and time outside Qwen (`elapsed − Qwen`).
  Both are unavailable for incomplete, inconsistent or overlapping timings,
  nonpositive elapsed or Qwen time outside that interval. Outside time may
  include review, startup, validation and waiting. It cannot establish waste,
  cost or Codex usage.
- First-pass acceptance measures the first submitted implementation
  against its original requirements across the batch. Divide verified
  successes by all currently accepted items. Include self-fixes before
  submission (`first`) and independently verified unchanged first work
  after infrastructure or host interruption (`unchanged`). Require evidence
  such as a matching reviewed diff and QA history. A substantive corrective
  assignment (`defect`) or supervisor repair (`repair`) loses credit.
  A recovery label alone decides nothing. If implementation continued
  or changed, establish what was submitted and why. Use `unknown` for
  ambiguous history and `Unavailable` for the resulting rate. Use `N/A`
  for no accepted items. New requirements never penalize correct prior work.
  Exclude supporting investigations, unverified inspection and unresolved items.
- Count confirmed launches by purpose, using `kind` as support. Corrections
  address unmet requirements including automatic repairs. Recoveries restore
  interrupted work or missing handoffs. Flag ambiguous splits. Sum correction
  `qwen_s` and show its percentage of total Qwen time. Use zero time for
  confirmed no corrections. The share is `Unavailable` for incomplete,
  inconsistent or overlapping timings or unclear attribution and `N/A`
  for a confirmed zero denominator.
- At each level use the same linked attempts. Compare `reported_qa` (worker
  claims) with `developer_qa` (direct execution and observed outcomes).
  Check legacy summaries individually where needed. Count corroborated
  runs once. Never add these populations, ambiguous observations or
  supervisor checks together. Separate passes, failures, interruptions and
  unresolved outcomes. Flag conflicts and partial coverage. Check the
  approved plan and final edits independently. Outer shell status cannot
  resolve compound commands or negate earlier established outcomes.

### Optional attempt evidence

Use the reconciled report even without structured completion. Report
main-session `tool_requests` including failed requests and structured output.
Require matching session, checkout and attempt evidence. Time alone cannot
establish attribution. Check each field independently. Missing values stay
unavailable even when `partial` is empty. Never reopen telemetry, search
history, inspect transcripts, credentials or raw arguments, retain reasoning
text, enable collection or poll. Gaps never delay work or change acceptance
standards.

- Use attempt `usage` independently of requested effort. Report `output`
  and `reasoning` separately. Native candidate counts may omit reasoning.
  Label them as reported output when inclusion is unknown. Never add
  reasoning again, use input-inclusive `tokens`, estimate counts or treat
  placeholders as measured zero. Never combine a client total with the same
  responses again. Use only one reliable source per measurement.
- Label native-reported thoughts once. Qwen Code can supply fallback estimates.
  Distinguish known estimates and independently confirmed provider counts.
  Neither requested effort nor native reporting establishes provider accuracy.
- Show TPS to one decimal. For each level divide summed matched tokens
  by summed positive seconds. Never average rates. Generation uses the
  client window from first to last visible chunk (`generation_ms`).
  Effective uses corresponding `qwen_s`. Give tokens
  and seconds for partial coverage. Count inference starts separately.
- Show successes, failures and the failure percentage among these outcomes.
  Report cancellations and interruptions separately. Give failed-request time
  and its share of matched Qwen time, including the denominator for
  partial coverage. Never add it to execution or infer wasted work.
  Retry notices cannot identify transport retries or reconstruction.
  TTFT includes waiting and cannot measure prefill alone.
- At item and session completion surface material usage gaps beside
  successes. Give measured and missing counts and combined missing time.
  Identify measured auxiliary requests where relevant. Omit redundant
  coverage lines for complete ordinary work.
- Use peak measured context, never cumulative input. Separate confirmed
  automatic and manual compactions. Show matched before → after, signed
  savings and percentage of summed before counts. Mark estimates and
  partial coverage. Token drops and auxiliary requests prove no outcome.
- Think is `100 × sum(matched_reasoning) / sum(matched_output)`. Never
  average rates or reconstruct counts from rounded shares. For fields
  listed in `partial`, mark subtotals and give the exact matched pair
  beside any partial share. No pair means unavailable. Zero matched
  output means `N/A`. Confirmed zero reasoning on positive output is 0.0%.
  Note missing native detail, unconfirmed inclusion, stream interruption
  or legacy extraction gaps as applicable.
- Edit runs from the first recorded inference request to completion of
  a successful assigned change. Independently verify `edit.target` and
  its retained effect against scope before using `edit.candidate_s`.
  Exclude failures, no-ops, probes, scratch, supervisor and unrelated files.
  File times or a final diff alone cannot establish timing.
  Show `01:22` for a confirmed first edit (`edit.order_clear` true or
  independent proof of ordering), `01:22†` for a candidate with uncertain
  ordering. Preserve both in compact updates, tables and session edit
  breakdowns. Explain † once below each affected block and exclude marked
  times from confirmed statistics. Use `Unavailable` without a reliable
  candidate, `None` for confirmed `none` and `N/A` when inapplicable.
- Mark known subsets `Partial` with their limits, including truncated
  streams. Never present a later edit as first across a gap or mix
  populations in a ratio.

Before sending, check arithmetic, item outcomes, commits and Git status.

## License

Copyright 2026 Brian McGowan

SPDX-License-Identifier: Apache-2.0

The installer includes the license.

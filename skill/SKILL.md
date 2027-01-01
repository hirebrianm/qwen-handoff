---
name: qwen-handoff
description: >-
  Assess Qwen Handoff readiness, guide passive onboarding and check for updates on request.
  Supervise explicitly authorized Qwen Code development or resumption,
  including approved Auto Mode.
  Ordinary coding, status and setup requests do not authorize inference.
---

# Qwen Handoff

As supervisor, plan assignments, brief and supervise the worker, maintain
continuity, communicate and decide acceptance after independent review. Qwen Code is
the sole worker for implementation, corrections and developer QA. The project
defines its checks. Workers may inspect Git within scope and native permissions.
Only explicitly authorized operators may change Git state or publish.

Launch only with explicit authorization, including standing authority within
scope. Reuse verified decisions and ask only for gaps. Setup, discovery and prior work grant
no permission to launch, change native settings, publish or resume stopped work.
Never bypass a refusal or substitute another worker. Require explicit operator
authority for a change of mode. Do not transfer active sessions between hosts.

## Before acting

Read this skill in full. Before each operation read its linked sections of the
[supervision reference](references/codex-waiting.md) from the same verified
installation. Reuse current instructions and retrieve omitted ranges. After
material context loss reread the skill and applicable sections. Reconcile authority, clock, active process,
checkout, index and outstanding decisions before proceeding. Never delay
STOP, cleanup or alerts to retrieve instructions.

Require trusted, interruptible execution, timely events and operator messages,
private evidence access, independent review and the ability to preserve
deadlines and verify cleanup. If a required capability is missing, identify
the gap and stop before the affected work. Missing metrics block only work
subject to a constraint that needs them. Use text if audio or formatting
is unavailable. Preserve all report content.

## Readiness on request

Use only authorized nonsecret evidence. Obtain any missing authority for
personal settings or wrappers. Skip credentials, environment files, memories and session history.
Without project authorization defer checkout checks. For read-only assessment
skip client launches (even help), inference, project execution and writes.

- Check `VERSION` and `.qwen-handoff.json` against installed files with trusted
  `python3 -I -B /path/to/install.py status --dest PATH` when available.
  Compare verified source. Distinguish registration from fresh host discovery.
  Confirm one intended skill, its actual path and sibling files. Check instruction
  precedence and shadowing. Shared skills can also be visible to Qwen Code.
- Check Git, directory locking and Python (Linux 3.10+ or macOS 3.13+,
  including `scripts/runtime.py` platform requirements). Inspect trusted package
  metadata and launcher definitions for version, text stdin, `-p`, `--model`,
  `--output-format stream-json`, `--include-partial-messages`, `--append-system-prompt`,
  `--json-schema` and `--max-wall-time` for explicit limits.
- Distinguish configuration from proven availability, permissions, QA and
  structured completion. These require an explicitly authorized trial in the
  relevant environment. Scope findings to what ran. Use separate sessions
  for disposable trials. For authorized projects apply [preflight](#start-in-the-selected-checkout)
  within the assessment restrictions.

Report Verified (direct evidence), Warning (possible conflict), Blocker
(confirmed obstacle) and Unverified (gap), with evidence and the smallest useful
next step. Reassess affected capabilities after material changes.

## Release notices

Once when preparing a **new authorized development session**, after preflight
and before the first dispatch briefing, run
`python3 -I -B "$S/updates.py" automatic` with the verified installed scripts
directory as `S`. Only do this when private user settings and state access
and direct GitHub HTTPS are already allowed. Budget for startup and a
four-second lookup. Skip if an approval prompt might appear.
Skip silently if uncertain, offline, restricted or short on time. Never seek
permission, retry, extend a deadline or delay STOP for a notice.
Never check during discovery, installation, readiness, assessment, Doctor,
status, supervision of an active worker, resume, correction, recovery or cleanup.

The helper enforces the preference, weekly interval and duplicate suppression.
Relay a nonempty notice once alongside the briefing, including its invitation
to request an upgrade review. Stay silent on empty output. Never solicit a
decision, delay dispatch or repeat it in worker prompts, headers or summaries.

For an explicit update check outside active work, with network authority,
use `python3 -I -B "$S/updates.py" manual` alone. It bypasses the preference
and interval and can record the notice. Follow
[manual checks and upgrade offers](references/codex-waiting.md#manual-checks-and-upgrade-offers)
for results and replies. Unless excluded, offer to prepare an upgrade only
on `Update available`. Wait for a reply before starting. Neither check
authorizes inference or an upgrade.

## Report useful progress

Before supervised work and checkout preflight, record the start instant,
local date, time and zone. Take the [opening usage reading](references/codex-waiting.md#supervisor-usage).
Retain these across launches, yields and compaction. Keep one
[private batch index](references/codex-waiting.md#development-batch-accounting)
throughout development. Start a new plan at #0. Omit the positive CLI item
for standalone investigation. Supporting work, review and verification consume
no item unless independently acceptable deliverables. Report supporting
launches separately. Reserve #0 for preparation even on an existing branch.

Announce each new item and goal. Explain interventions, corrections and
recoveries. Relay blockers and refusals immediately. Answer questions promptly.
Keep logs and routine phases private. Skip unchanged updates. For reassurance
while already engaged, allow roughly 10–15 minutes or longer between routine
messages. Never wake for updates or delay decisions, alerts or acceptance for
spacing. During work give metrics only to explain a decision or stall.

For each live notice, including waits and outcomes, use one icon and inline
code fields separated by ordinary single spaces. After a blank line give
one or two sentences on findings or action, then necessary detail.

- Right-pad state to 11 characters and effort to the longest approved label
  (five here) with nonbreaking spaces (U+00A0). Expand as needed. Use zero-padded
  `HH:MM AM/PM` locally without zone unless ambiguous. Include zones for deadlines
  and final timestamps.
- Use `#3/5` for an established plan or `#3` for an open total. Update totals as
  legitimate scope emerges. For open-ended milestone work use the current
  milestone's position and total when known. Never mix numbering systems.
  Keep the relevant or last item through review and sign-off. Show acceptance
  counts in the session report.
- Keep `--item` and `--unit` stable across parts, corrections, recovery,
  reopening and resumption. Pass `--total` only for a matching known plan.
  Reopen unmet requirements under the same identity. Only new scope earns a new item.
- Finalize [effort](#choose-reasoning-effort) before announcing dispatch. Use the same
  request for launch and header. Reconcile `requested_reasoning_effort` or
  `progress_line` and correct discrepancies promptly. Show `Default` without
  a request. Omit effort for host-only work. End with the complete unpadded
  branch or detached identity. Allow wrapping. Never truncate.
- Use 🟡 `PROGRESS` for other developments. Follow private notification preferences.
  Audio defaults off. Quiet hours suppress audio only. Never queue sounds,
  assume a device or schedule, or add hooks or reminders.

Send a separate compact briefing once checkout and plan facts are reliable,
before launch whenever practical. Include model and known route, project, goal,
revision, tree, QA, available starting allowances, planned items, proposed efforts
and material reasons, acceptance cases and stop boundary. Mark dependencies
pending. Omit secrets, private endpoints and sensitive settings. Never poll,
delay dispatch to fill gaps or wait for briefing approval.

Use 🟡 `PREPARING` for a new plan or 🟢 `RESUMED` on authorized resume.
On resume summarize prior outcomes, retained work, current item, remaining
scope, checks and stop boundary. Use 🟢 `STARTING` for new items, 🟡 `CORRECTING`
and 🟠 `RECOVERING` for follow-ups. See the
[lifecycle example](references/codex-waiting.md#lifecycle-example).

## Start in the selected checkout

Confirm authorized path, branch, HEAD, existing changes (including untracked)
and profile. Preserve work and needed backups outside the checkout. Stay in
the selected checkout with one active writer. Report launch problems. Never
switch to a worktree or relocate to evade a failure.

For a new project run installed `scripts/assess.py` from outside with the project
path. Review applicable host, project and worker instructions, targets, checks
and side effects. Resolve conflicts before launch. Propose a private profile
only if useful. Keep settings intact.

At setup or material change run `scripts/doctor.py --profile NAME` in the
checkout, or `--model ID` and the intended `--launcher PATH` for standalone work.
Check exact profile identity, effective plan, account, endpoint and hooks.
Verify actual headless access with a small authorized change here before
unattended work. Qwen Code owns tools, approvals, permissions and retries.
Never add grants. Never remove settings or change accounts to bypass restrictions.
Rejected private routing requires explicit operator migration.

### Name a development branch

Preserve existing branches and ownership. Create only when necessary and
authorized. Follow owner instructions and project conventions, otherwise use
a purpose prefix and concise lowercase kebab-case, optionally with milestone
or issue (`fix/invalid-type-inference`). Avoid redundant project names and
tool-based prefixes. Report actual host-assigned names and known origin.
Never silently rename, replace or change preferences or global Git settings.

## Schedule assignments

Before unattended work check the reachable approved backlog against the
window. Flag likely exhaustion, milestone or release gates, dependencies,
decisions and permitted independent work while the owner can respond.
Move promptly between authorized items. Never cross gates without permission,
manufacture work, delay to fill time or optimize for utilization or counts.

Choose the smallest independently useful, testable change leaving a valid
intermediate state. Split broad work before dispatch if independent acceptance
reduces investigation or rework enough to justify another launch (e.g. validate
measurement rules before reporting them). Keep inseparable requirements together.
Minimize total work through independent acceptance. Never trade QA,
coverage or review for speed.

Before dispatch apply [scheduling](references/codex-waiting.md#schedule-the-next-assignment)
and the [deadline procedure](references/codex-waiting.md#resolve-and-preserve-the-deadline)
to every batch including follow-ups. At a target defer optional checks and
stop new dispatches. Never pass a target as `--limit`. Finishing
an assignment permits only that item through review. Neither overrides STOP
or hard limits. The four-hour default stops even active work. Omit `--limit` unless
the owner sets a deadline or batch maximum. Never restart a budget after a
yield, interpreter change or context loss. If clock continuity is uncertain,
stop and reconcile. Never impose discretionary timeouts.

## Choose reasoning effort

Honor explicit choices and restrictions. Otherwise independently select the
lowest approved level likely to succeed given complexity, uncertainty,
reproducibility and available evidence. Use Doctor's least-to-most order
(`reasoning_effort_env`), never spelling. Known patterns, factual fixes and
focused tests often need less effort than concurrency, interacting requirements
or uncertain diagnoses. Reserve exceptional effort for genuinely hard problems.
Never choose by size, language, correction status or time alone.

Use `--reasoning-effort VALUE` with the reviewed private project profile and
its explicit model. Require reviewed client and provider, settings placeholder
and dotenv presence. Seek separate approval for a different model. Environment
delivery proves only the request. Native preferences and providers can override
it. Never translate effort to a token budget. Omit unavailable or inappropriate
optional selections. Stop and report unavailable required choices. Never
substitute or change settings.

Preserve the request across parts, automatic repairs, inseparable work and
resumptions. For separate corrections or recoveries reassess only when work
materially changes character (e.g. verification alone). Record changes and why.
Never automatically escalate, reduce or relax QA and review.

## Delegate one behavior

Use the [assignment checkpoint](references/codex-waiting.md#assignment-checkpoint)
for risky or complex preparation, substantive correction, consequential retained
work after interruption, cross-session recovery or resume, reopening or material
verification gaps. Maintain through disposition and reconcile before follow-up.
Routine items need only the index.

Supply a concise private brief with outcome, authorized changes, exclusions,
acceptance cases, evidence and gaps. Ask Qwen to flag conflicts. Use paths as
pointers unless scope needs a boundary. Omit secrets, raw records and unrelated
history. For substantive work establish interactions, reusable helpers and
fixtures, limitations and validation boundaries. For interacting rules, trace
the shared assumption to its consumers. Pair each counterexample with a
nearby case that must keep working. Reuse verified architecture, positive
and negative controls, coverage, relevant docs, measurements and failed
approaches. Recheck only affected facts. Leave implementation choices to
Qwen. Prefer behavioral tests, a failing control where practical and
negative cases that fail for the intended reason.

For factual changes name the claims, verified values, units, populations and
evidence locations. Reconcile contradictory comments against behavior. Identify
protected content and interpretation still needed. For a narrow correction,
pair each disputed sentence with its source and expected meaning. Reopen
settled work only if new evidence calls it into question.
For verification-only recovery forbid edits and name the reviewed state and
remaining proof.

Confirm the effective plan in Doctor. Use private `verification` for recurring
checks, or the approved plan in the standalone brief. Project text replaces
user text. Existing exact Make QA entries take precedence for Qwen. Supervisor-only
plans suppress inherited verification. Protect relied-on validation files
explicitly with text plans. Resolve conflicts. Keep recurring commands and
runner rules out of additive guidance. The runner already requires scope and
diff review, direct unfiltered developer QA after final edits in each development
attempt, blocker handling and `structured_output` alone after the last tool result.
Omit those rules from the brief. Add only task-specific checks beyond the plan.

Run installed scripts with isolated Python and absolute paths. With `S` the
installed scripts directory and `BRIEF` the private assignment, launch from
the checkout root.

```sh
python3 -I -B "$S/run.py" "$BRIEF" --profile example --unit greeting --item 7
```

For findings specify scope and `--investigate`. Native write access can remain.
Confirm any required external restriction before launch. Use `--validate-investigation`
only for approved checks. With `--inspect-first` defer formatting and testing
until edits are reviewed and approved.

Extra checks follow ready parts, final extras on the last. Failure skips later
commands. Eligible automatic repairs reuse the part's brief, context, retained
paths and latest diagnostic, then repeat applicable checks. They cannot use
later supervisor findings. Reconcile pass records and check evidence with
the checkpoint when control returns.

## Supervise and stop safely

Before launch review [interruptible waits](references/codex-waiting.md#wait-for-the-runner)
and cleanup. Keep one foreground runner.
Preserve the same execution and exact batch directory for STOP. Never poll,
relaunch on yield or infer retry exhaustion. Assess [worker health](references/codex-waiting.md#assess-worker-health)
on warnings or concrete concerns. Check convergence independently of activity.
Never stop solely for time spent, token counts, throughput or absence of edits.
Enforce STOP, deadlines, refusal, inactivity and repetition even during QA.

- Stop immediately on cancellation or “pause now”. For convenient resource
  release break routine waits and stop at the earliest safe recoverable point,
  even mid-item. Do not wait for inactivity, QA or handoff. Create an empty
  `STOP` in the active batch directory or interrupt the foreground runner
  before a batch exists. Promptly verify exit and lock release, preserve
  edits and checkpoint outstanding work. Require fresh authority to resume.
- Relay `permission` immediately with branch, item, tool if known, reported
  mode, QA impact and safe known target. Distinguish denial, confirmation
  and unavailable tools. Omit private arguments and settings. Stop, report
  retained work and the decision needed. Never speculate, substitute, retry
  or bypass. Verify cleanup and await operator resolution.
- On `attention` or missing completion verify cleanup, retain edits and
  investigate the actual failure. A STOP file cannot signal an orphan.
  If the runner disappeared, check the private batch, checkout lock, group,
  process start and ownership. Never signal stored PIDs alone. Resolve
  surviving writers before launch. Reconcile `audit_incomplete` with the tree.
  If a provider outage persists after client exit, checkpoint and report
  the blocker. Avoid repeated dispatch until evidence of recovery or an
  authorized change. Never probe or change providers without approval.

## Review or correct

Work sequentially. Overlap only independent review or approved validation with
stable inputs, separate resources and outputs and responsive supervision.
On `review` independently assess the whole diff including new files,
behavior, warnings, scope, architecture and actual verification against original
requirements and cumulative cases. Challenge substantial code or fixture growth
at the first review. Check for duplication and simpler existing patterns.
Readiness, passing QA or a commit cannot establish acceptance.

Treat worker claims separately from observations. In `qa_evidence`,
`checks_only` covers supervisor exits and `none` means no supervisor checks.
Inspect `truncated_logs` for missing proof. Avoid routine QA or
build reruns and log replays. Preserve mandatory checks. Select approved
extras for concrete risks or gaps. Bound optional investigations by scope,
duration, authority, remaining work, evidence and a stopping criterion. Link baselines
to revision, command and environment. Reproduce the defect and check relevant
neighbors. Require comparable evidence for pre-existing or unrelated failures.
Record uncertainty without expanding scope. Reuse unaffected evidence only
while applicable. Recheck invalidated cases. Missing required proof blocks acceptance.

Verify findings before dispatch. Distinguish proven causes from uncertainty.
Check shared faulty assumptions against
sibling cases and controls. Consolidate established counterexamples into a
focused correction. Record validation boundary, working behavior and regressions.
Require equivalent coverage for replaced tests. Resolve lost obligations
explicitly. On recurrence, regression, disproportionate complexity or repeated
blind spots reassess strategy, original criteria, scope, preparation, validation
environment and architectural assumptions. Correct deficient instructions.
For costly rework compare cumulative time and output with the remaining gap.
Isolate an uncertain cause before requesting more edits. For a known cause
pass the smallest reproducer and controls.
Preserve settled decisions unless evidence changes. Narrow within authority.
Improve the approach or surface the decision before another launch.

Use `--kind correction` for unmet requirements, `--kind recovery --repairs 0`
for interruptions or missing handoff. Preserve item, unit and effort rules.
Supply a replacement brief with retained work, requirements, exclusions,
safeguards, verified facts, gaps and impact, reproductions, expected vs observed
behavior, regressions to keep and remaining acceptance cases. Respect original
mode and plan. Never paste obsolete briefs or checkpoints. Optional `--context-file`
shares curated facts across parts (private absolute path outside checkout,
1–8192 UTF-8 bytes). Keep obligations in the brief or plan. Refocus or defer
rather than truncate. No arbitrary retry threshold, speculative cleanup or
lower standards. Commit only when authorized. Never publish automatically.

## Report assignment outcomes

The runner automatically reconciles its own authorized worker's measurements
after cleanup, including protected compaction checkpoints. Use the batch
report for every item outcome and session. Record each decision first.
**Send a separate visible ✅ `ACCEPTED` update for every acceptance** before
continuing, stopping or giving the final report. Include the last or only
item, even after correction, recovery or resume. Give the engineering result,
independent verification and applicable commit.
Use ⛔ `BLOCKED`, ❌ `FAILED`, ⚠️ `INTERRUPTED` or 🛑 `STOPPED` for unresolved
work and explain what remains. Include available
[assignment metrics](references/codex-waiting.md#assignment-results) at every
outcome. STOP, alerts and cleanup always take priority.

Identify reacceptance after reopening. Announce each transition once.
Keep known delivery gaps privately. On resume reconcile visible context and
send a known missed update once if still accepted, naming the original session.
For uncertain delivery explain status in the briefing without replay or recounting.

## Finish the session

Once all authorized items are complete, one approved final QA and build may
cover the combined result within existing limits. Keep these out of recurring
checks. Report failures and resolve them before claiming success. When blocked
or out of authorized work, finish necessary review within limits, verify
cleanup and report promptly. Explain why work ended.

Account from preparation through review, requested verification and final
reconciliation of branch, HEAD, commits and tree. Record the actual finish
and [ending usage](references/codex-waiting.md#supervisor-usage) just before
reporting. Exclude unrelated work and inactive gaps. Never reopen a completed
session for a separate request. At a stop close the interval and disclose
unfinished checks. Keep checkout, item, attempts, decisions, evidence locations
and next steps private for continuity.

Send the [session report](references/codex-waiting.md#session-report) automatically
in chat even after interruption, early stop or a blocked session with no launches
whenever the host can respond. Include [session performance](references/codex-waiting.md#session-performance)
and [attempt evidence](references/codex-waiting.md#optional-attempt-evidence)
as applicable. Preserve weighted totals, partial denominators and uncertainties.
Never resume to fill a measurement gap.

## License

Copyright 2026 Brian McGowan

SPDX-License-Identifier: Apache-2.0

The installer includes the license.

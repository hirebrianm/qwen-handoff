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
Use existing authorization throughout its scope. Setup alone does not authorize
inference, publishing, changing client permissions or resuming stopped work.

## Readiness on request

Installation does not authorize personal audits or project inspection.
Use only authorized nonsecret evidence. Ask before inspecting personal
settings or wrappers. Avoid credentials, environment files, memories and
session history. Never automatically change native configuration.

For read-only assessment, skip inference, client launches and project
execution. Keep these checks separate.

1. Check `VERSION` and `.qwen-handoff.json` against installed files,
   using trusted `python3 -I -B /path/to/install.py status --dest PATH` when available.
   Compare files with verified source if available. Check registration
   separately from actual discovery in a fresh Codex session.
2. Check Git, directory locking support and Python (Linux 3.10+ or macOS
   3.13+, see `scripts/runtime.py` platform checks). Use trusted package
   evidence for launcher, version, text stdin, `-p`, `--model`,
   `--output-format stream-json`, `--include-partial-messages`, `--json-schema`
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

Group routine updates by outcome. Report scope, progress and unfinished
work. Relay blockers and refusals immediately. Respond promptly to status
requests and STOP. Keep routine logs private.

In every live assignment update, include `Effort VALUE` immediately after
the item when recorded. This covers announcements, waits, progress,
corrections, recovery, resumption and completion. For example,
`4:51 PM CST · feature/search · Item 1 · Effort high · 0 accepted`.

`Effort` means requested reasoning. It does not verify provider application.
For an announcement use the exact `--reasoning-effort` in the launch command.
For subsequent updates carry forward that attempt's `requested_reasoning_effort`
or the runner's `requested effort` field in `progress_line`. Keep grouped
items distinct. Without a recorded request leave the update unchanged.
Never infer effort from the model, task or defaults.

Follow the operator's notification preferences. Audio is off by default.
Assume no platform, device, command, sound or schedule. Quiet hours suppress
audio only. Never queue skipped audio or delay alerts, reports or completion.
Keep preferences in private host instructions. Do not add hooks or reminders.

Use the verified branch and keep `--item` and `--unit` stable across parts,
attempts, batches, corrections, recoveries and resumptions. Supply `--total`
only when known. Reopen the same item for unmet original requirements,
even after provisional acceptance. Only new authorized scope starts a new item.

## Codex allowance reporting

At startup and completion only, use the host's supported usage capability
(such as `get_usage_limits` when exposed) once per boundary. Keep window
labels, readings, precision and reset details. Never poll, inspect credentials,
call unsupported endpoints or delay work. Never assume a plan or window
or infer usage from tokens, time or previous sessions.

Always include usage in the opening and the Codex allowance section.
With no readings, write **Codex usage unavailable** in both. Explain any
known cause below, distinguishing missed readings from an unavailable
host capability. Otherwise show each window observed at either boundary
in the opening and in this mandatory table. The row is illustrative.

```markdown
| Window | Start remaining | End remaining | Consumption |
|---|---:|---:|---:|
| Weekly | 21% | 20% | 1 percentage point |
```

- Always show **remaining** allowance. Convert each used reading with
  `100% − used` and preserve each reading's displayed precision.
- Check resets even if the balance fell. Use “Reset” for a confirmed
  reset or “Possible reset” for an unexplained increase. Mark missing
  readings “—” and incompatible or incomplete comparisons “unavailable”.
  Never subtract across any of these gaps or resets.
- Otherwise subtract end remaining from start remaining and report at the
  coarser precision in percentage points (pp in the opening). If the displayed
  change rounds to zero, write “No visible change” in both places.

Below the table, give each known next reset date and time in the operator's
local time zone, labeled by window and zone. Mention that concurrent
activity on the same account may contribute. Never attribute the full observed
change to the session alone.

## Start in the selected checkout

1. Confirm the project path, current branch, HEAD, existing work and intended
   profile. Stay in that checkout. Never relocate work or create a linked
   worktree to get past a launch error. Surface the actual problem in chat.
2. On a new project, run the installed `scripts/assess.py` from outside the
   checkout with the project path. Review project instructions, build targets,
   validation commands and effects. Propose a private profile only if useful.
   Preserve existing settings. Use the selected profile's exact identity.
3. Run `scripts/doctor.py --profile NAME` in the checkout, or use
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

## Schedule assignments

Prioritize useful authorized development over optional checks. Treat targets
and deadlines as boundaries. Never invent work, extend checks or sleep to
fill time. Never optimize for Qwen's execution share or assignment count.

Size each assignment using complexity and observed durations of similar work
when available. Allow for discovery, implementation, formatting, full QA,
corrections and independent review. Avoid fixed time slices. Narrow scope
or defer work if needed. Never rush Qwen or weaken validation.

At a **scheduling target**, stop dispatching and defer new optional checks.
Let productive work reach a validated checkpoint with required QA and
independent review within existing limits.
Keep inactivity, repetition and process cleanup safeguards in force.
An **explicit hard deadline**, STOP or cancellation always takes precedence,
even mid-assignment. Never silently extend a limit. Follow the
[scheduling and deadline guidance](references/codex-waiting.md#schedule-the-next-assignment).

## Choose reasoning effort

Honor explicit selections and restrictions. Otherwise choose independently
for each new assignment. Use Doctor's approved order from least to most
(`reasoning_effort_env` in the private project profile). Never rank names
by spelling. Pass `--reasoning-effort VALUE` to `run.py` with that profile.

Prefer the lowest effort likely to succeed. Favor lower effort for well-defined
changes, established patterns, documentation, focused regression tests and
corrections with an independently established cause. Weigh context quality,
reproducibility and existing evidence. Favor
higher effort for interacting requirements, uncertainty, complex algorithms,
concurrency, architecture or difficult correctness investigations. Reserve
exceptional effort for genuinely difficult problems. File count, size,
language or correction status alone cannot decide. Never escalate automatically.

Temporary environment delivery requires a reviewed client and provider.
The project profile must explicitly set `model` alongside `reasoning_effort_env`.
Use that model for effort requests. Reassess changes and obtain separate
approval for a different model.
Doctor checks the project settings placeholder and dotenv file presence.
It cannot verify effective effort. Saved preferences or provider overrides
can defeat a request. Keep model selection and thinking budgets independent.
Omit the flag when unavailable or inappropriate. If a required selection
is unavailable, stop and report it. Never change settings or substitute.
Keep the same request across parts and repairs. Repeat it on separate
corrections, recoveries and resumptions unless a change is authorized.
Effort never reduces engineering, QA or independent acceptance standards.

## Delegate one behavior

Give each fresh worker a concise private brief proportionate to the task.
Define scope by behavior, concrete acceptance criteria and exclusions.
Treat paths as pointers unless a file boundary is required. Reference private
evidence only when explicitly authorized. Omit credentials, raw supervision
records and unrelated history. Ask Qwen to flag conflicts or unexpected
constraints without weakening requirements.

Share relevant verified findings, constraints and known failure cases.
Point to known patterns, helpers, fixtures and test tables worth extending.
Label assumptions and revisit findings affected by later edits. Prefer
existing evidence to verify interfaces, command behavior and consequential
assumptions. Delegate unresolved investigation to Qwen.

For edits, identify affected documentation, relevant boundary and
failure cases, and potentially obsolete test expectations.
When practical, have Qwen start with a regression test and confirm it fails
for the intended reason. For docs, ask Qwen in the brief to preserve accurate
text, edit minimally and verify changed claims, terminology, commands and
examples against the implementation or authoritative project references.
Include relevant failure paths, omit unsupported explanations and flag uncertainty.

Ask Qwen to make the smallest complete change using native tools and project
conventions. Skip redundant investigation, needless scaffolding, speculative
abstractions and unrelated checks. Before delivery, have Qwen review the
full diff including new files for correctness, scope, simplicity and accurate
docs, remove its own unnecessary edits and preserve pre-existing work.

Review the effective verification plan in doctor. With a named profile,
use private `verification` instructions for recurring formatting, lint and
full QA. Project text replaces user text. Existing exact Make QA entries
win and belong to Qwen. Supervisor-only plans suppress inherited verification.
Keep unconditional checks out of additive guidance. Without a profile put
the approved plan in the assignment. Avoid duplicating configured instructions.
Protect relied-on validation files explicitly when using text alone.

For developer verification, require Qwen to finish edits, run its approved
checks in the foreground, read results and repeat verification after
in-scope fixes on every part and attempt. Quick checks cannot replace full
QA. Respect test-only scope. Require a blocked report for missing required
plans or skipped, unavailable, cancelled or failing checks. Leave
supervisor-only checks to the supervisor. Have Qwen wait for the last tool
result and send `structured_output` alone in a separate turn. A combined
handoff requires attention because Qwen Code can skip a sibling action.

Extra checks follow each ready part, with final extras on the last part.
Failure skips later commands. Repairs repeat the applicable list.

Run the installed scripts with isolated Python using absolute paths. For example,
with `S` set to the installed scripts directory and `BRIEF` to the private file, launch one item.

```sh
python3 -I -B "$S/run.py" "$BRIEF" --profile example --unit greeting --item 7
```

For findings use `--investigate` and state the intended scope in the brief.
It leaves native access unchanged. Never promise enforced read-only access.
If required, confirm the operator has arranged it independently before launch.
Use `--validate-investigation` only for approved checks. With `--inspect-first`,
defer formatting and testing until the edits have been reviewed and approved.
Each batch has a four-hour deadline by default. Qwen Code manages internal
retries and may consume the full budget. Never stop work based on inferred
retry state. For a hard session deadline calculate the remaining `--limit`
before each launch. Never pass a scheduling target as `--limit`. Follow the
[waiting and deadline guidance](references/codex-waiting.md).
Keep the foreground session open and relay material events. Do not launch
a second worker after a host yield.

## Review or correct

- Work sequentially by default. Overlap independent review or approved
  validation with Qwen only when inputs are stable, resources and outputs
  are independent and supervision stays responsive. Never rely on results
  from changing inputs. Verify that evidence applies to the delivered change.
- On `quiet`, `long_turn` or `long_batch`, inspect private status and the last
  useful event. If the worker repeats the same failure without progress,
  intervene promptly. For missing file endings, ask Qwen to use the project's
  formatter on affected files and rerun QA. Inspect the diff.
- On an immediate stop request create an empty `STOP` in the active batch
  directory. Before a batch exists, interrupt the foreground supervisor.
  Verify exit, cleanup and retained changes. A user stop overrides all budgets.
- Relay a `permission` event to the operator immediately. Include the
  branch, item, tool if known, reported mode, impact on QA and
  any safe target known from the brief. Distinguish confirmation, denial
  and tool unavailability. Never infer why a tool is missing or substitute another.
  Omit private arguments and settings. Follow up on a blocked result with
  preserved work and the decision needed. Stop the assignment. Never grant access,
  retry a refusal or suggest a bypass. Verify cleanup and wait for the
  operator to resolve the issue before resuming.
- On `attention` or a missing structured result, preserve edits and inspect
  the exact failure. Never infer success from QA alone. If authorized, send
  a focused `--kind correction` or one narrower `--kind recovery --repairs 0`
  with the same item and verified facts via a private `--context-file`.
  Do not repeat a failing strategy or replay transcripts.
- On `review`, independently assess the whole delivery against the original
  acceptance criteria before requesting corrections. Check behavior, the
  full diff including new files, unrelated changes, warnings, test quality
  and actual test evidence. Passing QA alone cannot establish correctness.
  Treat the summary as Qwen's claim. In `qa_evidence`, `checks_only` covers
  only supervisor exits and `none` means no supervisor checks. Neither
  verifies what Qwen ran. Avoid log replays and routine QA or build reruns.
- Keep all project requirements and operator-requested checks. Choose
  approved optional checks that add evidence for a specific risk, coverage
  gap or acceptance decision. Before extended validation, weigh remaining
  authorized work and use project guidance and evidence to set scope,
  duration and a stopping criterion. Stop there unless findings, material
  uncertainty, demonstrated risk or operator requirements justify an extension.
- Prioritize correctness. Combine required fixes and regression coverage
  sharing a behavior, cause or acceptance criterion. Give exact reproductions,
  expected and actual results, verified facts or code references when they
  narrow the search. Explain the impact of maintainability and documentation
  defects. Separate unrelated work. Never launch solely for optional
  cleanup, simplification or preferences in code or prose. Require fresh
  developer QA. Never lower acceptance standards to improve first-pass rates.
  Commit only with authorization. Never publish automatically.
- Keep the checkout, branch, HEAD, logical item, attempt history, acceptance
  decision, unfinished work and evidence locations in private session context.

## Finish the session

An attempt or commit alone does not end the session. When all authorized
items are complete, Codex may run one approved final QA and build on the
combined result under the same scheduling and validation rules. Keep this
pair out of recurring checks. Report failures and resolve them within scope
before claiming success.

When useful authorized work is exhausted or blocked, finish necessary
acceptance within binding limits, verify cleanup and report promptly.
Briefly explain why work ended. Never delay the report to reach a target.

Record the actual finish instant and obtain [ending usage](#codex-allowance-reporting).
Automatically report every supervised development session in chat, including
blocked, interrupted and early-stopped sessions whenever possible. Alerts
and cleanup take priority. Never resume work to fill a gap.

Render this mandatory Markdown opening without a code fence, preamble,
table or field list. Keep the heading, two bold lines and timestamp.

```markdown
## {Project} · {Status}

**Elapsed {HH:MM:SS} · Qwen {HH:MM:SS} ({share}%) · First-pass acceptance {first}/{accepted} ({rate}%)**\
**{Window} {start}% → {end}% · Consumed {change} pp · {accepted} accepted · {commits} commits · {tree state}**

{Date} · {start time} – {finish time} {zone}
```

Repeat the allowance segment per observed window or replace it with
`Codex usage unavailable`. Replace numeric fields and units with the
applicable labels for gaps, resets or unchanged readings. Respect operator
display preferences and show both dates across midnight. Count only local
commits made this session.

Follow with brief **Engineering results**, **Validation and independent
acceptance**, **Session performance**, **Codex allowance** and **Repository
checkpoint and outstanding work** sections. Separate Qwen's claims from
observed checks and acceptance. Include branch, HEAD and retained edits.
Briefly explain known material validation, scheduling or operational delays.

### Session performance

Use a two-column Markdown table (Measure, Result) with the following rows.
Identify known carryovers. Preserve prior reports and count only this session's
execution. Use measurements at recorded precision and round only for display.
Label partial evidence and mark unknowns “unavailable” with a brief reason.
When recorded, include `requested_reasoning_effort` by item alongside
Qwen execution in this table. Label it requested and
distinguish deliberate changes. Never infer provider application.

- **Elapsed**, **Qwen execution**, **Qwen share**, **Time outside Qwen**.
  Use HH:MM:SS for durations. Elapsed spans the two wall-clock instants.
  Sum `qwen_s` from `pass-*.json` once per batch, part and attempt, including
  corrections and recoveries. The interval includes supervision overhead
  and cannot isolate model inference. Exclude supervisor checks, `duration_s`,
  status and summary copies.
  Compute `100 × Qwen / elapsed` (one decimal place) and `elapsed − Qwen`.
  Both are unavailable for incomplete, inconsistent or overlapping worker timings,
  nonpositive elapsed time or Qwen time outside the elapsed interval.
  Outside time can include review, validation, startup and waiting. It cannot
  establish Codex usage, supervisor cost or wasted time.
- **Accepted assignments**, **First-pass acceptance**. Reconcile acceptance
  before reporting. Count each logical development item independently accepted
  this session once. Exclude investigations, inspection-only work and unresolved
  items. Show the fraction and percentage accepted on the first
  implementation attempt out of all accepted, e.g. `8/10 (80%)`. A correction,
  recovery or substantive supervisor repair disqualifies that item from
  the numerator. Qwen may fix its own errors and rerun failed QA within
  that first attempt. Use item history, never subtract launch counts.
  Note when recovery alone was needed and the implementation was unchanged.
  Use `N/A` for no accepted assignments and `unavailable` for incomplete evidence.
- **Correction launches**, **Recovery launches**, **Developer QA executions**.
  Count each confirmed launch once by demonstrated purpose, using `kind` as
  supporting evidence. Corrections address unmet requirements and include automatic
  repairs. Recoveries restore interrupted work or a missing handoff. Flag
  ambiguous launches without guessing a split. Count developer QA runs backed
  by evidence, including failures and reruns. Attribute worker reports to Qwen.
  Never infer QA execution from requests, attempts or supervisor checks.
- **Correction execution**. Sum `qwen_s` for correction launches and show
  `100 × correction seconds / total Qwen seconds` to one decimal place.
  With complete evidence, show `00:00:00` for no correction time and `N/A`
  for the percentage if total Qwen time is zero. The share is unavailable
  for incomplete, inconsistent or overlapping worker timings or unclear attribution.
- **Interrupted or unfinished assignments**. Identify unresolved and
  abandoned items separately from accepted work.

Before sending, verify the compact header, allowance and table agreement.
Recheck elapsed versus worker time, percentages, logical items, local
commits and Git status. Identify missing evidence and separate completed
from unfinished work. Only on request add product evaluation, supervisor
diagnostics, performance analysis, recommendations or separate artifacts.

## License

Copyright 2026 Brian McGowan

SPDX-License-Identifier: Apache-2.0

The installer includes the license.

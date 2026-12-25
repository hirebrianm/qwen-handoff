---
name: qwen-handoff
description: >-
  Guide passive onboarding when asked to use qwen-handoff for a project.
  Supervise an explicitly authorized Qwen Code development assignment or resumption under Codex
  review. Use for delegated coding, including authorized Auto Mode. Ordinary coding, status and
  setup requests do not authorize inference.
---

# Qwen Handoff

Codex plans, supervises, communicates, reviews and handles Git. Qwen Code
implements, formats, tests and fixes changes. The project owns its checks.
Use existing authorization throughout its scope. Setup alone does not authorize
inference, publishing, changing client permissions or resuming stopped work.

## Report useful progress

When supervision begins, record the actual start instant, local date,
time and zone before preflight. Note [available allowances](#codex-allowance-reporting).
Keep these with the session context across assignments and interruptions.
A worker launch or host yield does not restart the clock.

Group routine updates by outcome. Report scope, progress and unfinished
work. Relay blockers and refusals immediately. Respond promptly to status
requests and STOP. Keep routine logs private.

Follow the operator's notification preferences. Audio is off by default.
Assume no platform, device, command, sound or schedule. Quiet hours suppress
audio only. Never queue skipped audio or delay alerts, reports or completion.
Keep preferences in private host instructions. Do not add hooks or reminders.

Use the verified branch and stable `--item` and `--unit` values across
corrections and recovery. Supply `--total` only when known. Count acceptance after review.

## Codex allowance reporting

Only at supervised session start and completion, including an early stop,
note the allowance labels, percentages and reset information already exposed
by the Codex host. Never assume a subscription or window, invent readings
or estimate from tokens. Never poll. Reporting must never delay, interrupt
or block work.

Omit windows without readings. If none remain, omit the entire section.
Otherwise the final report must use this four-column table. Never replace
it with prose. The weekly row is an example only.

| Window | Start remaining | End remaining | Consumption |
| --- | --- | --- | --- |
| Weekly | 21% | 20% | 1 percentage point |

- Always show **remaining** allowance. Convert each used reading with
  `100% − used` and preserve each reading's displayed precision.
- For comparable readings, subtract end remaining from start remaining.
  Report percentage points at the coarser input precision. If no change
  is visible at that precision, write “No visible change” in Consumption.
- Check for resets even if the balance fell. In Consumption write “Reset”
  for a confirmed reset or “Possible reset” for an unexplained balance
  increase. Use “—” for a missing reading or a comparison that cannot be
  made. Never calculate consumption across a reset or incompatible readings.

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
   `--model ID` with the intended launcher for standalone work. Confirm client
   account, endpoint, hooks, global instructions and native permissions with a small authorized trial before
   unattended work. Review global and project guidance for conflicts. Leave all permission decisions,
   tool selection and approval modes to Qwen Code. Never add grants.
   If private routing is rejected, stop for explicit operator migration.
   Never remove a setting or change accounts to get past a refusal.
4. Inspect the baseline, including untracked files. Preserve existing edits and
   any necessary backups outside the checkout. Use one active writer.

## Schedule assignments

Before each dispatch, use the complexity and elapsed time of comparable
work when available. Allow for discovery, implementation, formatting,
full QA, corrections and independent review. Avoid fixed time slices.
If time is tight, narrow the scope or defer the work. Never rush Qwen or
weaken validation to fit an estimate.

At a **scheduling target**, stop dispatching new assignments. Let productive
work reach a validated checkpoint with the required QA and independent review.
Keep inactivity, repetition and process cleanup safeguards in force.
An **explicit hard deadline**, STOP or cancellation always takes precedence,
even mid-assignment. Never silently extend a limit. Follow the
[scheduling and deadline guidance](references/codex-waiting.md#schedule-the-next-assignment).

## Delegate one behavior

Give Qwen a short private brief with the goal, relevant paths, scope,
exclusions and concrete acceptance criteria. Include regression cases and
affected docs when applicable. Reuse verified findings from related assignments.
When readily available, point to existing implementation patterns, reusable
helpers and relevant examples. Keep credentials, private evidence and
unrelated history out of the brief. Let Qwen use its native tools.

For edits, ask Qwen in the brief to review the complete diff, including
new files, for correctness, scope, unnecessary complexity and documentation
accuracy before delivery. Ask it to remove unnecessary changes it introduced
and preserve pre-existing work.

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
supervisor-only checks to the supervisor. Wait for the last tool result and send
`structured_output` alone in a separate turn. A combined handoff requires
attention because Qwen Code can skip a sibling action.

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
- On `review`, inspect the complete diff, new files, warnings, test quality,
  behavior and unrelated work. Treat the summary as Qwen's claim. It can
  be inaccurate. Read actual test evidence before acceptance. In
  `qa_evidence`, `checks_only` covers only supervisor exits and `none` means
  no supervisor checks. Neither verifies what Qwen ran. Avoid
  replaying logs or running another QA or build for each item or commit.
  Return defects to Qwen with a focused correction and fresh developer QA.
  Commit only with authorization. Never publish automatically.
- Record the actual checkout, branch, HEAD, item, outcome, remaining work
  and evidence location privately. In chat distinguish accepted work from
  partial edits and state exactly where the user can review the branch.

## Finish the session

When all authorized items are complete, Codex may run one final QA and
build on the combined result using approved project commands, such as
`make qa` and `make build`. Honor a hard stop or deadline first. A worker launch,
part, correction or individual commit does not end the session.
Keep the final pair out of recurring profile checks. If final QA fails,
report it and resolve it within the approved scope before claiming success.

Automatically send a final engineering report in chat for every supervised
development session. Include early stops, blockers and interruptions whenever
reporting remains possible. Do not wait for a request or resume work to
complete the report. Record the finish instant and available allowances
once at session end. Never estimate missing values.

**Lead with a compact summary** covering the following where known.

- Project and completion status, count of independently accepted assignments
  and number of local commits made this session. Count each assignment once.
- Actual start and finish timestamps with zone and both dates across midnight.
  Show total elapsed wall time as HH:MM:SS from the two instants.
- Separately show aggregate Qwen execution time. Sum `qwen_s` once per
  attempt in this session from its private `pass-*.json`, including corrections.
  These timings cover worker supervision. Exclude separate checks and
  avoid double counting status records. Label partial totals or omit them.
- For each observed window, show start and end remaining allowance and
  percentage-point consumption. Apply the same precision, reset labels
  and account-wide caveat as in the detailed allowance report.
- Working tree state and outstanding work.

Then briefly cover completed changes, validation and its limits, unresolved
issues, the Git checkpoint (branch and HEAD) and remaining work. Distinguish
Qwen's claims from observed checks and independent acceptance. Include the
[allowance table and reset details](#codex-allowance-reporting) when available.
Evaluate Handoff, worker efficiency, correction metrics or supervisor
performance only on request.

## License

Copyright 2026 Brian McGowan

SPDX-License-Identifier: Apache-2.0

The installer includes the license.

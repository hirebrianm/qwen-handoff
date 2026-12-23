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

Announce the first item. Delegate a cohesive outcome with its tests and
documentation. Aim for 15 to 40 minutes of useful work when practical.
Finish short tasks promptly. Keep routine QA, retries and review steps
private. Combine acceptance with the next launch. Group short items in
one update with their numbers, outcomes and the accepted count. Keep
overnight work visible too. Follow the user's preferred cadence.

Report a blocker, a decision that needs the user or a material change of
plan immediately. Answer status requests and honor STOP promptly. Close
with a concise summary, including unfinished work.

Use the actual local clock, zone and branch, for example
`8:12 PM CST | feature/example | #7 | Correcting a failing boundary case`.
Pass `--item 7` and a stable `--unit` every time. Use `--total` and `#7/12`
only when known. Keep the number on retries. Count acceptance after review.
Silent hours suppress audio only. Respect sleep and user notification preferences.
Do not add project hooks or schedule reminders.

## Start in the selected checkout

1. Confirm the project path, current branch, HEAD, existing work and intended
   profile. Stay in that checkout. Never relocate work or create a linked
   worktree to get past a launch error. Surface the actual problem in chat.
2. On a new project, run the installed `scripts/assess.py` from outside the
   checkout with the project path. Review project instructions, build targets,
   validation commands and effects. Propose a private profile only if useful.
   Preserve existing settings. Use the selected profile's exact identity.
3. Run `scripts/doctor.py --profile NAME` in the checkout. Confirm client
   account, endpoint, hooks, global instructions and native permissions with a small authorized trial before
   unattended work. Review stale global and project guidance for obsolete
   shell bans or QA server instructions. Leave all permission decisions,
   tool selection and approval modes to Qwen Code. Never add grants.
   If private routing is rejected, stop for explicit operator migration.
   Never remove a setting or change accounts to get past a refusal.
4. Inspect the baseline, including untracked files. Preserve existing edits and
   any necessary backups outside the checkout. Use one active writer.

## Delegate one behavior

Give Qwen a short private brief with the goal, relevant paths and facts,
acceptance cases and exclusions. Include a
regression and affected docs when applicable. Let Qwen use its native tools.
Keep credentials, private evidence and unrelated history out of the brief.

Review the effective verification plan in doctor. With a named profile,
use private `verification` instructions for recurring formatting, lint and
full QA. Project text replaces user text. Existing exact Make QA entries
win and belong to Qwen. Supervisor-only plans suppress inherited verification.
Keep unconditional checks out of additive guidance. Without a profile put
the approved plan in the assignment. Avoid duplicating configured instructions.
Protect relied-on validation files explicitly when using text alone.

Require Qwen to finish edits, run the approved checks in the foreground,
read results and repeat verification after in-scope fixes on every part
and attempt. Quick checks cannot replace full QA. Respect test-only scope.
Require a blocked report for missing plans or skipped, unavailable,
cancelled or failing checks. Wait for the last tool result and send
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
Use `--validate-investigation` only for approved checks. For a time budget calculate
a remaining `--limit` before each launch. Follow the
[waiting and deadline guidance](references/codex-waiting.md).
Keep the foreground session open and relay material events. Do not launch
a second worker after a host yield.

## Review or correct

- On `quiet`, `long_turn` or `long_batch`, inspect private status and the last
  useful event. If the worker repeats the same failure without progress,
  intervene promptly. For missing file endings, ask Qwen to use the project's
  formatter on affected files and rerun QA. Inspect the diff.
- On a stop request create an empty `STOP` in the active batch directory.
  Verify exit, cleanup and retained changes. A user stop overrides all budgets.
- Relay a `permission` event to the operator immediately, even during quiet
  hours. Include time, branch, item, tool, reported mode, impact on QA and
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

When all authorized items are complete, Codex may run one final
`make qa` and `make build` on the combined result if those targets
are approved. Honor a hard stop or deadline first. A worker launch,
part, correction or individual commit does not end the session.
Keep the final pair out of recurring profile checks. If final QA fails,
report it and resolve it within the approved scope before claiming success.
Report the actual checks, branch, HEAD and any unfinished work concisely.

## License

Copyright 2026 Brian McGowan

SPDX-License-Identifier: Apache-2.0

The installer includes the license.

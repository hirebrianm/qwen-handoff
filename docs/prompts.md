# Prompt cookbook for the $qwen-handoff skill

Use these prompts in Codex after selecting $qwen-handoff. Supply the specific task and paths first.
Codex plans and reviews while Qwen implements.
The supervisor delivers Qwen's report, runs approved extras and tracks deadlines.
Codex handles [session allowance reporting](../skill/SKILL.md#codex-allowance-reporting).
Use private checkpoints and require explicit resumption.
Keep the verified branch and stable item number on corrections.

A prompt can end with a fixed list of items or a time budget.
A fixed list suits bounded work with a known finish. For either plan, keep
the current checkout, wait on the existing worker and relay native refusals
immediately. Never retry a refusal or change client permissions for me.
For open-ended work, distinguish a hard deadline from a
[scheduling target](../skill/references/codex-waiting.md#schedule-the-next-assignment).
Handoff defaults to four hours per batch. For a hard deadline, recompute
the remaining authorized seconds after reserves before each launch.
Native retries can consume the full batch budget.
Require Qwen to follow the approved verification plan after edits and
Codex to review the diff. Reserve separate supervisor checks for extras.

## 1. Verify the installed skill

> Verify the $qwen-handoff skill is installed and reachable.
> Check for duplicate registrations. List configured checks and distinguish
> known client settings from permissions that still require a trial.
> Report the version and stop without changes.

## 2. Passive assessment

> Use assess.py only to assess the checkout passively. Report visible
> layout and possible QA targets. Mark scripts, included rules and ignored
> dependencies unknown where the report cannot establish them. Flag risks
> for later review. Do not run project code or start inference.

## 3. Propose a private checkout-specific profile

> Propose a private profile for this checkout.
> Use the assessed identity in a v2 profile with development `verification` instructions.
> Review native permissions before approval.
> Keep the profile private and outside the checkout.
> Ask before writing it.

## 4. Persistent engineering guidance

> Propose private project guidance. After approval save it in the profile guidance field.
> Cover conventions and known pitfalls. Put required checks in
> `verification` so they stay out of investigation and inspection.
> Never store secrets or personal details.

## 5. Architecture discussion before coding

> Discuss the proposed architecture before any code change.
> Present at least two options with trade-offs.
> Wait for my choice before implementing.

## 6. Delegate one change

> Delegate only the agreed greeting change to Qwen. Ask Qwen to edit only greeting.py.
> Include the target path, the acceptance criteria, and the required QA evidence.
> Wait for the completion report before the next task.

## 7. Feature with tests and docs

> Give Qwen our agreed behavior, known paths and invariants. Ask for a focused
> change, a regression for the reported failure and an updated usage example.
> Preserve existing edits. Exclude unrelated cleanup. Let Qwen create and
> refine new files within native permissions. Require Qwen to run project
> lint and full QA through its native shell after the last edit. Report
> changes, evidence, risks or a specific blocker. Review every changed file
> independently before accepting it.

## 8. Correct a rejected change using verified context

> A prior change was rejected.
> Use --kind correction with the same item. Supply the failing case, verified facts and exact missing fix.
> Report what ran, outcomes, warnings and unfinished work. Send the report alone.

## 9. Investigate a question

> Use --investigate for Qwen to trace the agreed function in the two approved files. No checks.
> Do not write files or run mutating commands.
> Report findings with file references and confidence levels.

This request expresses intent. The operator controls actual access in the
client or operating system. Relay permission issues immediately.

## 10. Sequential assignments

> Execute the assignments in the given order only.
> Finish each assignment fully before starting the next.
> Combine short item outcomes in one update. Let Qwen handle lint and QA.
> Keep routine logs private. Review the diff and summarize findings briefly.
> If approved, run one final `make qa` and `make build` after the complete list.
> No per-item Codex reruns.

## 11. Work to an explicit local deadline

> Start no new assignments at or after [target date, time and time zone].
> Allow the current assignment to finish full QA and review within its limits.
> Stop all work by [hard deadline date, time and time zone] even if incomplete.
> Record what is done and what remains in the checkpoint.

## 12. Handoff with a durable private checkpoint

> Work on the approved backlog until the agreed deadline.
> Stay in this checkout. Include item numbers and outcomes.
> Report blockers immediately.
> Let Qwen run QA and fix failures. Reserve the final QA and build for the
> whole session if time permits. Do not repeat them after each assignment.
> Checkpoint privately after each accepted item and before the deadline.
> Record branch, commit, edits, evidence, remaining work and any blockers.
> Stop on interruption. Do not resume without my explicit instruction.

## 13. Session allowance report

> Use only Codex allowance readings visible at session start and completion.
> Omit unobserved windows and skip the section if none are visible.
> Always use the [remaining allowance table](../skill/SKILL.md#codex-allowance-reporting)
> when readings exist. Convert used percentages and preserve display precision.
> Show consumption in percentage points where comparable. Flag resets and
> possible contributions from concurrent activity. Include the next reset
> date and local time for each window when known.
> Never poll or pause work for readings. Report promptly even during quiet hours.

## 14. Independent review and report

> Review the completed change independently.
> Verify the diff, the test coverage and the QA evidence. Distinguish
> worker claims from actual project check execution.
> Report pass or fail with specifics.
> Do not fix issues yourself unless asked.

## 15. Explicit resume

> Resume from the latest checkpoint on the agreed branch within the new budget I supplied.
> Verify the working tree matches the checkpoint before continuing.
> Report the resumed state first.

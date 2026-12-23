# Prompt cookbook for the $qwen-handoff skill

Use these prompts in Codex after selecting $qwen-handoff. Supply the specific task and paths first.
Codex plans and reviews while Qwen implements.
The supervisor delivers Qwen's report, runs approved extras and tracks deadlines.
Only Codex or the operator can coordinate sessions, check available allowance
and arrange optional notifications. The supervisor enforces a supplied
batch limit. It has no subscription monitor, scheduler or notification service.
Use private checkpoints and require explicit resumption. Report local time,
actual branch and stable item numbers even on corrections. For example,
`9:15 AM CST | feature/demo | #3/6 | checking a fix` or
`9:42 AM CST | feature/demo | #3 | investigating` for an open plan.

A prompt can end with a fixed list of items or a time budget.
A fixed list suits bounded work with a known finish. For either plan, keep
the current checkout, wait on the existing worker and relay native refusals
immediately. Never retry a refusal or change client permissions for me.
For open-ended work let Codex compute the remaining time before each launch
and keep a private checkpoint. Handoff enforces the batch limit it receives.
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
> Cover conventions, build commands, and known pitfalls.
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

> Work until 6:00 PM today in America/Chicago only.
> Stop at the deadline even if incomplete.
> Record what is done and what remains in the checkpoint.

## 12. Overnight handoff with a durable private checkpoint

> Work until 7:00 AM tomorrow in America/Chicago on the approved backlog only.
> Stay in this checkout. Group routine updates into 15 to 40 minute intervals.
> Include every item number and outcome. Report blockers immediately.
> Keep audio silent while I sleep. Respect my local quiet hours, for example
> 11:00 PM to 8:00 AM. Continue visible progress. Use the actual time, zone, branch and stable item number.
> Let Qwen run QA and fix failures. Reserve the final QA and build for the
> whole session if time permits. Do not repeat them after each assignment.
> Checkpoint privately after each accepted item and before the deadline.
> Record branch, commit, edits, evidence, remaining work and any blockers.
> Stop on interruption. Do not resume without my explicit instruction.

## 13. Usage threshold and stopping policy

> Track allowance use if the host exposes it.
> At the agreed threshold, stop, save the checkpoint, and report remaining work.
> Pause conservatively before the boundary or when required readings are unavailable.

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

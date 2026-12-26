# Prompts for Codex

Start with the [installation prompt](../README.md#install-with-codex)
and optional [readiness check](../README.md#check-readiness). You can
try a disposable project first or go directly to your own checkout.

## Disposable compatibility trial

Use this after reviewing the [greeting exercise](tutorial.md#short-compatibility-trial),
the selected service, permitted data, evidence and overall time budget.
The fixture and tutorial come from the verified source.

```text
Use $qwen-handoff for one separate greeting compatibility trial.
I authorize inference with the agreed launcher, model and provider,
a private disposable copy of examples/python, Git init, staging the
three fixture files and one local baseline commit there only.
Use the reviewed tools and approved Make QA command. I authorize the
tutorial's temporary QA capture in a fresh private sibling directory,
review and cleanup of that output, and one independent unittest run
after each launch. Confirm the overall budget and evidence plan first.
Stop if prerequisites are missing. No installs or shared settings changes.

Verify baseline QA. Give Qwen at most two launches within the same
overall budget, with automatic repairs disabled. Have Qwen change only
the test from Hello to Welcome first. Require full QA and a blocked report.
Check the test-only diff, worker QA evidence and independently reproduced
mismatch before proceeding. Never count reproduction as worker execution.
Then have Qwen correct the implementation under the same item,
preserve the test and run fresh full QA. Require separate structured completion
after the last tool result on each attempt.

Stop on refusal, unexpected behavior or missing evidence. Review the
diff and authorized trial evidence independently. Verify cleanup and
report the exercise separately. No consumer projects or publication.
```

## Assess an existing project

Name the profile if you have one. Otherwise Codex can propose standalone
options or a profile for review.

```text
Use $qwen-handoff to assess this checkout passively. Verify identity,
branch, HEAD and existing work. Review project instructions, the
formatter, lint, full QA and their side effects. Flag untrusted inputs.
Review only the named Handoff profile and its inherited defaults if
specified. Run Doctor with the intended options when available.

Flag possible instruction, launcher, trust and permission conflicts.
Ask before any personal configuration review. Use only nonsecret
evidence. Distinguish verified facts from untested access. Propose
one small change, acceptance criteria and who runs each check.
No project execution, edits, Git changes or inference. Stop for review.
```

## Configure Qwen-owned verification

> Use $qwen-handoff to review the formatter, lint and full QA commands for
> this project. Propose a private verification block and the files to protect.
> After approval, save it in this project's profile and run doctor.
> Confirm Qwen owns the checks and flag duplicates. Do not start inference.

Use [user guidance](configuration.md#where-to-put-recurring-decisions) for
shared habits and project guidance for local conventions. Put required
checks in `verification` so they stay out of investigations and inspection.
[Examples](../examples/README.md) cover Make and direct commands.

## First investigation

> Use $qwen-handoff to have Qwen investigate how the agreed behavior works.
> Request findings with file references. No edits or validation commands.
> Review the answer and check the working tree.

Investigation leaves native tools and permissions intact. Arrange any
required access restrictions in the client or operating system first.

## First implementation

Agree on the checkout, profile or standalone options, model, provider,
scope, verification and budget first. A disposable trial cannot establish
trust or native permissions here.

```text
Use $qwen-handoff for the one approved change in this checkout.
I authorize inference and supervised development within the agreed
scope and budget. Preserve existing work. Have Qwen add the agreed
regression, implement the fix and run the approved verification plan,
including full QA after final edits. Stop and alert me on refusal.

Confirm which native edits and checks actually worked here. Review
the complete diff and evidence independently. Identify anything
unverified. No Git mutations, publication or configuration changes.
Stop after this assignment.
```

## Continue supervised work

> Use $qwen-handoff to continue the approved backlog in order. Reuse verified
> findings, review each change and group progress updates. Stop on blockers.

## Overnight scheduling target

> Use $qwen-handoff to continue development until 8 AM tomorrow.

With an agreed scope and time zone, “continue development until” sets a
[dispatch target](../skill/references/codex-waiting.md#schedule-the-next-assignment).
Finish early if the agreed work is complete or blocked. At the target,
stop dispatching and let productive work finish required QA and review
within existing limits. Record and defer any fresh correction batch.
Clarify ambiguous dates or limits before relying on extra time.

## Explicit hard deadline

> Use $qwen-handoff to continue the agreed work. Hard stop by 8 AM tomorrow
> in my local time zone, even mid-assignment. Allow time for cleanup.

Codex resolves the date and zone, reserves time and carries the remaining
budget across launches. Deadlines are [cooperative](safeguards.md).
No target overrides a hard limit, STOP or cancellation.

## Stop and resume

> Stop now. Cancel active work, verify cleanup, preserve partial edits
> and record the checkpoint. Do not resume.

To finish the current assignment instead, say “Stop at the next validated
checkpoint.” When ready to resume, give fresh authorization.

> Resume $qwen-handoff on the same checkout and branch for the next
> approved item only. Verify the checkpoint, retained edits and outstanding
> validation before launching. Stop if the checkout has changed unexpectedly.

## What Codex reports

Codex relays blockers and refusals immediately and automatically sends
a [final engineering report](../skill/SKILL.md#finish-the-session) when
the session ends, even after a stop if the host can still respond. No
special prompt is needed. The [session summary](faq.md#cost-and-speed)
includes worker time, first-pass acceptance and allowance availability.
Basic correction, recovery and QA counts are standard. Ask separately
for detailed performance analysis or recommendations.

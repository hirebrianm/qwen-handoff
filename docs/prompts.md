# Prompts for Codex

Start with the [installation prompt](../README.md#install-with-codex).
Use the intended checkout and name the profile when using one.
Agree on scope, acceptance and authorized Git actions before continuing.

## Assess an existing project

> Use $qwen-handoff to assess this checkout passively. Verify the identity
> and review project guidance. Propose a private profile and flag untrusted
> checks or dependencies. No project execution, changes or inference.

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

> Use $qwen-handoff for one change. Have Qwen fix the agreed failing case,
> preserve existing behavior elsewhere and add a regression. Follow project
> conventions, run the approved checks and correct failures in scope.
> Review the complete diff and evidence before acceptance. No commit.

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

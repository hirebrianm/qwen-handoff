# Prompts for your coding assistant

<!-- pyml disable-next-line MD033 -->
<a id="prompts-for-codex"></a>

Before installation, use [guided setup](getting-started.md#guided-setup)
or [evaluate an unfamiliar assistant](supervisors.md#before-installing).
These prompts go in your assistant's conversation.

## Activate the skill

After installation, select the skill with the task in the same message.
In Codex, type `$qwen-handoff` before the prompt. Here is a short request.

```text
$qwen-handoff Assess readiness without a project. Use only authorized
nonsecret information. No writes, client launches, private file access or worker inference.
```

For experimental hosts check the documented invocation for
[Antigravity](supervisors.md#antigravity), [Claude Code](supervisors.md#claude-code)
or [Copilot CLI](supervisors.md#github-copilot-cli). Confirm actual
activation. A name in prose may do nothing. Complete the [experimental controls](supervisors.md#prove-supervision)
before any live trial on a new host. Always agree on access, provider,
data, budget and scope before delegating.

## Check or upgrade Handoff

With the unreleased [update helper](installation.md#keeping-qwen-handoff-up-to-date),
activate the skill and ask the following outside active work. This
authorizes a GitHub lookup even if automatic checks are off.

```text
Check for Qwen Handoff updates.
```

For an upgrade, use this separate request. An older installation can
still use the [manual procedure](installation.md#upgrade-rollback-and-removal).

```text
Plan a Qwen Handoff upgrade. Identify the active installation,
registration and verified stable or development source. Flag any
uncertainty. Check the latest published stable release on GitHub and
verify the tag, source and available integrity evidence. Explain any
development changes at risk, prerequisites and settings migrations.

Ask before private access or staging files. Check for active workers
across installations and hosts. Stop if activity is uncertain. Inspect
the rollback slot. Never overwrite or discard a backup. Preserve
configuration, profiles, registrations, evidence and the old installer.
Use the verified new installer to check status and preview the upgrade.
Explain the changes and recovery plan. Wait for explicit approval.

Only after approval, recheck workers, backups and the proposed source.
Apply the reviewed upgrade, verify status and files against that source,
then confirm fresh discovery using this assistant's documented method
or tell me what remains. Preview rollback and explain how to restore
matching settings. No worker launch, inference or publication.
```

## Read-only readiness

Open a fresh conversation with the [setup details](installation.md#keep-for-your-next-conversation).
[Activate the skill](#activate-the-skill). This assessment can precede project selection.

```text
Perform a read-only readiness assessment without a project.
Check installation integrity, correspondence with trusted source if
available, registration, fresh discovery, version and host prerequisites.
Identify the intended Qwen Code launcher. Check trusted package metadata
and option definitions for version and required headless interfaces.
Distinguish model and provider settings from observed behavior.

Use only authorized nonsecret information. Ask before inspecting personal
configuration or wrappers. Do not read credentials, environment files,
memories, session history or consumer projects. Do not run the client, change
settings, write files or start inference.

Report Verified, Warning, Blocker and Unverified findings with evidence
and the smallest useful next step.
```

Compare with the [sample report](diagnostics.md#readiness-before-choosing-a-project).

## Find my model ID

```text
Help me identify the model ID for Qwen Code. Ask which service
I use and guide me to its model list and the selected entry.
Explain which value to give Handoff. Use only nonsecret details I
provide. Do not access settings, run commands or contact a provider.
```

## Disposable compatibility trial

Review the [expected results](tutorial.md#short-compatibility-trial).
Start a separate conversation with the [setup details](installation.md#keep-for-your-next-conversation)
and [activate the skill](#activate-the-skill). First prepare without launching a worker.

```text
Review the short trial in docs/tutorial.md from my verified source.
Confirm the launcher, absolute Python path, provider, model ID,
permitted data, expected costs and one overall deadline with me.
Explain what you will create and remove. No writes or worker
inference yet. Stop for my approval.
```

Only after agreement, send the following authorization.

```text
I authorize inference within the agreed budget and deadline and
a private disposable checkout. Copy only
greeting.py and test_greeting.py from examples/python to its root.
Initialize Git, stage both files and make one local baseline commit
there only. I approve the tutorial's temporary evidence capture,
independent checks and cleanup of trial artifacts after review.

Run passive assessment and standalone Doctor. Require exactly one
passing baseline test. Put the full verification command in each
worker brief using the approved Python path followed by
-I -B -m unittest discover -s . -p test_greeting.py -v
Do not schedule it as a supervisor --check.

Allow at most two launches for one item, with automatic repairs off.
Have Qwen read both files, change only the test expectation from Hello
to Welcome, run verification and report blocked. Check the test-only
diff and worker evidence. Independently reproduce the assertion failure
with actual "Hello, Sam!" and expected "Welcome, Sam!" before proceeding.

Have Qwen preserve the test, correct only the implementation and verify
again after the last edit. Require separate structured completion after
the last tool result on each launch. Review the full diff and fresh
worker evidence. Independently reproduce the pass.

Stop on refusal, STOP, missing evidence or unexpected results. Confirm
worker exit and lock release after each launch. Report the trial separately.
No installs, configuration changes, consumer projects or publication.
```

## Assess an existing project

[Activate Handoff](#activate-the-skill). Name the profile if you have one. Otherwise
the supervisor can propose standalone options or a profile for review.

```text
Assess this checkout passively. Verify identity, branch, HEAD and
existing work. Review project instructions, the formatter, lint,
full QA and their side effects. Flag untrusted inputs.
Review only the named Handoff profile and its inherited defaults if
specified. Run Doctor with the intended options when available.

Flag possible instruction, launcher, trust and permission conflicts.
Ask before any personal configuration review. Use only nonsecret
evidence. Distinguish verified facts from untested access. Propose
one small change, acceptance criteria and who runs each check.
No project execution, edits, Git changes or inference. Stop for review.
```

## Configure Qwen-owned verification

```text
Review this project's formatter, lint and full QA commands.
Propose a private verification block and the files to protect.
After approval, save it in this project's profile and run doctor.
Confirm Qwen owns the checks and flag duplicates. Do not start inference.
```

Use [user guidance](configuration.md#where-to-put-recurring-decisions) for
shared habits and project guidance for local conventions. Put required
checks in `verification` so they stay out of investigations and inspection.
[Examples](../examples/README.md) cover Make and direct commands.

## Plan and review a milestone

Follow the export example to [compare designs](workflow.md#investigate-before-choosing-a-design),
[record a milestone](workflow.md#record-the-decision), [request a correction](workflow.md#authorize-and-supervise)
or [prepare publication](workflow.md#deliver-under-owner-control).

```text
Review the completed milestone against its original acceptance cases.
Inspect the full diff, new files and authorized QA evidence. Identify
untested boundaries, regressions and outstanding work. Report what
you can independently confirm. No edits, new checks, worker inference
or Git changes. Stop for my decision.
```

## First investigation

```text
Run one investigation of the agreed behavior.
I authorize worker inference within our agreed scope and budget.
Request findings with file references. No edits or validation commands.
Review the answer and check the working tree.
```

Investigation leaves native tools and permissions intact. Arrange any
required access restrictions in the client or operating system first.

## First implementation

[Activate Handoff](#activate-the-skill). Agree on the checkout, profile or standalone options, model, provider,
scope, verification and budget first. A disposable trial cannot establish
trust or native permissions here.

```text
Delegate the one approved change in this checkout.
I authorize inference and supervised development within the agreed
scope and budget. Preserve existing work. Have Qwen add the agreed
regression, implement the fix and run the approved verification plan,
including full QA after final edits. Stop and alert me on refusal.

Confirm which native edits and checks actually worked here. Review
the complete diff and evidence independently. Identify anything
unverified. No Git mutations, publication or configuration changes.
Stop after this assignment.
```

## Small bug fix

```text
Delegate the agreed final-page bug only. I authorize
inference under our agreed limits. Reproduce the missing record, add
a regression and preserve ordering. Run the approved QA plan. Review
the full diff and evidence. Stop before committing.
```

## Continue supervised work

```text
I authorize continued worker inference within our agreed limits.
Work through the approved backlog in order. Reuse verified findings,
review each change and group routine updates. Stop on blockers.
```

With [adaptive reasoning](configuration.md#optional-reasoning-effort)
enabled, you can leave effort selection to the supervisor. It keeps the same
request across parts and automatic repairs. If a separate follow-up
changes the nature of the work, it can reconsider within your approved
levels. An explicit selection takes precedence.

## Overnight scheduling target

```text
Continue approved development until 8 AM tomorrow, Chicago time.
```

Before an unattended session, the supervisor [checks the reachable backlog](../skill/SKILL.md#schedule-assignments)
and flags foreseeable gates while you can still resolve them.

With an agreed scope and time zone, “continue development until” sets a
[dispatch target](../skill/references/codex-waiting.md#schedule-the-next-assignment).
Finish early if the agreed work is complete or blocked. At the target,
stop dispatching and let productive work finish required QA and review
within existing limits. Record and defer any fresh correction batch.
Clarify ambiguous dates or limits before relying on extra time.

### Finish an underway milestone

```text
At 8 AM tomorrow Chicago time, start no new milestone. If the current
milestone is underway, I authorize its remaining approved assignments
and corrections through review. Hard stop by 9 AM Chicago time even if
incomplete. Respect all existing limits and stop on blockers.
```

Here 8 AM limits **starting milestones**. This explicitly permits new
batches for the active milestone after 8 AM. It does not extend any
batch or hard deadline. Without that permission defer fresh batches.

## Explicit hard deadline

```text
Continue the agreed work. Hard stop by 8 AM tomorrow
in my local time zone, even mid-assignment. Allow time for cleanup.
```

The supervisor resolves the date and zone. Each launch normally gets the
[remaining window](../skill/references/codex-waiting.md#resolve-and-preserve-the-deadline)
less a completion reserve, subject to stricter limits. A short estimate
does not shorten that window. Deadlines are [cooperative](safeguards.md).
No target overrides a hard limit, STOP or cancellation.

## Stop and resume

```text
Stop now. Cancel active work, verify cleanup, preserve partial edits
and record the checkpoint. Do not resume.
```

For convenient resource release, request a pause at the earliest safe
point. This can interrupt active work. To finish the current assignment,
say “Stop at the next validated checkpoint.” When ready to resume, give fresh authorization.

```text
I authorize resuming supervised development and worker inference
within our agreed limits on the same checkout and branch. Continue
the interrupted item only. Verify the checkpoint, retained edits and outstanding
validation before launching. Stop if the checkout has changed unexpectedly.
```

A resume keeps the same development batch, item numbers and accepted
count. Ask for a new batch to start again at `#0`. Preparation,
review and verification alone do not consume item numbers.

<!-- pyml disable-next-line MD033 -->
<a id="what-codex-reports"></a>

## What the supervisor reports

The supervisor briefs you on the plan or retained progress, announces items and
relays blockers and refusals immediately. Each independent acceptance gets
its own [update with metrics](../skill/SKILL.md#report-assignment-outcomes),
including the last one. After final verification, the separate
[session summary](faq.md#cost-and-speed) groups attempts by item and
preserves significant gaps. Expect a summary even after a stop if
the supervisor can still respond. Ask separately for diagnostics or recommendations.

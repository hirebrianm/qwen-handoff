# Prompts for your coding assistant

<!-- pyml disable-next-line MD033 -->
<a id="prompts-for-codex"></a>

**New here?** [Start in chat](getting-started.md#guided-setup).
**Something went wrong?** [Get help](diagnostics.md#ask-for-help-in-chat).
Both work before you install Handoff.

- **Set up** · [Check my assistant](supervisors.md#before-installing) ·
  [Install Qwen Code](getting-started.md#3-install-the-applications) ·
  [Install Handoff in Codex](installation.md#guided-installation-with-codex)
- **Models** · [Connect a model](providers.md#connect-in-chat) · [Find the ID](#find-my-model-id)
- **Try it** · [Activate Handoff](#activate-the-skill) · [Check readiness](#read-only-readiness) ·
  [Run a trial](#disposable-compatibility-trial)
- **Projects** · [Onboard an existing project](onboarding.md#onboard-an-existing-project) ·
  [Start a new project](onboarding.md#start-a-new-project) · [Choose improvements](onboarding.md#choose-the-next-step) ·
  [Checks and profiles](#configure-qwen-owned-verification) ·
  [Run Doctor](diagnostics.md#project-preflight)
- **Develop** · [Plan](workflow.md#investigate-before-choosing-a-design) ·
  [Investigate](#first-investigation) · [Implement](#first-implementation) · [Fix a bug](#small-bug-fix) ·
  [Correct](workflow.md#focused-correction) · [Review](#plan-and-review-a-milestone) ·
  [Deliver](workflow.md#deliver-under-owner-control)
- **Supervise** · [Continue](#continue-supervised-work) · [Overnight](#overnight-scheduling-target) ·
  [Deadline](#explicit-hard-deadline) · [Stop or resume](#stop-and-resume) ·
  [Recover](diagnostics.md#operator-recovery) · [Reports](#what-the-supervisor-reports)
- **Updates** · [Check now](#check-or-upgrade-handoff) · [Upgrade](#upgrade-with-approval) ·
  [Automatic checks](#automatic-checks) · [Missing notices](diagnostics.md#release-notices)
- **Maintenance** · [Repair](#repair-an-installation) · [Roll back](#roll-back-handoff) ·
  [Uninstall](#uninstall-handoff)

Use your own words or copy a message into your **AI coding assistant**.
Start setup, troubleshooting and repairs in ordinary chat. For delegated
work, [activate Handoff](#activate-the-skill) and agree on the project, model,
provider, data, scope, checks and budget before granting permission.
Prompts that refer to agreed work continue that conversation.
In a new chat, confirm the plan and permissions first.

## Activate the skill

A skill gives your assistant instructions for a task. After installation,
open a fresh chat. In Codex, type `$qwen-handoff`, select the skill and
add your request in the **same message**. Try the [readiness check](#read-only-readiness)
first. If the skill isn't listed, [check the installation](#repair-an-installation).

For experimental hosts check the documented invocation for
[Antigravity](supervisors.md#antigravity), [Claude Code](supervisors.md#claude-code)
or [Copilot CLI](supervisors.md#github-copilot-cli). Confirm actual
activation. A name in prose may do nothing. Complete the [experimental controls](supervisors.md#prove-supervision)
before any live trial on a new host. Always agree on access, provider,
data, budget and scope before delegating.

## Read-only readiness

Open a fresh conversation with the [setup details](installation.md#keep-for-your-next-conversation).
[Activate the skill](#activate-the-skill). This assessment can precede project selection.

```text
Check Qwen Handoff readiness without a project. Ask before
local access. Use only approved nonsecret details. No
writes, client launches or inference.

Verify the install against trusted source if available.
Check version, registration, discovery and prerequisites.
Identify the Qwen Code launcher and check its version and
required headless options from trusted package files.

Ask separately before checking wrappers or personal
settings. Skip credentials, environment files, memories,
history and projects. Separate configured values from
observed behavior.

Report Verified, Warning, Blocker and Unverified findings
with evidence and a next step.
```

Compare with the [sample report](diagnostics.md#readiness-before-choosing-a-project).
[Resolve blockers](diagnostics.md#ask-for-help-in-chat) before
[preparing the trial](#disposable-compatibility-trial).

## Find my model ID

Use the **exact ID** for the model selected in Qwen Code.
If the name is `My coding model` and the ID is `gpt-5.4-mini`,
enter **`gpt-5.4-mini`**. Never paste a key.

[No model yet?](providers.md#connect-in-chat) If you have one but
can't find its ID, ask in chat even before installing Handoff.

```text
Help me find the model ID to give Qwen Handoff.
https://github.com/hirebrianm/qwen-handoff/blob/main/docs/providers.md

Ask which service or local server I use with Qwen Code.
Guide me to the selected entry. Show me how to tell
the exact ID from a display name, URL or secret key.

Use only nonsecret details I share. No settings access,
commands or provider contact.
```

[Confirm the selected provider](providers.md#check-the-effective-route),
then [install and check Handoff](getting-started.md#5-install-and-check-handoff).

## Disposable compatibility trial

Review the [expected results](tutorial.md#short-compatibility-trial).
Start a separate conversation with the [setup details](installation.md#keep-for-your-next-conversation)
and [activate the skill](#activate-the-skill). First prepare without launching a worker.

```text
Help me prepare the short Qwen Handoff greeting trial.
Ask before local access. Help me locate my verified source
and review its docs/tutorial.md with me. Stop if missing.

Confirm launcher, Python path, provider, model ID, data,
costs and one overall deadline. Explain setup and cleanup.
No writes or worker requests. Wait for my approval.
```

**Only send the next message if you approve the plan.** It authorizes
up to two Qwen Code launches, which can incur charges, and a temporary Git project.
You can stop by saying [“Stop now.”](#stop-and-resume)

```text
I approve the reviewed short greeting trial only. I
authorize a private two-file checkout, one local baseline
commit, temporary evidence, independent checks and trial
cleanup after review.

I authorize Qwen Code inference for one item within our
budget and deadline. Two launches at most. No automatic
repairs. Run passive assessment and standalone Doctor.
Require one passing baseline test. Put the tutorial's full
test command in both briefs, never in --check.

Have Qwen change only the test to expect "Welcome, Sam!" and
report blocked. Verify the diff and reproduce the failure
with actual "Hello, Sam!" yourself.

Have Qwen keep the test, fix only the implementation and
retest after the last edit. Review all changes and
independently confirm the pass.

Require separate structured completion after tools, fresh
evidence, exit and lock release each time. Stop on refusal,
STOP, missing evidence or surprises. Report separately. No
installs, settings changes, real projects or publication.
```

After both results are verified, [prepare your project](onboarding.md#prepare-a-project-in-chat)
in a fresh conversation.

## Assess an existing project

[Copy the project onboarding prompt](onboarding.md#onboard-an-existing-project).
Your assistant will ask about your goal and request permission for a
read-only review. If you already have a [readiness report](onboarding.md#example-project-readiness-review),
[choose your next step](onboarding.md#choose-the-next-step) without repeating discovery.

## Configure Qwen-owned verification

A profile saves choices privately for one checkout. You can skip it
and include checks in the assignment. After [assessment](#assess-an-existing-project),
ask for either route. For a new profile, use the [private setup](configuration.md#trusted-profiles).

```text
Help me choose checks for the project we assessed.
Ask before local access or commands. Review formatting,
lint, tests, build and side effects. Separate Qwen Code's
tasks from supervisor checks. Flag duplicate work and
files to protect.

Offer a one-time plan or a private profile. If I choose a
profile, confirm the checkout identity, model and launcher.
Preview private setup and the proposed verification plan.
Wait for explicit approval before creating or editing files.
Preserve existing settings. No project execution,
Git changes or worker requests.
```

[Check the plan with Doctor](diagnostics.md#project-preflight), then
[draft the first assignment](onboarding.md#begin-supervised-work).
For [private project profiles](configuration.md#optional-reasoning-effort),
ask “Help me choose fixed or adaptive reasoning for this profile.
Ask before inspection. Check support, guide me through private settings
and preview the change. Wait for approval before editing.”
The client or provider may ignore the requested effort.

Use [user guidance](configuration.md#where-to-put-recurring-decisions) for
shared habits and project guidance for local conventions. Put required
checks in `verification` so they stay out of investigations and inspection.
[Examples](../examples/README.md) cover Make and direct commands.

## Plan and review a milestone

Continue in the chat where you agreed on the milestone.
Follow the export example to [compare designs](workflow.md#investigate-before-choosing-a-design),
[record a milestone](workflow.md#record-the-decision), [request a correction](workflow.md#focused-correction)
or [prepare publication](workflow.md#deliver-under-owner-control).

```text
Review the completed milestone against its original
acceptance cases. Inspect the full diff, new files and
authorized QA evidence. Identify untested boundaries,
regressions and outstanding work. Report what you can
independently confirm. No edits, new checks, worker
inference or Git changes. Stop for my decision.
```

## First investigation

[Activate Handoff](#activate-the-skill) after you agree on scope and access.

```text
Run one investigation of the agreed behavior. I authorize
worker inference within our agreed scope and budget. Request
findings with file references. No edits or validation
commands. Review the answer and check the working tree.
```

Investigation leaves native tools and permissions intact. Arrange any
required access restrictions in the client or operating system first.

## First implementation

[Activate Handoff](#activate-the-skill). Agree on the checkout, profile or standalone options, model, provider,
scope, verification and budget first. A disposable trial cannot establish
trust or native permissions here.

```text
Delegate the one approved change in this checkout. I
authorize inference and supervised development within the
agreed scope and budget. Preserve existing work. Have Qwen
add the agreed test, make the change and run the approved
verification plan, including full QA after final edits. Stop
and alert me on refusal.

Confirm which native edits and checks actually worked here.
Review the full diff and evidence independently. Identify
anything unverified. No Git mutations, publication or
configuration changes. Stop after this assignment.
```

To review edits before testing, replace the verification request with
“Use an inspection pass. Defer formatting and tests until I review
the edits. Stop for my approval.” This can change files. [Finish verification](validation.md)
before accepting the change.

## Small bug fix

[Activate Handoff](#activate-the-skill) and substitute your own bug and expected result.

```text
Delegate the agreed final-page bug only. I authorize
inference under our agreed limits. Reproduce the missing
record, add a regression and preserve ordering. Run the
approved QA plan. Review the full diff and evidence. Stop
before committing.
```

## Continue supervised work

Adapt these examples to your authorized plan. Confirm the
date, time zone and budget first. A time limit alone grants no permission
to launch a worker, commit changes or publish.

```text
I authorize continued worker inference within our agreed
limits. Work through the approved backlog in order. Reuse
verified findings, review each change and group routine
updates. Stop on blockers.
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
At 8 AM tomorrow Chicago time, start no new milestone. If
the current milestone is underway, I authorize its remaining
approved assignments and corrections through review. Hard
stop by 9 AM Chicago time even if incomplete. Respect all
existing limits and stop on blockers.
```

Here 8 AM limits **starting milestones**. This explicitly permits new
batches for the active milestone after 8 AM. It does not extend any
batch or hard deadline. Without that permission defer fresh batches.

## Explicit hard deadline

```text
Continue the agreed work. Hard stop by 8 AM tomorrow
in my local time zone, even mid-assignment.
Allow time for cleanup.
```

The supervisor resolves the date and zone. Each launch normally gets the
[remaining window](../skill/references/codex-waiting.md#resolve-and-preserve-the-deadline)
less a completion reserve, subject to stricter limits. A short estimate
does not shorten that window. Deadlines are [cooperative](safeguards.md).
No target overrides a hard limit, STOP or cancellation.

## Stop and resume

```text
Stop now. Cancel active work, verify cleanup, preserve
partial edits and record the checkpoint. Do not resume.
```

For convenient resource release, request a pause at the earliest safe
point. This can interrupt active work. To finish the current assignment,
say “Stop at the next validated checkpoint.” When ready to resume, give fresh authorization.

```text
I authorize resuming supervised development and worker
inference within our agreed limits on the same checkout and
branch. Continue the interrupted item only. Verify the
checkpoint, retained edits and outstanding validation before
launching. Stop if the checkout has changed unexpectedly.
```

A resume keeps the same development batch, item numbers and accepted
count. Only preparation for a new plan uses `#0`. Review and verification
alone consume no item numbers. Standalone investigations keep `RESEARCH`
through resumption and final review.

<!-- pyml disable-next-line MD033 -->
<a id="what-codex-reports"></a>

## What the supervisor reports

The supervisor briefs you on the plan or retained progress, announces items and
relays blockers and refusals immediately. Each independent acceptance gets
its own [update with metrics](../skill/SKILL.md#report-assignment-outcomes),
including the last one. After final verification, the separate
[session summary](faq.md#cost-and-speed) groups attempts by item and
preserves significant gaps. Expect a summary even after a stop if
the supervisor can still respond. For more detail, ask “Using only this
session’s approved evidence, explain time spent on corrections, available
token counts and any gaps. No new runs or model requests.”

## Check or upgrade Handoff

**Check only.** With the [v0.1.2 helper](installation.md#keeping-qwen-handoff-up-to-date),
[activate the skill](#activate-the-skill) outside active work. This permits
a GitHub lookup even if automatic checks are off. A successful lookup
can record the release locally. [Troubleshoot offline](diagnostics.md#release-notices).

```text
Check for Qwen Handoff updates.
Use the installed skill's manual check only. I approve its
GitHub lookup and local notice record. Stop if unavailable.
No upgrade or worker launch.
```

**On an older release?** Use ordinary chat for a comparison.

```text
Compare my Qwen Handoff installation with the latest
stable release. I approve this public lookup.
https://github.com/hirebrianm/qwen-handoff/releases/latest

Ask before local inspection. Report both versions and
flag private builds or unknown sources. Say if the
lookup fails. No installs, writes or worker requests.
```

### Example upgrade conversation

**Unreleased.** The next release adds an offer when a manual check finds
a newer stable version. On v0.1.2 you can already ask for an
[upgrade preview](#upgrade-with-approval) yourself. Weekly notices invite
you to ask later and never pause development for a decision.

This example illustrates the new guidance using a past version comparison.
It assumes access for the check and subsequent review is already permitted.

> **You** · Check for Qwen Handoff updates. Don't install anything.
>
> **Assistant** · 🟡 Qwen Handoff v0.1.2 is available.
>
> Installed v0.1.1 (source revision unverified) · Latest stable v0.1.2 ·
> [Release notes](https://github.com/hirebrianm/qwen-handoff/releases/tag/v0.1.2)
>
> Would you like me to prepare an upgrade? I'll verify the release, check
> for active workers, preserve your settings and rollback options, and
> show you the changes before installation.
>
> **You** · Please update.
>
> **Assistant** · I verified both sources and the installation. No workers
> or checkout locks are active. The rollback slot is free.
>
> The installer would replace the managed files, add the weekly update
> checker and save v0.1.1 for rollback. Weekly GitHub checks are on by
> default. Your settings, profiles and registration can stay as they are.
> Do you approve installing v0.1.2?
>
> **You** · Yes, install the previewed upgrade.

“Yes” to preparation lets your assistant review the upgrade. Only approval
of the preview permits installation. Ask “What's new?” for release details
or say “Not now” to finish without changing your preferences. For just the
comparison, add “Results only” to your check.

### Upgrade with approval

You can use this in ordinary chat, including with older installations.
Ask for the plan first. The [manual procedure](installation.md#upgrade-rollback-and-removal)
covers the same preview and verification steps.

```text
Plan a Qwen Handoff upgrade to the latest stable release.
https://github.com/hirebrianm/qwen-handoff/releases/latest

Ask before local access, commands or staging files.
Identify my installation, registration and source.
Flag private builds and uncertainty. Verify the stable
tag, commit, VERSION, source and available integrity
evidence. Explain prerequisites, migrations and work at risk.

Check workers and checkout locks across hosts and installations.
Stop if busy, unsure or the rollback slot is occupied. Never discard or
overwrite a backup. Preserve profiles, settings, evidence,
registration and the old installer.

Use the verified release's guide and installer to check
status and preview the upgrade. Explain changes and recovery.
Wait for explicit approval.

Recheck idle status, backups and source. Back up the
installation, settings and registration privately.
Apply only the agreed upgrade. Verify status and files
against source. Guide me through fresh discovery. Preview
rollback and explain settings recovery. No worker requests
or publication.
```

## Automatic checks

Qwen Handoff v0.1.2 checks at most weekly during authorized
development setup. To [change the setting](configuration.md#automatic-release-checks),
start in ordinary chat. Say “enable” instead of “disable” to turn it back on.

```text
Help me disable automatic Qwen Handoff update checks offline.
Ask before local access. Use the verified local source's
docs/configuration.md. Check for scripts/updates.py and
older installations sharing my user settings. Stop if
unsupported, uncertain or unsafe for another installation.

Show only the proposed check_for_updates change and its
effect. Keep secrets and other settings private.
Wait for approval, then apply only that preference using
the documented private setup and verify it offline.
No network access, project changes or worker requests.
```

## Repair an installation

Start here if setup stopped midway or your assistant cannot find Handoff.
Use ordinary chat. For a login or model error, [diagnose it first](diagnostics.md#ask-for-help-in-chat).

```text
Help me diagnose my Qwen Handoff installation.
Use this overview to identify the relevant checks.
https://github.com/hirebrianm/qwen-handoff/blob/main/docs/installation.md

Ask before local access or commands. Check for workers
across hosts. Stop if busy or ownership is uncertain.
Verify source, status, registration, backups and staging
files. Use the guide and installer matching my copy
for any repair.

Explain what failed. Preview the smallest supported repair
and how to undo it. Wait for approval. Never patch managed
files, overwrite unknown files, bypass verification or
discard backups.

Recheck idle status. Make only the agreed repair and verify
status. Guide me through fresh discovery. No worker requests,
settings changes or publication.
```

If the files verify but the skill is missing, check
[registration](installation.md#private-installation-and-discovery)
before replacing anything.

## Roll back Handoff

**Rollback consumes the backup and removes the version it replaces.**
Use ordinary chat outside active work. [Review the manual steps](installation.md#upgrade-rollback-and-removal).

```text
Plan a Qwen Handoff rollback. Use this overview.
https://github.com/hirebrianm/qwen-handoff/blob/main/docs/installation.md

Ask before local access or commands. Verify the target and
the installer that understands both versions. Check all
hosts for active work. Stop on activity, uncertainty or a
failed preview. Preview rollback and show which version will
be restored, what will be removed and any settings that need
a separate migration. Compare both copies to trusted source
even if version numbers match.

Wait for explicit approval. Recheck the plan and idle state.
Preserve separate private copies of both versions and
configuration before applying. Verify the restored files,
status and discovery. No settings edits or worker launches.
```

## Uninstall Handoff

**Keep your settings and work.** Use ordinary chat outside active work.
[Review what stays on disk](installation.md#upgrade-rollback-and-removal).

```text
Plan removal of Qwen Handoff only. Use this overview.
https://github.com/hirebrianm/qwen-handoff/blob/main/docs/installation.md

Ask before local access or commands. Verify the installation,
matching installer and registration. Check for active
workers across hosts and shared use.
Stop if shared, busy or unsure. Preview uninstall.
Show what will be removed and what will stay.

Wait for explicit approval. Recheck the target and idle
state. Back up the verified installation and registration
privately. Preserve existing backups. Apply only the
approved removal. Confirm status says not installed. Remove
only an approved registration still pointing to that target.
Help me verify removal in a fresh chat. Preserve Qwen Code,
projects, profiles, settings and evidence. No worker launch.
```

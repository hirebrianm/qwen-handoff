# Qwen Handoff

![Qwen Handoff — Supervised AI-Assisted Development](docs/assets/qwen-handoff-social.png)

**Spend more time building software and less time juggling AI tools and usage limits.**

Plan a change, follow the work and review the result in one conversation.
With this open-source skill, your AI supervisor delegates implementation
and testing to **Qwen Code**, then independently reviews the changes
against your requirements. Keep your existing tools and use a compatible
local or hosted model. Delegating repeated edits and tests can stretch
your supervisor allowance. Hosted inference may cost extra.

**[Getting Started](docs/getting-started.md)** ·
[Guide me in chat](docs/getting-started.md#guided-setup) ·
[Model ID](docs/providers.md) ·
[Install](#install-with-codex) · [Manual setup](docs/installation.md) ·
[Trial](docs/prompts.md#disposable-compatibility-trial)

**Codex is the only operationally verified supervisor.** Qwen Code is
required and can use models outside the Qwen family.
[Evaluating another supervisor?](docs/architecture.md#evaluate-a-supervisor)

## Why Qwen Handoff?

- **Spend less time switching tools.** Your supervisor turns your decisions into
  assignments, passing along relevant code patterns, constraints and checks
  so you don't have to repeat the brief or relay test results.
- **Keep an approved plan moving.** The supervisor sequences assignments, flags
  blockers and carries verified findings into corrections. After an
  interruption, it can review retained changes and resume from a checkpoint.
- **Get an independent review.** The supervisor checks the diff and test evidence
  against your requirements and architecture before accepting each change,
  even when every test passes.
- **Manage inference costs.** Optional [adaptive reasoning](#adaptive-reasoning)
  lets the supervisor match effort to complexity and uncertainty. Reports show
  available token counts, throughput and time spent on corrections.

### One overnight session

On [GoBigO](https://github.com/hirebrianm/gobigo), Codex supervised 37 Qwen Code
runs on a local model, including 20 corrections. It independently accepted
17 assignments. The session completed six milestones (M24–M29) and
produced 17 local commits.

| Measure | Result |
| --- | --- |
| Elapsed time | 08:02:55 |
| Qwen execution | 07:32:13 (93.6%) |
| Reported generated tokens | 1,181,503 |
| Weekly Codex allowance remaining | 96% → 94% |

Three of 1,642 successful requests lacked usage data. The allowance
readings are rounded and may reflect concurrent account activity.
These figures describe one session and don't establish cost savings.

## Install with Codex

You'll need Codex with skill support, Git, a local filesystem with directory
locking and Python 3.10+ on Linux or 3.13+ on macOS. Handoff uses
the Python standard library. Qwen Code needs [access to a model](docs/providers.md) before delegation.

Copy this into Codex for the latest stable release. Prefer the terminal?
Follow [manual installation and maintenance](docs/installation.md).

```text
Install the latest published stable Qwen Handoff from
https://github.com/hirebrianm/qwen-handoff/releases/latest
for my Codex user.
Verify the repository and stable tag. Fetch the tagged source, confirm
its commit and VERSION, and check available integrity evidence for it.
If no stable release exists or verification fails, stop and explain.

Check prerequisites, existing installs, registrations and active workers.
Stop if workers are active. Preserve settings, profiles, permissions and
backups. Ask before upgrading or resolving conflicts.
Use the release's installation guide. Preview the supported installer,
apply it to a private destination and verify status and installed files
against the source. Keep one supported Codex registration.
Verify fresh discovery and version, or explain any restart still needed.
Show me how to request a read-only readiness check.
Retain the verified source for maintenance. Do not inspect personal
configuration or consumer projects, change Qwen Code or start inference.
```

## Check readiness

In a fresh Codex conversation, ask for this optional check. You can do
it before choosing a project or installing [Qwen Code](docs/qwen-code.md).

```text
Use $qwen-handoff for a read-only readiness assessment without a project.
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

See a [sample report](docs/diagnostics.md#readiness-before-choosing-a-project).
To try delegation without granting access to an existing project,
[configure Qwen Code](docs/qwen-code.md) and explicitly authorize inference
for the [two-file trial](docs/tutorial.md#short-compatibility-trial).
Qwen changes a test to make it fail, then fixes the implementation.
Codex independently verifies both results. Native permissions and hooks
still apply in the disposable checkout.

## Delegate your first change

[Assess a Git checkout](docs/prompts.md#assess-an-existing-project) with
an initial commit. Agree on scope, model, provider, access and checks, then
[authorize inference and one change](docs/prompts.md#first-implementation).

> Use $qwen-handoff to reject duplicate usernames during signup. Add a
> regression test and run the agreed checks.

Keep your [quality assurance (QA) workflow](examples/README.md) in any language,
with or without Make. Specify checks in the assignment or use
[private project profiles](docs/configuration.md) to select a different
approved model and verification plan for each checkout.

Qwen handles formatting, lint and in-scope fixes, then runs full QA directly
after the final edit of each attempt. Codex reviews the diff and evidence
before acceptance and can run one approved final QA and build per session.

<!-- pyml disable-next-line MD033 -->
<p align="center">
  <a href="docs/assets/qwen-handoff-in-action.png">
    <img src="docs/assets/qwen-handoff-in-action.png" width="800"
         alt="Codex delegates to Qwen, spots a defect after QA passes, requests a fix and independently accepts it.">
  </a><br>
  <em>GoBigO (reconstructed) · Developer QA passed. Independent review caught a missed requirement that Qwen fixed.</em>
</p>

Follow [one feature from discussion through delivery](docs/workflow.md)
or browse the [copyable prompts](docs/prompts.md).

### Adaptive reasoning

Ordinary delegation uses Qwen Code's defaults. To [enable effort selection](docs/configuration.md#optional-reasoning-effort)
for private development, configure Qwen Code in a trusted checkout.
In the private project profile, name the model and list its approved levels
from lowest to highest. Depending on model and provider support, you might
approve `low, medium, high` for one model and `low, high, xhigh` for another.

Codex chooses the lowest approved level likely to succeed given the
evidence. It might request `high` to fix a race between writers, then
`low` to correct a misquoted error message in the docs. It can reassess
a separate correction or recovery when the work changes. Lower effort
can save inference time if the model honors it. Updates and reports show
**requested** effort. The client or provider can override or ignore it.

## Continue an agreed plan

Once you've authorized the work, tell Codex where to stop.

- **Milestone.** “Use $qwen-handoff to work through the approved backlog
  in order. Stop after the current milestone passes review.”
- **Overnight.** “Continue the approved plan until 8 AM tomorrow, Chicago time.”
- **Resume.** “Resume the interrupted assignment on the same checkout and
  branch. Verify the checkpoint and retained edits first.”

At the [8 AM scheduling target](docs/prompts.md#overnight-scheduling-target),
Codex stops launching new batches. Active work can finish QA and review
within existing limits. Say **hard stop by 8 AM** to interrupt unfinished
work. Codex stops early if the work is complete or blocked.
[Resuming](docs/prompts.md#stop-and-resume) requires fresh authorization.

Each batch defaults to four hours including corrections and checks.
An explicit `--limit SECONDS` replaces that budget and overrides the
client's time setting. Preserve stricter limits.

Codex briefs you before dispatch and relays blockers and refusals immediately.
Updates show `#3/5` when the total is known or `#3` when it's open.
Corrections and recoveries keep the same item number. Resuming a plan
preserves the accepted count.

Each acceptance gets its own update. After final verification, the
[session summary](docs/faq.md#cost-and-speed) groups attempts by assignment
and shows elapsed time, Qwen's share, first-pass acceptance and available
Codex allowance readings. A host must be present to report.
Audio is off unless configured privately.

## What stays under your control

You choose the provider, model, scope and checks. Even when Qwen Code
uses a local model, Codex and client telemetry can still use the network.
A [hosted provider](docs/faq.md#choosing-a-workflow) can receive prompts,
source code and tool results. Handoff keeps private assignment records
and check logs outside the checkout.

Qwen Code controls native tools, permissions, hooks, approvals and retries.
Handoff uses the native `--append-system-prompt` option for a fixed
completion rule that survives conversational compaction.
An investigation requests findings and can still write. Review the baseline
and back up valuable work. Handoff locks the checkout against other Handoff
writers, tracks changes, manages the worker process and runs only approved
extra checks. Stopping preserves partial edits for review.

By default, the [inactivity safeguard](docs/safeguards.md#liveness-and-evidence)
checks for evidence of progress after 10 and 20 minutes of silence and
again before stopping at 30 minutes. After cleanup, Handoff can read
[existing Qwen Code 0.32.0 measurements](docs/cli.md#native-measurements)
and extract compaction metadata from the worker's protected session file.
On STOP it skips that file. See [measurement limits](docs/cli.md#context-evidence)
and [optional client tuning](docs/qwen-code.md#optional-tuning-for-qwen-code-0320).

## Guides

- [Getting Started](docs/getting-started.md), [models and providers](docs/providers.md)
  and [Qwen Code requirements](docs/qwen-code.md)
- [Recommended workflow](docs/workflow.md), [prompts](docs/prompts.md) and [tutorial](docs/tutorial.md)
- [Project onboarding](docs/onboarding.md) and [validation](docs/validation.md)
- [Profiles and native permissions](docs/configuration.md),
  [installation, upgrade and rollback](docs/installation.md)
- [CLI](docs/cli.md), [operating skill](skill/SKILL.md),
  [architecture](docs/architecture.md) and [supervisor compatibility](docs/architecture.md#supervisor-compatibility)
- [Safeguards](docs/safeguards.md), [diagnostics](docs/diagnostics.md)
  and [provider and cost questions](docs/faq.md)
- [Contributor setup](docs/development.md), [branch management](docs/development.md#branch-management),
  [project instructions](AGENTS.md) and [CI](docs/ci.md)
- [Release notes](docs/release-notes.md), [changelog](CHANGELOG.md)
  and [release checklist](docs/release.md)

## Project status

Version 0.1.1. The development branch may include [unreleased changes](CHANGELOG.md#unreleased).
GitLab is authoritative. GitHub is the public mirror.
Feedback on installation, client compatibility and recovery is welcome.
This independent project has no affiliation with or endorsement from
OpenAI or the Qwen team.

## License

Copyright 2026 Brian McGowan

Qwen Handoff is licensed under the [Apache License 2.0](LICENSE).
The installer includes the license with the skill.

SPDX-License-Identifier: Apache-2.0

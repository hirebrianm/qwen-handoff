# Qwen Handoff

![Qwen Handoff — Codex delegates. Qwen codes. Codex reviews.](docs/assets/qwen-handoff-social.png)

**Spend more time building software and less time juggling AI tools and usage limits.**

Plan a change, follow its progress and review the result in one Codex
conversation. Qwen Handoff is a lightweight, open-source Codex skill
that delegates implementation and testing to Qwen Code. Use your existing
local model or a [compatible hosted provider](docs/providers.md).

[Install with Codex](#install-with-codex) · [Manual installation](docs/installation.md)

## Why Qwen Handoff?

- **Stretch your Codex allowance.** Let Qwen Code handle repeated edits
  and test runs. That can leave more room for design and review before
  you reach your subscription limits.
- **Spend less time switching tools.** Codex turns your decisions into
  assignments, passing along relevant code patterns, constraints and checks
  so you don't have to repeat the brief or relay test results.
- **Keep an approved plan moving.** Codex sequences assignments, flags
  blockers and carries verified findings into corrections. After an
  interruption, it can review retained changes and resume from a checkpoint.
- **Get an independent review.** Codex checks the diff and test evidence
  against your requirements and architecture before accepting each change,
  even when every test passes.
- **Manage inference costs.** Optional [adaptive reasoning](#adaptive-reasoning)
  lets Codex match effort to complexity and uncertainty. Reports show
  available token counts, throughput and time spent on corrections.

### One overnight session

On GoBigO, Codex supervised 37 Qwen Code runs on a local model, including
20 corrections. It independently accepted 17 assignments. The session
completed six milestones (M24–M29) and produced 17 local commits.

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
locking and Python 3.10+ on Linux or 3.13+ on macOS. Before delegating,
have a [configured Qwen Code client](docs/qwen-code.md), a model with
tool support and a Git project with an initial commit. The supervisor
uses the Python standard library.

Copy this into Codex. It targets published stable releases only.

```text
Install the latest published stable Qwen Handoff from
https://github.com/hirebrianm/qwen-handoff for my Codex user.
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
To try the client without touching a real project, separately authorize
the [disposable greeting trial](docs/prompts.md#disposable-compatibility-trial).
It uses two files from the verified source and Python's standard library.
No additional Python packages or build tools are needed.

## Delegate your first change

[Assess the intended checkout](docs/prompts.md#assess-an-existing-project)
and review the proposed scope, model, provider, access and checks.
Then [authorize one small assignment](docs/prompts.md#first-implementation).
This is where you can confirm actual project permissions.

Qwen handles formatting, lint and in-scope fixes, then runs full QA
directly after final edits on each development attempt. Put checks in the assignment
or edit [private verification instructions](docs/configuration.md#validation-compatibility)
without reinstalling. See [Python, Go and non-Make examples](examples/README.md).
A worker report is a claim. Codex checks the evidence before acceptance
and can run one approved final QA and build for the whole session.

<!-- pyml disable-next-line MD033 -->
<p align="center">
  <a href="docs/assets/qwen-handoff-in-action.png">
    <img src="docs/assets/qwen-handoff-in-action.png" width="800"
         alt="Codex delegates to Qwen, spots a defect after QA passes, requests a fix and independently accepts it.">
  </a><br>
  <em>GoBigO (reconstructed) · Developer QA passed. Independent review caught a missed requirement that Qwen fixed.</em>
</p>

### Adaptive reasoning

For private development, you choose the model and approve an ordered
set of effort levels. Codex selects the lowest level likely to succeed
given the complexity, uncertainty and available evidence.

For example, Codex might request `high` to fix a race between two writers.
If review finds only a misquoted error message in the docs,
it can request `low` for that correction. Codex can reassess a separate
correction or recovery when the work changes. QA and review still apply.

This can save inference time on a local model if it honors the request.
Progress updates and performance reports show the **requested** effort.
The client or provider can override or ignore it.
[Optional setup](docs/configuration.md#optional-reasoning-effort)
requires a private project profile and compatible Qwen Code settings
in a trusted checkout. Skip it to keep native defaults.

## Continue an agreed plan

> Use $qwen-handoff to continue development until 8 AM tomorrow.

With an agreed scope and time zone, this sets a scheduling target. Codex
reports early if the agreed work finishes or cannot proceed. At the
target it stops dispatching and lets productive work reach a validated
checkpoint within existing limits. Say **hard stop by 8 AM** to interrupt
incomplete work too. Each batch defaults to four hours including corrections
and checks. An explicit `--limit SECONDS` replaces that budget and overrides
the client's time setting. Preserve any stricter limit.
See [prompts for time limits, STOP and resume](docs/prompts.md).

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

Qwen Code chooses permissions, native tools, hooks, approvals and retries.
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

- [Project onboarding](docs/onboarding.md) and [validation](docs/validation.md)
- [Profiles and native permissions](docs/configuration.md),
  [installation, upgrade and rollback](docs/installation.md)
- [CLI](docs/cli.md), [operating skill](skill/SKILL.md)
  and [architecture](docs/architecture.md)
- [Safeguards](docs/safeguards.md), [diagnostics](docs/diagnostics.md)
  and [provider and cost questions](docs/faq.md)
- [Contributor setup](docs/development.md), [branch management](docs/development.md#branch-management),
  [project instructions](AGENTS.md) and [CI](docs/ci.md)
- [Release notes](docs/release-notes.md), [changelog](CHANGELOG.md)
  and [release checklist](docs/release.md)

## Project status

Version 0.1.1. GitLab is authoritative. GitHub is the public mirror.
Feedback on installation, client compatibility and recovery is welcome.
This independent project has no affiliation with or endorsement from
OpenAI or the Qwen team.

## License

Copyright 2026 Brian McGowan

Qwen Handoff is licensed under the [Apache License 2.0](LICENSE).
The installer includes the license with the skill.

SPDX-License-Identifier: Apache-2.0

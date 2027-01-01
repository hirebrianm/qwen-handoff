# Qwen Handoff

![Qwen Handoff — Supervised AI-Assisted Development](docs/assets/qwen-handoff-social.png)

**Spend more time building software and less time juggling AI tools and usage limits.**

Qwen Handoff is an open-source skill for your AI coding assistant.
Plan a change, delegate it and review the result in one conversation.
Your assistant acts as the **supervisor** and independently reviews the work.
Qwen Code edits files and runs checks using a compatible local or hosted
model. **You decide what to build and what to accept.**

**Codex** is the only operationally verified supervisor. Using Antigravity, Claude Code
or GitHub Copilot CLI? [Check compatibility first](docs/supervisors.md#before-installing).

**[Set up Handoff](docs/getting-started.md#guided-setup)** · [Connect a model](docs/providers.md#connect-in-chat)

**[Onboard existing code](docs/onboarding.md#onboard-an-existing-project)** · [New project](docs/onboarding.md#start-a-new-project)

[Find model ID](docs/prompts.md#find-my-model-id) · [I'm stuck](docs/diagnostics.md#ask-for-help-in-chat) · [All prompts](docs/prompts.md)

**Start in chat.** Copy this setup request into your AI coding assistant.

```text
Help me set up Qwen Handoff.

Repository
https://github.com/hirebrianm/qwen-handoff

Getting Started
https://github.com/hirebrianm/qwen-handoff/blob/main/docs/getting-started.md

Guide me one step at a time.
If the guide is missing, use the README.
Check my assistant's compatibility first.
If unverified, stop before installing
and guide me through the capability check.

Ask what I've installed and configured.
Help me connect a model if needed.
Use the latest stable release and
follow its installation instructions.

Ask before local access or changes.
Keep credentials private.
Only send model requests via Qwen Code
with my explicit approval.
```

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
- **Manage inference costs.** Delegating repeated edits and tests
  can stretch your assistant's allowance. Hosted inference may cost extra.
  Optional [adaptive reasoning](#adaptive-reasoning)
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

Use the [guided installation prompt](docs/installation.md#guided-installation-with-codex)
or [install manually](docs/installation.md#manual-prerequisites). You'll need Git,
local directory locking and Python 3.10+ on Linux or 3.13+ on macOS.
Delegation requires Qwen Code and access to a model. You can use a
non-Qwen model. [Connect a model in chat](docs/providers.md#connect-in-chat) or
[ask for help finding its ID](docs/prompts.md#find-my-model-id).

## Check readiness

**Before first use**, review the
[weekly GitHub check](#keeping-qwen-handoff-up-to-date) and opt out if preferred.

Start a fresh assistant conversation and request a
[read-only check](docs/prompts.md#read-only-readiness). You can do this
before choosing a project. Then try the [disposable greeting example](docs/tutorial.md#short-compatibility-trial).
Watch a passing test fail for the right reason, then pass again after
the fix. The supervisor checks both results independently.

## Delegate your first change

[Review your project in chat](docs/onboarding.md#onboard-an-existing-project).
Keep your existing tools, agree on checks and budget, then
[authorize one change](docs/prompts.md#first-implementation).
For example, make an export return every page in order. A test that
counts rows can miss a duplicate record. Independent review should catch it.

Keep your [quality assurance (QA) workflow](examples/README.md), with or
without Make. Qwen Code runs full QA after the last edit of each development
part and attempt. The supervisor reviews the changes and evidence before
accepting an assignment. You control integration and publication.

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

By default, Qwen Code uses its own settings. With a private project profile
and compatible Qwen Code settings, you can [approve reasoning levels](docs/configuration.md#optional-reasoning-effort)
for a specific model. The supervisor requests the lowest level likely to
succeed and can reassess a separate correction. The client or provider
can override or ignore the request.

## Continue an agreed plan

[Continue](docs/prompts.md#continue-supervised-work) · [Work overnight](docs/prompts.md#overnight-scheduling-target) ·
[Stop now](docs/prompts.md#stop-and-resume)

A scheduling target stops new batches. A hard deadline also interrupts
active work. Each batch defaults to four hours including corrections
and checks. [Resume](docs/prompts.md#stop-and-resume) only with fresh authorization.

Expect a briefing, prompt alerts, an update for each acceptance and a
[session report](docs/faq.md#cost-and-speed) with available usage figures.
Reporting depends on an active supervisor. Standalone investigations show
`RESEARCH` after preparation. The supervisor can review
[longer findings privately](docs/cli.md#outcomes).

## What stays under your control

Choose the provider, model, scope and checks. Hosted inference can send
code and tool results to a provider. Even local inference leaves other
[network and privacy considerations](docs/providers.md#before-connecting).

Qwen Code controls tools, permissions, hooks, approvals and retries.
An investigation can still write. Back up valuable work. Handoff
[monitors the worker](docs/safeguards.md), locks out other Handoff writers
and keeps private records outside the project. Stopping preserves partial
edits for review.

## Keeping Qwen Handoff up to date

During authorized development setup, v0.1.2 checks GitHub for
stable releases by default, at most once a week. No background service,
project data, inference details or automatic upgrades. You can
[disable checks in chat](docs/prompts.md#automatic-checks) or
[check now](docs/prompts.md#check-or-upgrade-handoff). If you use v0.1.1 or earlier,
[upgrade to v0.1.2 or later](docs/prompts.md#upgrade-with-approval) to get notices.

**On v0.1.2?** If a check finds a newer release, say “Show me what would
change” to request a preview. The next release adds a
[guided upgrade offer](docs/prompts.md#example-upgrade-conversation) after
manual checks. You approve the preview before anything is installed.

[Repair](docs/prompts.md#repair-an-installation) · [Roll back](docs/prompts.md#roll-back-handoff) ·
[Uninstall](docs/prompts.md#uninstall-handoff)

## Guides

- [Getting Started](docs/getting-started.md), [models and providers](docs/providers.md)
  and [Qwen Code requirements](docs/qwen-code.md)
- [Recommended workflow](docs/workflow.md), [prompts](docs/prompts.md) and [tutorial](docs/tutorial.md)
- [Project onboarding](docs/onboarding.md) and [validation](docs/validation.md)
- [Profiles and native permissions](docs/configuration.md),
  [installation, upgrade and rollback](docs/installation.md)
- [CLI](docs/cli.md), [operating skill](skill/SKILL.md),
  [architecture](docs/architecture.md) and [assistant selection](docs/supervisors.md)
- [Safeguards](docs/safeguards.md), [troubleshooting](docs/diagnostics.md)
  and [provider and cost questions](docs/faq.md)
- [Contributor setup](docs/development.md), [branch management](docs/development.md#branch-management),
  [project instructions](AGENTS.md) and [CI](docs/ci.md)
- [Release notes](docs/release-notes.md), [changelog](CHANGELOG.md)
  and [release checklist](docs/release.md)

## Project status

Version 0.1.2. The development branch may include [unreleased changes](CHANGELOG.md#unreleased).
GitLab is authoritative. GitHub is the public mirror.
Feedback on installation, client compatibility and recovery is welcome.
This independent project has no affiliation with or endorsement from
OpenAI or the Qwen team.

## License

Copyright 2026 Brian McGowan

Qwen Handoff is licensed under the [Apache License 2.0](LICENSE).
The installer includes the license with the skill.

SPDX-License-Identifier: Apache-2.0

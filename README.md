# Qwen Handoff

![Qwen Handoff — Supervised AI-Assisted Development](docs/assets/qwen-handoff-social.png)

**Spend more time building software and less time juggling AI tools and usage limits.**

Qwen Handoff is an open-source skill you use inside your AI coding assistant.
Plan a change, delegate it and review the result in one conversation.

**You decide what to build and what to accept.** Your assistant acts as
the supervisor, coordinating work and independently reviewing changes.
Qwen Code edits the project and runs its checks using a compatible local
or hosted model.

**[Get started](docs/getting-started.md)** · [Guide me through setup](docs/getting-started.md#guided-setup) ·
[Find my model ID](docs/providers.md)

**Codex** is the only operationally verified supervisor.
[Antigravity, Claude Code and GitHub Copilot CLI](docs/supervisors.md)
are candidates for evaluation.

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
or [install manually](docs/installation.md#verify-the-source). You'll need Git,
local directory locking and Python 3.10+ on Linux or 3.13+ on macOS.
[Connect Qwen Code to a model](docs/providers.md) before delegating.
Qwen Code is required. The model can come from outside the Qwen family.

## Check readiness

**Before first use on the development branch**, review the
[weekly GitHub check](#keeping-qwen-handoff-up-to-date) and opt out if preferred.

Start a fresh assistant conversation and request a
[read-only check](docs/prompts.md#read-only-readiness). You can do this
before choosing a project. Then try the [disposable greeting example](docs/tutorial.md#short-compatibility-trial).
Watch a passing test fail for the right reason, then pass again after
the fix. The supervisor checks both results independently.

## Delegate your first change

[Prepare your project](docs/onboarding.md), agree on scope, checks and
budget, then [authorize one change](docs/prompts.md#first-implementation).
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

By default, Qwen Code chooses its own settings. For private development,
you can [approve reasoning levels](docs/configuration.md#optional-reasoning-effort)
for a specific model. The supervisor requests the lowest level likely to
succeed and can reassess a separate correction. The client or provider
can override or ignore the request.

## Continue an agreed plan

[Choose a stopping point](docs/prompts.md#continue-supervised-work).
A scheduling target stops new batches. A hard deadline also interrupts
active work. Each batch defaults to four hours including corrections
and checks. [Resume](docs/prompts.md#stop-and-resume) only with fresh authorization.

Expect a briefing, prompt alerts, an update for each acceptance and a
[session report](docs/faq.md#cost-and-speed) with available usage figures.
Reporting depends on an active supervisor.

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

**Unreleased.** During authorized session setup, Handoff checks GitHub for
stable releases by default, at most once a week. No background service,
project data, inference details or automatic upgrades. You can
[disable checks](docs/configuration.md#automatic-release-checks) or ask
“Check for Qwen Handoff updates.” Older installations need a
[manual upgrade](docs/installation.md#keeping-qwen-handoff-up-to-date) first.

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

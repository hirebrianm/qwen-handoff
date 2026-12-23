# Qwen Handoff

![Qwen Handoff — Codex delegates. Qwen codes. Codex reviews.](docs/assets/qwen-handoff-social.png)

## Why I built Qwen Handoff

I wanted to talk through software architecture with Codex, weigh the tradeoffs
and agree on a design. Once we had a plan, I wanted Codex to manage the
development cycle while using as little of my Codex allowance as possible.

In my setup, Codex breaks the plan into small, testable assignments. Qwen Code
uses a local model to write the code, run the project's checks and fix issues.
Qwen Handoff checks the reported QA result. Codex then reviews the
diff against the design and decides whether to accept the change or send it
back for another pass.

That lets me focus my time with Codex on design decisions and review. You can
use a local model or another compatible Qwen Code backend.

![GitHub Actions QA](https://github.com/hirebrianm/qwen-handoff/actions/workflows/qa.yml/badge.svg?branch=main)
[![Apache 2.0 license](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

I recommend documenting repeatable Make targets such as `make build`,
`make test` and `make qa`. Developers and AI workers can use the same
commands for development builds, QA builds and CI, making results easier
to reproduce. Projects without Makefiles can approve equivalent commands
directly.

**Release candidate.** Version 0.1.0-rc.6. Try a disposable project first.
Upgrading from RC5? Review the [approval and investigation changes](docs/release-notes.md).

Qwen Code uses its native search, editing and shell tools in your checkout.
Qwen Code selects its approval mode for every task, including investigations.
Handoff stops on a recognized refusal and alerts the active host for
immediate operator review. Requesting findings alone does not prevent edits.
For Make QA plans Qwen runs `make qa`, reads failures, fixes them and reruns QA. No Handoff
tool server or individual file grants are required. Give it an engineering brief and an approved project QA plan.
You can create and refine files in one assignment without listing every
path beforehand. Review [permissions and migration](docs/configuration.md#native-permissions-and-migration)
and back up valuable work first.

Handoff monitors tracked and nonignored files. For Make plans it checks
entry points and simple literal includes for changes. Add other [validation inputs](docs/validation.md)
to `protect`, including ignored files that determine whether QA passes.
Ordinary ignored build output can stay in the project.

Local inference keeps Qwen's model calls on your own infrastructure.
Compatible hosted services may offer a lower-cost option. Review costs,
data handling and tool support for your own setup.

```mermaid
flowchart TD
  H[Developer] --> C[Codex plans and reviews]
  C -->|Focused assignment or correction| S[Qwen Handoff]
  S --> Q[Qwen Code]
  Q <--> M[Local or hosted model]
  Q -->|Native tools| P[Consumer project]
  Q -->|Native make qa| V[Project QA]
  P --> V
  V -->|Diagnostics| Q
  S -->|Handoff for review| C
  C -->|Acceptance decision| H
```

## Quick start

1. Download and verify a [candidate source archive](docs/release.md)
   or clone the public mirror and verify the reviewed commit. Use macOS
   or Linux with Python 3.10+, Git and Codex. The tutorial
   additionally uses Python 3.11+, Make and a private Ruff installation.
   [Choose a provider and install Qwen Code](docs/providers.md).
   Verify [native shell permissions](docs/configuration.md#client-isolation)
   with client 0.30.6 before unattended work.
2. Follow the [guided tutorial](docs/tutorial.md) for private installation,
   skill discovery, isolated routing, passive assessment and a checkout-bound
   profile. Run doctor before the first assignment.
3. In a new conversation ask **Use $qwen-handoff for this project.**
   Name an existing profile when applicable. Review the proposed scope
   and commands. Start with a passive assessment, then authorize
   one small implementation. [Copy a prompt](docs/prompts.md).
4. Require fresh full developer QA for approved Make QA plans. Put full QA
   in [per-part checks](docs/validation.md#running-an-approved-plan) so the
   worker runs it after every part. Codex can run one final QA and build
   at the end of the session. With other build systems
   the supervisor runs the approved command list. Inspect the entire diff and
   warnings. Passing checks alone cannot establish correctness or
   preservation. Request a focused correction or [review recovery options](docs/diagnostics.md).

## Guides

- [Runnable Python, Go and non-Make examples](examples/README.md)
  and [onboarding](docs/onboarding.md)
- [Configuration and migration](docs/configuration.md),
  [installation, upgrade and rollback](docs/installation.md)
- [CLI](docs/cli.md), [operating skill](skill/SKILL.md)
  and [architecture](docs/architecture.md)
- [Safeguards](docs/safeguards.md), [diagnostics](docs/diagnostics.md)
  and [provider and cost questions](docs/faq.md)
- [Contributor setup](docs/development.md), [project instructions](AGENTS.md)
  and [CI](docs/ci.md)
- [Release notes](docs/release-notes.md), [changelog](CHANGELOG.md)
  and [release checklist](docs/release.md)

## Project status

GitLab is authoritative. GitHub is the public mirror. Feedback on installation,
client compatibility and recovery is welcome. This independent project has no
affiliation with or endorsement from OpenAI or the Qwen team.

## License

Copyright 2026 Brian McGowan

Qwen Handoff is licensed under the [Apache License 2.0](LICENSE).
The installer includes the license with the skill.

SPDX-License-Identifier: Apache-2.0

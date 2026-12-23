# Qwen Handoff

![Qwen Handoff — Codex delegates. Qwen codes. Codex reviews.](docs/assets/qwen-handoff-social.png)

## Why I built Qwen Handoff

I wanted to talk through software architecture with Codex, weigh the tradeoffs
and agree on a design. Once we had a plan, I wanted Codex to manage the
development cycle while using as little of my Codex allowance as possible.

In my setup, Codex breaks the plan into small, testable assignments. Qwen Code
uses a local model to write the code, run the project's checks and fix issues.
Handoff records what the client reports about the command. Codex then reviews the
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

**Unpublished correction.** Version 0.1.0-rc.6. Identify this build by commit and archive digest.
Try a disposable project first.
Upgrading from RC5? Review the [approval and investigation changes](docs/release-notes.md).

## Who does what?

- **You and Codex** agree on the design and acceptance cases. Codex delegates
  a coherent change, waits for the result and reviews the diff.
- **Qwen Code** uses its native search, edit and shell tools. Its configuration
  controls approvals. An investigation requests findings and can still write.
- **Your project** defines formatting, lint and tests. With a Make QA plan,
  Qwen runs the approved command after its last edit, fixes failures and
  reruns QA. If lint is separate, Qwen runs it before QA even when you
  request an extra supervisor lint run. See the [example Makefiles](examples/README.md).
- **Handoff** observes the native command and result without repeating QA.
  It reports recognized refusals and unavailable core tools immediately
  and stops. Codex relays them to you. Routine progress can group related
  items, including overnight work. No Handoff tool server or file grants
  are needed.

Stay in the selected checkout. Review [permissions and migration](docs/configuration.md#native-permissions-and-migration)
and back up valuable work first. If several Make programs are installed,
check the [command Qwen should use](docs/validation.md#running-an-approved-plan).

Handoff monitors tracked and nonignored files. For Make plans it checks
entry points and simple literal includes for changes. Add other [validation inputs](docs/validation.md)
to `protect`, including ignored files that determine whether QA passes.
Ordinary ignored build output can stay in the project.

A fresh native Make QA success can yield `qa_evidence=command_only` at
review. Wait for edits to finish before QA. Conflicting tool identities
and recognizable cancellations prevent credit. A dry run can look identical.
Check the project's execution safeguards and actual
test evidence before acceptance. See [what the result means](docs/validation.md).

Keep your working local or hosted Qwen setup only after reviewing its
endpoint, data handling, hooks and instructions. Private Handoff routing
has been retired. [Migrate explicitly](docs/configuration.md#native-permissions-and-migration)
before sending a brief. Measure total cost in your own environment.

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
  Q -->|Command evidence| S
  S -->|Review or blocker| C
  C -->|Acceptance decision| H
```

## Quick start

1. Start with a [verified source archive](docs/installation.md#verify-the-source)
   or a clone at the reviewed commit. Use macOS
   or Linux with Python 3.10+, Git and Codex. The tutorial
   additionally uses Python 3.11+, Make and a private Ruff installation.
   [Choose a provider and install Qwen Code](docs/providers.md).
   Verify [native shell permissions](docs/configuration.md#client-environment)
   with client 0.30.6 before unattended work.
2. Follow the [guided tutorial](docs/tutorial.md) for private installation,
   skill discovery, native provider verification, passive assessment and a checkout-bound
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

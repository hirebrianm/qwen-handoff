# Qwen Handoff

![Qwen Handoff — Codex delegates. Qwen codes. Codex reviews.](docs/assets/qwen-handoff-social.png)

## Why I built Qwen Handoff

I wanted to talk through software architecture with Codex, weigh the tradeoffs
and agree on a design. Once we had a plan, I wanted Codex to manage the
development cycle while using as little of my Codex allowance as possible.

In my setup, Codex breaks the plan into small, testable assignments. Qwen Code
uses a local model to write the code, run the project's checks and fix issues.
Handoff delivers Qwen's report. Codex then reviews the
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
  a coherent change, waits for the result and reviews the diff. The final
  session report includes a [remaining allowance table](docs/faq.md#cost-and-speed)
  whenever the Codex host exposes readings.
- **Qwen Code** uses its native search, edit and shell tools. Its configuration
  controls approvals. An investigation requests findings and can still write.
- **Your project** defines formatting, lint and tests. Qwen runs the
  approved checks, reads the results, fixes in-scope failures and repeats
  verification after its last change.
- **Handoff** delivers the brief and Qwen's report, tracks changes and
  runs only separately approved supervisor checks. It stops on recognized
  refusals or unavailable tools. Codex relays these promptly.

Qwen Code manages its own retries. Every batch now has a four-hour
deadline, including checks and corrections. Set `--limit SECONDS` for
a different budget. Active retries can use the entire budget. Remove
`--verified-output-limit` from older commands before upgrading.
See [safeguards](docs/safeguards.md) for stop conditions and cleanup.

For [session planning](skill/references/codex-waiting.md#schedule-the-next-assignment),
Codex uses the scope and duration of similar work to decide what fits.
A scheduling target stops new assignments while productive work finishes
within existing limits. A hard deadline stops work even if QA is incomplete.

## Change verification without reinstalling

When using a profile, put recurring development instructions in
`~/.config/qwen-handoff/user.json`. For example, a Make user could add
this field while preserving other settings.

```json
{
  "version": 1,
  "verification": "Use the approved formatter on affected files. If lint is separate from QA, run the project's lint command first. Run make qa from the checkout root."
}
```

Override the whole block for another project by adding
`"verification": "Run npm run lint, then npm test. Report the outcome of each."`
to its existing private v2 profile. The next launch reads the edit.
Handoff passes this trusted text to Qwen without executing it. Keep
unconditional QA out of general guidance, which also reaches investigations.

Existing full Make entries take priority. Supervisor-only lists suppress
the common default. Check the [selection rules and migration](docs/configuration.md#validation-compatibility)
before switching. Text alone cannot identify Make inputs, so preserve
relevant files with `protect`. Without a profile, state the approved
plan in the assignment. See [examples](examples/README.md).

Inspection defers formatting and tests until approval. The
[attempt record](docs/cli.md#outcomes) distinguishes planned checks,
launches and results. When a final scan is unavailable, inspect retained
edits directly.

A worker can report success inaccurately. Review the diff and actual
project evidence before acceptance. Send the completion report in its
own turn because the client can skip other calls alongside it. Multiple
assistant messages can belong to the [same turn](docs/validation.md).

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
  Q -->|Approved checks| V[Project QA]
  P --> V
  V -->|Diagnostics| Q
  Q -->|Worker report| S
  S -->|Review or blocker| C
  C -->|Acceptance decision| H
```

## Quick start

Contributing to Handoff itself? Start with [developer setup](docs/development.md).
Select one supported Python for all Make commands. The offline tests need
neither a worker installation nor model access.

1. Start with a [verified source archive](docs/installation.md#verify-the-source)
   or a clone at the reviewed commit. Use Python 3.10+ on Linux or
   3.13+ on macOS, Git and Codex. Check the
   [required Python capabilities](docs/installation.md).
   The tutorial also needs Make, a private Ruff installation and
   Python 3.11+ on Linux.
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
4. Confirm the [verification plan](docs/validation.md#running-an-approved-plan)
   for each development attempt. Codex can run one final QA and build
   at the end of the session. Inspect the entire diff and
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
- [Contributor setup](docs/development.md), [branch management](docs/development.md#branch-management),
  [project instructions](AGENTS.md) and [CI](docs/ci.md)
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

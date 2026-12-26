# Qwen Handoff

![Qwen Handoff — Codex delegates. Qwen codes. Codex reviews.](docs/assets/qwen-handoff-social.png)

Qwen Handoff is a Codex skill for delegating coding work to Qwen Code.
Discuss the design with Codex, let Qwen implement a change and run your
project's checks, then have Codex review the diff and decide whether to
accept it. You can keep your existing local model or use a compatible
hosted API. Cost and speed depend on your setup.

Version 0.1.0. See the [release notes](docs/release-notes.md).

## Install with Codex

You'll need Codex with skill support, Git, a local filesystem with directory
locking and Python 3.10+ on Linux or 3.13+ on macOS. Before delegating,
have a [configured Qwen Code client](docs/providers.md), a model with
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
Show me how to assess a project and delegate one small change.
Do not start inference or change native Qwen settings or permissions.
```

Prefer to install by hand? Follow the [manual commands](docs/installation.md)
or the [disposable Python tutorial](docs/tutorial.md). Keep the verified
source for maintenance. In a fresh Codex conversation, check discovery.

> Locate $qwen-handoff. Confirm one enabled copy and show its installed
> path and VERSION. Do not launch a worker.

## Delegate your first change

Start in the project you want to use.

> Use $qwen-handoff to assess this checkout without running project code
> or inference. Propose a small change, acceptance criteria and a verification
> plan. Show which checks Qwen would run. Wait for my approval.

Review the proposed paths, commands and their effects. Confirm the model,
endpoint, native permissions and hooks. Once the plan is agreed, try this.

> Use $qwen-handoff for the agreed change only. Have Qwen add a regression,
> implement the fix and run the approved checks. Review the complete diff
> and evidence independently. Leave the changes uncommitted.

Qwen handles formatting, lint and in-scope fixes, then runs full QA after
the last change on every development attempt. Put checks in the assignment
or edit [private verification instructions](docs/configuration.md#validation-compatibility)
without reinstalling. See [Python, Go and non-Make examples](examples/README.md).
A worker report is a claim. Codex checks the evidence before acceptance
and can run one approved final QA and build for the whole session.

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

Codex groups routine updates, relays blockers and refusals immediately
and [reports the session outcome](skill/SKILL.md#finish-the-session)
automatically. The [compact summary](docs/faq.md#cost-and-speed) shows
elapsed time, Qwen's share, first-pass acceptance and remaining allowances
or an explicit notice when usage is unavailable.
A host must be present to report. Audio is off unless configured privately.

## What stays under your control

Qwen Code chooses permissions, native tools, hooks, approvals and retries.
An investigation requests findings and can still write. Review the baseline
and back up valuable work. Handoff locks the checkout against other Handoff
writers, tracks changes, manages the worker process and runs only approved
extra checks. Stopping preserves partial edits for review.
See [safeguards and limitations](docs/safeguards.md).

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

GitLab is authoritative. GitHub is the public mirror. Feedback on installation,
client compatibility and recovery is welcome. This independent project has no
affiliation with or endorsement from OpenAI or the Qwen team.

## License

Copyright 2026 Brian McGowan

Qwen Handoff is licensed under the [Apache License 2.0](LICENSE).
The installer includes the license with the skill.

SPDX-License-Identifier: Apache-2.0

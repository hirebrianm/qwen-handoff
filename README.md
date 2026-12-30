# Qwen Handoff

![Qwen Handoff — Codex delegates. Qwen codes. Codex reviews.](docs/assets/qwen-handoff-social.png)

Qwen Handoff is a Codex skill for delegating coding work to Qwen Code.
Discuss the design with Codex, let Qwen implement a change and run your
project's checks, then have Codex review the diff and decide whether to
accept it. You can keep your existing local model or use a compatible
hosted API. With [adaptive reasoning](#adaptive-reasoning) enabled,
Codex can request deeper reasoning for a difficult design decision
and less for a straightforward fix.

Version 0.1.1. See the [release notes](docs/release-notes.md).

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

Prefer to install by hand? Follow the [manual commands](docs/installation.md).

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

Workspace scans stream file contents without per-project size tuning.
[Operational safeguards](docs/safeguards.md) keep scans within the batch
deadline. For verbose extra checks, the runner marks incomplete logs
and preserves the check result. An explicit `--check-timeout` can exceed
one hour within the batch.

### Adaptive reasoning

For private development, you choose the model and authorize an ordered
set of effort levels.
Codex independently selects the lowest approved level likely to succeed,
weighing the complexity of the assignment, what remains uncertain and
the evidence already available.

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

Codex briefs you before dispatch, announces assignments and relays blockers
and refusals immediately. Headers show `#3/5` when planned or `#3` without
a known total. Each independently accepted item, including the
last, gets its own update with available metrics. After final verification
the separate [session summary](docs/faq.md#cost-and-speed)
groups results by assignment and shows elapsed time, Qwen's share,
first-pass acceptance and allowance availability. Resuming the same plan
keeps both item numbers and accepted counts. Worker time and allowances
in the opening cover this session. Reported output and reasoning counts
depend on native evidence, independently of effort selection.
The [inactivity safeguard](docs/safeguards.md#liveness-and-evidence) checks
the worker's private telemetry at 10, 20 and, if still idle, 30 minutes.
After cleanup, Handoff reconciles [existing Qwen Code 0.32.0 measurements](docs/cli.md#native-measurements)
including successful compaction metadata from that worker's session file.
On STOP the runner skips that file and uses only available sidecar measurements.
Effective throughput needs only output and worker time. Generation
throughput uses matched client windows. Reports include [request outcomes,
failed-request time, context peaks and compaction evidence](docs/cli.md#context-evidence). See
[optional native tuning](docs/qwen-code.md#optional-tuning-for-qwen-code-0320)
for long prompts, stream guards and model selection.
A host must be present to report. Audio is off unless configured privately.

## What stays under your control

Qwen Code chooses permissions, native tools, hooks, approvals and retries.
Handoff uses the native `--append-system-prompt` option for a fixed
completion rule that survives conversational compaction.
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

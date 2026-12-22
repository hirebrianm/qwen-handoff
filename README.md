# Qwen Handoff

![Qwen Handoff — Codex delegates. Qwen codes. Codex reviews.](docs/assets/qwen-handoff-social.png)

## Why I built Qwen Handoff

I wanted to talk through software architecture with Codex, weigh the tradeoffs
and agree on a design. Once we had a plan, I wanted Codex to manage the
development cycle while using as little of my Codex allowance as possible.

In my setup, Codex breaks the plan into small, testable assignments. Qwen Code
uses a local model to write the code, run the project's checks and fix issues.
Qwen Handoff reruns the approved checks independently. Codex then reviews the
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

See [safe editing and recovery](docs/editing.md) before granting writes.

**Second release candidate** — Version 0.1.0-rc.2. Start with a disposable
project and read the [release notes](docs/release-notes.md) before upgrading.

Disposable trials during development used Qwen Code 0.30.6 on Apple
Silicon macOS. RC1 trials covered Go, Python, Ruby and mixed projects.
RC2 trials exercised isolated analysis, restricted writes, corrections
and full Make QA. Verify your own client, model and tool inventory before relying on these controls.

Use the [consumer examples](docs/onboarding.md#consumer-make-workflow)
to review a repeatable Make workflow or equivalent non-Make commands.
Confirm the [startup tool inventory](docs/diagnostics.md) before use.

Keep language guidance in the project profile. Before upgrading, follow the
[migration notes](docs/configuration.md#legacy-go-compatibility-migration)
for retired flags and write checks. Optional `--developer-format` extends an
approved file-scoped formatter to developer full QA.

## How a handoff works

```mermaid
sequenceDiagram
    participant C as Codex
    participant S as Supervisor
    participant Q as Qwen Code
    C->>S: Authorized brief, scope and trusted checks
    S->>Q: Fresh assignment with restricted tools
    Q->>S: Stream events and request scoped tools
    opt Fixed developer QA enabled
        Q->>S: Request make qa after edits
        S-->>Q: Pass or bounded diagnostics
    end
    alt Ready with required evidence
        Q->>S: Structured report
        S->>S: Run independent checks and bounded repairs
        S-->>C: Review on success or attention on failure
    else Guard stop, interruption or blocker
        S-->>C: Attention with partial edits retained
    end
```

Codex plans the assignment, selects trusted commands and reviews the complete
diff, including new files. Qwen implements and tests within the brief. The
runner checks for a structured result, runs the selected checks and reports
implementation `review` only after successful validation. Codex independently evaluates
behavior and decides whether to accept. Git changes require authorization.

- A checkout lock discourages concurrent writers. The runner compares HEAD and
  branch after supervised processes. An active batch accepts a `STOP` file.
- Searches require explicit directory grants in scoped mode, cap output and retry a timeout once at
  depth one. The runner excludes the general shell tool.
- Quiet and long-running work trigger warnings. Inactivity, corroborated
  reasoning-only retries, abandoned output-limit responses and repetitive
  generation can stop a worker. Partial edits stay available for inspection.
- A failed supervisor check can trigger one correction per part by default.
  Guard stops require reassessment and separately authorized recovery.

See [safeguards and limitations](docs/safeguards.md) for exact thresholds,
evidence requirements and security priorities.

## Roles

- **Operator** approves the installation, configuration, model, validation
  plan and every live batch, then reviews results and authorizes Git changes.
- **Codex** is the supervising host. It owns architecture, scope, trusted
  commands, supervision, Git and acceptance, following
  [the operating skill](skill/SKILL.md).
- **Qwen Code** is the implementation worker. Each attempt gets a fresh session.
  The runner requests file reads and edits, scoped search and optional fixed
  developer QA. Verify client restrictions before relying on them. Commands
  and the client can still access the network, Git and other local files.

## Practical use case

Use the toolkit for one independently verifiable change at a time in a trusted
checkout. A worker can stall mid-edit or produce a plausible change that
passes tests but misses a requirement. The supervisor preserves partial edits,
records per-attempt evidence and returns the change with a `review` or
`attention` outcome. Passive assessment never launches a worker.

## Quick start

Use a trusted macOS or Linux host with Python 3.10+, directory locking, `fwalk`,
`waitid` with `WNOWAIT`, Git supporting absolute `rev-parse` paths and ripgrep.
Install timezone data for named deadlines. Use only trusted absolute PATH
entries outside the project. A live assignment
also needs compatible Qwen Code, an approved model and inference service,
and trusted project tools. Start in a disposable environment. Review
[client compatibility](docs/diagnostics.md) and the [skill](skill/SKILL.md)
before authorizing a live batch.

### 1. Install from source

Review the source before running any installer. It fetches nothing. Choose an
existing private parent directory owned by your account, use the exact leaf
`qwen-handoff` and an absolute path without symlinks. Omit `--apply` to
preview every mutation.

```sh
DEST=/absolute/private/directory/qwen-handoff
python3 -I -B install.py --version
python3 -I -B install.py status --dest "$DEST"
python3 -I -B install.py install --dest "$DEST"
python3 -I -B install.py install --dest "$DEST" --apply
```

Details for upgrade, rollback and removal live in
[installation](docs/installation.md).

If your Codex host discovers the installed skill, start with
**Use $qwen-handoff for this project.** Codex can assess the checkout
and propose the smallest private configuration. Authorize inference and
project commands separately. No repository integration files are required.

### 2. Initialize configuration

Run the initializer outside any checkout. Preview is the default. `--apply`
creates only missing pieces and never overwrites existing settings.

```sh
python3 -I -B "$DEST/scripts/config.py" --init
python3 -I -B "$DEST/scripts/config.py" --init --apply
```

This prepares `~/.config/qwen-handoff/` with a minimal `user.json`. See
[configuration](docs/configuration.md) for defaults and permissions.

### 3. Assess the project passively

The assessment is read-only. It never executes project code, launches a
client or writes configuration. Run it from outside the checkout.

```sh
python3 -I -B "$DEST/scripts/assess.py" /absolute/path/to/project
```

### 4. Review a trusted profile

Create `~/.config/qwen-handoff/projects/NAME.json` by hand. Replace the
example identity with the verified assessment identity, approve only the
commands and dependencies you need, and select a model. Use mode 0600.
Treat suggestions as untrusted input. [Onboarding](docs/onboarding.md) walks
through the report fields and the profile format. Configure
[isolated routing and permissions](docs/configuration.md#rc1-migration-and-assignment-permissions)
before launching. Existing RC1 users should review that migration first.

### 5. Run the doctor

Change to the assessed Git checkout. The doctor checks identity, HEAD,
ripgrep, model selection, the launcher and validation executables without
invoking the client or running the validation plan.

```sh
python3 -I -B "$DEST/scripts/doctor.py" --profile NAME
```

### 6. Delegate the first assignment

Stay in the checkout with an existing commit. Write a private brief outside
it. For example, ask for a parser fix, name the two files allowed to change,
describe a failing input and its expected output, and require a regression
test. Confirm the current edits are safe to preserve. Use the same reviewed
profile and model as in preflight.

```sh
python3 -I -B "$DEST/scripts/run.py" /private/path/brief.md \
  --profile NAME --unit behavior \
  --read-file src/parser.txt --read-file tests/cases.txt \
  --allow-edit src/parser.txt --allow-edit tests/cases.txt
```

For analysis only, use `--read-only --read-file src/parser.txt` with
the profile and omit edit grants. Without explicit validation, expect
`qa_passed=false`. For implementation, keep the foreground session open. Require `review` with `qa_passed=true` and
inspect the full diff before accepting. The [CLI reference](docs/cli.md)
lists every option, default and common error.

## Boundaries

- The runner provides no OS sandbox. Review the checkout and its dependencies
  before execution because even a fixed Make target can run arbitrary
  repository code. Approve file reads, directory searches and edits independently.
- `--inspect-first` allows edits but withholds QA and always ends as
  unverified attention.
- Keep one writer per checkout. A directory lock is advisory. Use a `STOP`
  file in the active batch directory to request cancellation.
- Guard stops, timeouts and interrupted validation preserve partial edits and
  report attention. They never prove an outage or a safe resume.
- Batch directories, check logs and session data can contain source, paths and
  diagnostics. Keep them private and protect them from other users.

An explicitly approved `make qa-fast` before `make qa` adds an optional
developer tool. Always finish with fresh full QA. Project formatters need
[explicit file scope](docs/validation.md).

For a time-limited assignment, Codex resolves the cutoff and reserves
review time before choosing `--limit`. Optional `--item`, `--total`,
`--milestone` and `--label` describe progress in private records. Supplying an item adds
a local timestamp, branch, item and activity in `progress_line`.
See [waiting and deadlines](skill/references/codex-waiting.md).

## Develop offline

Use POSIX, Git (with `init -b` and `switch`), Make and ripgrep on PATH.
Offline TLS tests use the system `openssl` command to issue disposable certificates.
Python 3.10+ alone suffices for syntax and payload checks. Provision
development tools once with Python 3.11+ including venv and pip.

```sh
make
make install-tools
make qa-fast
make qa
```

| Target | Purpose |
| --- | --- |
| `help` | List public targets |
| `build` (default), `check` | Verify installer payload and version, or just compile Python in memory |
| `install-tools` | Set up pinned tools outside the checkout |
| `fmt`, `fmt-check` | Apply Ruff formatting or check only |
| `lint`, `security`, `typecheck` | Run Ruff lint, Ruff security and mypy respectively |
| `docs-lint`, `docs-links`, `docs-fix-preview` | Check Markdown and links or preview changes on copies |
| `whitespace-check` | Check local edits, index and CI range |
| `test`, `test-profile`, `test-coverage` | Run isolated partitions, profile sequentially or combine subprocess and branch coverage |
| `test-gates` | Inject gate failures in a disposable copy |
| `qa-fast`, `qa` | Static checks only, or static checks followed by the covered suite once |
| `clean` | Remove only known module bytecode |

See [development](docs/development.md) for environment selection, coverage
limits and diagnostics. Ordinary QA is offline and uses a simulated formatter.

Compatible GitLab pushes run one QA job using a reviewed immutable image.
Changed build inputs trigger automatic maintenance on protected main.
Review the generated pin update after candidate QA succeeds.
Review the [one-time registry safeguards](docs/ci.md#required-trust-boundary)
and [internal CA requirements](docs/ci.md#internal-tls-trust-and-troubleshooting)
before the first trusted push. GitLab CI and GitHub Actions use the [same offline QA contract](docs/ci.md).
The offline suite has been exercised on macOS and in an Ubuntu 24.04
container. Check the CI result for the specific commit you intend to use.
Native Windows lacks required POSIX facilities such as `fcntl` and process
groups.

## Navigation

- [CLI reference](docs/cli.md) — runner and helper options, defaults, outcomes and troubleshooting
- [Installation](docs/installation.md) — preview, apply, upgrade, rollback, removal
- [Onboarding](docs/onboarding.md) — passive assessment to trusted profile
- [Configuration](docs/configuration.md) — profiles, user defaults, artifacts and locks
- [Diagnostics](docs/diagnostics.md) — doctor, client checks and output limits
- [Validation](docs/validation.md) — workspace snapshots, receipts and approved plans
- [Safeguards](docs/safeguards.md) — thresholds, evidence and security priorities
- [Architecture](docs/architecture.md) — baseline, components and contracts
- [Operating skill](skill/SKILL.md) — delegated work in a consuming checkout
- [Changelog](CHANGELOG.md) — candidate history
- [Release review](docs/release.md) — acceptance checklist and archive verification
- [AGENTS.md](AGENTS.md) — development rules for this toolkit

## Project status

GitLab is authoritative. GitHub is the public mirror. Feedback on installation,
client compatibility and recovery is welcome. This independent project has no
affiliation with or endorsement from OpenAI or the Qwen team.

## License

Copyright 2026 Brian McGowan

Qwen Handoff is licensed under the [Apache License 2.0](LICENSE).
The installer includes the license with the skill.

SPDX-License-Identifier: Apache-2.0

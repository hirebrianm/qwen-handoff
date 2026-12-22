# Qwen Handoff

A lightweight supervision toolkit for delegating software development tasks
from Codex to Qwen Code, with scoped repository searches, controlled validation,
failure recovery and independent acceptance.

Use it when you want a local implementation worker to make progress between
review points while you retain control over scope, validation and Git. A worker
can stall mid-edit or produce a plausible change that passes tests but misses a
requirement. The supervisor preserves the working tree, records what happened
and brings the change back for review.

**Status** — Private development snapshot. The supervisor and offline suite
are functional. Live operation depends on an existing compatible launcher and
client setup. There is no installer or general project configuration yet.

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
`review` only after successful validation. Codex independently evaluates
behavior and decides whether to accept. Git changes require authorization.

- A checkout lock discourages concurrent writers. The runner compares HEAD and
  branch after supervised processes. An active batch accepts a `STOP` file.
- Searches default to the checkout, cap output and retry a timeout once at
  depth one. The worker has no general shell tool.
- Quiet and long-running work trigger warnings. Inactivity, corroborated
  reasoning-only retries, abandoned output-limit responses and repetitive
  generation can stop a worker. Partial edits stay available for inspection.
- A failed supervisor check can trigger one correction per part by default.
  Guard stops require reassessment and separately authorized recovery.

See [safeguards and limitations](docs/safeguards.md) for exact thresholds,
evidence requirements and security priorities.

## Develop offline

Use a POSIX environment with Python 3.10+, Git (with `init -b` and `switch`),
Make, ripgrep (`rg`) and `gofmt` on PATH. Python uses only the standard library.
The full suite exercises real formatting against temporary Go files. It needs
no model, credentials, Qwen installation or network connection.

From the checkout root, run `make qa`. To select a Python interpreter, use
`make qa PYTHON=python3` with the desired executable name.

| Target | Purpose |
| --- | --- |
| `make help` | List available checks |
| `make check` | Check Python version and compile sources in memory |
| `make test` | Run unittest discovery with a disposable home and restricted tool path |
| `make qa` | Run both compilation and the full offline suite |

The offline suite has been exercised on macOS. Other POSIX platforms and
Python versions beyond the tested environment remain unverified. Native
Windows lacks required POSIX facilities such as `fcntl` and process groups.

## Runtime and trust

Read [the operating skill](skill/SKILL.md) before any authorized deployment.
Inspect the CLI without launching a worker with
`python3 -B skill/scripts/run.py --help`. A live batch requires a Git checkout
with a commit, Git, Python, ripgrep, a trusted external `qwen-project` launcher,
compatible Qwen Code, an explicitly selected model and access to its inference
service. Validation also needs the project's approved tools.

Pass a private brief, `--model` and trusted checks explicitly. Add `--go` for
Go guidance. The fixed developer tool supports `make qa` and explicitly scoped
Go formatting. Synthetic non-Go projects exercise handoff preparation and
validation plumbing only. Live non-Go workflows remain unverified.

**Review the checkout and its dependencies before execution.** Even a fixed
Make target can run arbitrary repository code. Search restrictions do not
enforce file read or edit boundaries. `--inspect-first` allows edits and
withholds QA. The runner provides no OS sandbox. Protect assignment files,
logs and local session data. Verify client permissions, workspace trust,
telemetry formats and model limits before relying on the guards.

## Repository and roadmap

- [skill/](skill/) contains the operating instructions, agent metadata,
  supervisor, retry guards, scoped tools and optional references.
- [tests/](tests/) contains isolated regressions and synthetic workers.
- [AGENTS.md](AGENTS.md) governs development of this toolkit.
- [Architecture](docs/architecture.md) documents the baseline, CLI, launcher
  contract, artifact routing and proposed configuration.
- [Changelog](CHANGELOG.md) records development changes.

Next priorities are read-only assessment, trusted project identity, private
artifacts and explicitly approved validation plans. Installation, rollback,
broader compatibility testing and release review are future work.

## License

Private project. No license has been selected or granted for public
distribution. This is an independent project with no implied affiliation or
endorsement by OpenAI or the Qwen team.

# Development checks

Use `make help` for the same commands on macOS and Linux. Bare `make` is
`make build`. It checks Python 3.10 syntax, ordinary single-link payload files and versions.
The installer still enforces source ownership, including on CI where the
installer tests must create their own byte-identical source.

## Setup and operation

Run `make install-tools PYTHON=python3.12` with a trusted interpreter that
has venv and pip, or use the default python3 if it is 3.11 or newer.
PyMarkdown and coverage require that newer interpreter. The default
environment is `~/.cache/qwen-handoff/qa-v1`. Set `QA_ENV` consistently
to choose an unused absolute path under a private external directory.
Use a new path to rebuild. Setup installs the complete pinned wheel list
from [the lock](../tools/requirements.lock) without changing the shell.
Review tool upgrades and the transitive pins together on both platforms.
Use only trusted environments, PATH entries, checkouts and tool configuration.

Use `make qa-fast` while editing and `make qa` for review. Both return
nonzero on failure. The dispatcher stops at the failing stage and reports
stage durations. Scratch output stays under a private temporary directory.
Use `make fmt` deliberately on this project's Python files and review
the diff. Never give a worker blanket authorization to format a project.
Only `make test-integration-go` requires real gofmt.
Use `make test-gates` to exercise injected failures in disposable copies.

## Scope

- Ruff targets 3.10. Lint selects syntax, import, whitespace, correctness,
  bugbear, modernization and specific simplification, comprehension, return,
  performance and Ruff rules. The formatter owns wrapping. Security runs S
  separately. Intentional subprocess calls use fixed or reviewed argv.
  Synthetic tests use a curated PATH. See the local exceptions and
  [configuration](../pyproject.toml) for individual reasons.
- Mypy checks all runtime scripts including untyped function bodies against
  Linux and Python 3.10. Add parameter and return types at boundaries first,
  then enable disallow-untyped-defs module by module. Dynamic data still
  requires runtime checks.
- PyMarkdown checks public tracked and nonignored new Markdown. Prose and
  headings target 120 columns. Tables, fenced code and indivisible long
  URLs are exempt. Preview uses disposable copies. The offline link check
  covers relative inline links, assets, definition destinations, ATX heading
  fragments and explicit anchors. Use these forms for portability. It skips
  external URLs, inline code and fenced examples. It is not a general renderer.
- Whitespace checks cover staged, unstaged and nonignored new files.
  Set QA_BASE to the full comparison SHA in CI. Missing history fails.
  Initial pushes and manual runs without a base check the full committed tree.
- Test profiling reports slowest cases including waits and counts direct child
  launches. Coverage measures the test interpreter only. CLI, installer,
  preflight and worker subprocess paths can show zero despite behavioral
  coverage. Investigate missing branches with failure fixtures. There is no
  percentage threshold. Never substitute a percentage for running the suite.

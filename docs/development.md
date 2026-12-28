# Development checks

Use `make help` for the same commands on macOS and Linux. Bare `make` is
`make build`. It checks Python 3.10 syntax, ordinary single-link payload files and versions.
The installer still enforces source ownership, including on CI where the
installer tests must create their own byte-identical source.

## Setup and operation

For full QA use Python 3.11+ on Linux or 3.13+ on macOS with venv and pip.
PyMarkdown and coverage require at least 3.11. Check the
[runtime bindings](installation.md) as well. Before the first Make command
export `PYTHON` in your shell. Use a trusted executable available on PATH,
for example `export PYTHON=python3.13` on macOS or `export PYTHON=python3.11`
on Linux. Repeat the export when opening a new shell. An override on
`make install-tools` alone expires before the next command. The default
environment is `~/.cache/qwen-handoff/qa-v1`. Set `QA_ENV` consistently
to choose an unused absolute path under a private external directory.
Keep Git, Make, ripgrep, OpenSSL and timezone data available.
Use a new path to rebuild. Setup installs the complete pinned wheel list
from [the lock](../tools/requirements.lock) without changing the shell.
Review tool upgrades and the transitive pins together on both platforms.
Use only trusted environments, PATH entries, checkouts and tool configuration.

Use `make qa-fast` while editing and `make qa` for review. Both return
nonzero on failure. The dispatcher stops at the failing stage and reports
stage durations. Scratch output stays under a private temporary directory.
Use `make fmt` deliberately on this project's Python files and review
the diff. Formatting in consumer projects follows their own conventions.
Use `make test-gates` to exercise injected failures in disposable copies.

When changing a limit or stop condition, apply the
[design guidance](architecture.md#evaluate-a-proposed-change). Exercise both
the failure and legitimate work near the boundary. Keep expensive scale
measurements separate from routine regressions.

For supervision changes exercise both complete and interrupted evidence
in disposable checkouts. Review the installed guidance with the runtime.
Check the [reporting example](faq.md#cost-and-speed) against the installed
skill. Look for a briefing, a distinct outcome for every acceptance through
the last item and a summary after final verification. Check that resumed
reports preserve decisions and distinguish observation from acceptance.
Reuse valid baseline results for the same revision and environment.
Investigate unrelated failures only far enough to support the classification
and the acceptance decision. Keep all required gates.

## Branch management

Qwen Handoff integrates changes on `main`. Follow the
[branch naming guidance](../skill/SKILL.md#name-a-development-branch).
Use engineering purpose, such as `docs/branch-management`, `refactor/evidence-resolution`,
`perf/analyzer-traversal`, `test/branch-regressions`, `chore/update-dependencies`
or `ci/qa-pipeline`. Avoid reusing historical names. Reserve tags for
releases and significant project milestones.

The repository owner handles merges, pushes, tagging and publication.
Codex can prepare authorized local commits and provide copyable commands
after verifying the working tree, branch tips and ancestry. Push only to
GitLab. The configured mirror updates GitHub.

Prefer a fast-forward merge to keep the reviewed commit and tree intact.
If the branches have diverged, review the integration result before accepting
it. If the release commit changes, repeat the [release checklist](release.md#release-checklist).

- **On GitLab**, retain merged branches so their names continue to identify
  the original work. Delete a remote branch only at the owner's explicit request.
- **Locally**, refresh `origin/main` from GitLab. Remove a development branch
  only after verifying that its tip is an ancestor of `origin/main` and that
  the [GitLab pipeline](ci.md) passed for that exact `main` commit. Preserve
  unmerged or unpublished work. Never force-delete a branch during routine cleanup.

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
- Test profiling measures the original sequential runner, including waits
  and counts of direct subprocesses. Both `make test` and full QA use
  four isolated processes by default and eight on macOS with at least
  eight logical CPUs. Only the covered run needs development tools.
  Each process discovers the suite, selects
  a disjoint ordered slice, and creates a private home, tool path and
  temporary repositories. A successful run requires identical discovery
  and exact execution counts across every shard. No timing margins are changed.
- The covered runner creates a disposable venv with the pinned coverage
  library and a startup hook. It follows isolated Python CLI invocations
  even when child environments are cleared. Only recognized entry points
  are traced. Relocated entry scripts must match the source bytes. The
  report combines data from the test interpreters and child CLIs against
  the production sources and includes missing branches and lines. No
  percentage threshold applies. Synthetic client snippets, external tools
  and other interpreters are outside measurement. A killed child can lose
  its final events. Integration assertions remain authoritative.

## Reproduce the development gates

Use a clean trusted source clone. Runtime installation and model access
are unnecessary. With the prerequisites above, choose
a new private location and run the following from the clone root.

```sh
umask 077
export PYTHON=python3.13  # Substitute the supported interpreter on your PATH.
"$PYTHON" --version
scratch=$(mktemp -d)
export QA_ENV="$(cd "$scratch" && pwd -P)/tools"
make install-tools
make help
make check
make
make qa-fast
make test-gates
make qa
git status --short
```

Ensure the temporary path is canonical and outside the checkout. For
example on macOS resolve any temporary directory symlink with `pwd -P`.
The covered run includes the tests. For separate offline diagnosis use
`make test`. For CI base and image details see the [CI runbook](ci.md).
The [consumer samples](../examples/README.md) have their own optional setup.
These are contributor checks for Qwen Handoff itself. In consumer projects
[Qwen owns routine project verification](validation.md) and the host reviews the work.

Keep ripgrep for contributor searches and the pinned image. The regression
harness itself provisions Git, Make and OpenSSL in a temporary PATH.
Test native command reporting separately from actual recipe counts.
Synthetic stream tests exercise parsing. Real-client trials require
explicit authorization, synthetic credentials and disposable state.

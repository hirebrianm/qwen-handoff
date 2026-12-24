# Developing Qwen Handoff

For toolkit development only. [SKILL.md](skill/SKILL.md) governs consumer use.
Delegation and live inference require separate authorization.

## Design and review

Keep delegation simple, portable and economical. Apply the
[design decisions](docs/architecture.md#design-decisions) during development and review.

- Codex plans, delegates, reviews changes, handles Git and decides acceptance.
- Qwen Code owns tools, settings, permissions and approvals. Surface refusals promptly. Never bypass them.
- Projects define verification. Qwen follows editable instructions, formats, lints and fixes in-scope failures.
  Qwen runs full QA after the last edit on each development part and attempt, or reports blocked.
- Handoff coordinates workers, monitors lifecycle and reports observed facts. Attribute claims to Qwen.
  Ready means awaiting review. Never infer QA success from worker output or routinely repeat developer QA.
  Run only explicitly approved supervisor checks.
- Support different languages, models and providers. Keep personal and project preferences private.

Before adding behavior, identify the user benefit and responsible component.
Prefer deletion, native capabilities, configuration or clearer instructions.
Reviewers must challenge duplication, unnecessary restrictions and maintenance cost.
Agree with the owner before changing responsibilities or restoring retired behavior.
Record significant decisions and rationale in the architecture guide.

## Contributor safeguards

- Keep runtime under `skill/`, tests outside it and the opt-in installer at the root.
  Use Python 3.10+ and its standard library. New dependencies require approval.
- Use Python 3.13+ on macOS for process control. Install pinned tools outside
  the checkout via `make install-tools` (Python 3.11+ on Linux).
  Use Git, Make, ripgrep and OpenSSL. See [development](docs/development.md) and `make help`.
  Run `make check` (syntax) and `make test` (regressions).
- Preserve [safeguards](docs/safeguards.md), authorization, pause boundaries, checkout identity,
  single-writer locking, STOP, deadlines, cleanup, warning and retry thresholds, bounded corrections and
  independent review. Never weaken controls or tests to pass.
- Test offline with disposable homes, checkouts, workers, session records and installs.
  Cover failures and partial edits. Leave operational installs, clients, launchers,
  settings, permissions, services and consumer projects untouched. Never link this checkout into a live install.
  Keep secrets, real traces, assignments, private paths and infrastructure out of Git.
- Document defaults, trust boundaries and limits. Label proposals. For option, default or command changes,
  update README, Unreleased changelog and [CLI reference](docs/cli.md) together.
  Keep versions consistent with `skill/VERSION`.
- Preserve user work, Git identity and remotes. Review all changes. Stage only intended files when authorized.
  Check staged whitespace and rerun `make qa` before acceptance.
  Commit only when authorized. Never publish automatically.

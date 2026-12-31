# Developing Qwen Handoff

This is the canonical project guide for Codex and Qwen Code.
[SKILL.md](skill/SKILL.md) governs consumer use. Delegation and live
inference require separate authorization.

## Design and review

Keep Handoff lightweight and independent of project, language, provider and model.
Contributors and reviewers must apply the [design decisions](docs/architecture.md#design-decisions).

- Codex owns architecture, assignments, independent review, authorized local Git work and acceptance.
  Minimize Codex interaction and duplicate work. Run only approved supervisor checks.
- Projects define conventions and verification. Qwen follows editable instructions
  for formatting, linting, tests and corrections. Qwen runs full project QA after the
  last edit of each development part and attempt or reports blocked.
- Qwen Code owns its environment, tools, permissions, approvals, provider behavior
  and retry policy. Observe native behavior. Never override decisions, reproduce client policy,
  replace native tools or duplicate permission enforcement.
- Handoff provides dependable execution, observations and essential safeguards.
  Relay refusals promptly. Attribute claims to Qwen. Ready means awaiting review.
  Never infer success or failure from uncertain evidence.

Prefer observation and informed supervision. Before imposing a restriction,
apply the [proportionality test](docs/architecture.md#evaluate-a-proposed-change).
Avoid making projects configure around Handoff or interrupting legitimate work
for its size, duration or consumption alone.

Keep every batch bounded by the existing deadline. Qwen Code owns internal
retries. Predictive retry supervision is retired because stream notices and
request records cannot reliably explain client decisions. Do not reintroduce
it without a future owner-approved architectural decision demonstrating a
compelling need and reliable observable evidence.

Preserve the distinction between implementation quality and execution
reliability. Derive recurring counts from evidence. Leave attribution,
optional verification scope and acceptance to independent review.
Prefer simplification and native capabilities. Document significant decisions
and upstream limits in the architecture guide.

## Contributor safeguards

- Keep runtime in `skill/`, tests outside it and the opt-in installer at the root.
  Use Python 3.10+ and the standard library. New dependencies require approval.
- Follow [development setup](docs/development.md) and `make help`. Use Python 3.13+
  on macOS or 3.11+ for Linux QA. Install pinned tools externally with
  `make install-tools`. Run `make check` and `make test`.
- Preserve [safeguards](docs/safeguards.md), authorization, pause boundaries,
  checkout identity, single-writer locking, STOP, deadlines, cleanup, warning, idle and repetition thresholds,
  bounded corrections and independent review. Never weaken controls or tests to pass.
- Test offline with disposable homes, checkouts, workers, records and installs.
  Cover failures and partial edits. Leave operational systems, settings and
  consumer projects untouched. Never link this checkout into a live install.
  Keep secrets, real traces, assignments, private paths and infrastructure out of Git.
- Document defaults, trust boundaries and limitations. Label proposals.
  For option, default or command changes update README, Unreleased changelog
  and [CLI reference](docs/cli.md) together. Match `skill/VERSION`.
- Write standalone prompts for a fresh chat. Include complete HTTPS URLs
  for needed resources, keep each URL intact when copied and state what
  requires approval. Only clear follow-ups may assume earlier context.

## Git and branch management

Follow the [branch management policy](docs/development.md#branch-management).

- Use [purpose-based names](skill/SKILL.md#name-a-development-branch) for necessary,
  authorized branches. Preserve existing names and report host-assigned prefixes.
- Preserve user work, Git identity and remotes. Review the diff. Stage only
  intended files when authorized. Check staged whitespace and run `make qa`
  before acceptance. Apply the [release criteria](docs/release.md#acceptance-criteria).
  Commit locally only when authorized.
- Leave merges, pushes, tagging and publication to the repository owner.
  Provide verified, copyable commands when requested.
- Recommend local cleanup only after verifying that `origin/main` contains
  every branch commit and GitLab CI passed for that revision of `main`.
  Preserve unpublished work. Never force-delete branches during routine
  cleanup. Retain remote branches unless the owner explicitly requests deletion.

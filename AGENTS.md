# Developing Qwen Handoff

These instructions govern changes to the toolkit. [SKILL.md](skill/SKILL.md)
governs delegated work in a consuming checkout and [docs/cli.md](docs/cli.md)
is the operator-facing reference. Developing this project does not authorize
delegation or live inference.

- Keep the foreground supervisor, client retry evidence and scoped tools
  small and distinct. Keep runtime files under `skill/`, the opt-in installer
  at the repository root, optional language guidance in its references and
  development tests outside it. Use Python 3.10+ and the standard library.
  Obtain approval for new dependencies.
- Provision pinned tools with `make install-tools` on Python 3.11+ outside the checkout.
  Run `make help` for targets, `make check` for syntax, `make test` for isolated
  regressions and `make qa` for static checks and covered tests before acceptance. Use Git, Make and ripgrep
  on PATH. Only `make test-integration-go` requires gofmt. Keep tests offline with temporary homes and checkouts,
  synthetic workers and synthetic session records. Exercise failure paths,
  partial edits and negative cases for each behavior change.
- When runner options, defaults or helper commands change, update `README.md`,
  the Unreleased section of `CHANGELOG.md` and [docs/cli.md](docs/cli.md) in
  the same change. Keep `skill/VERSION` and the documented versions
  consistent.
- Preserve authorization and pause boundaries, single-writer locking, Git
  identity checks, STOP, process cleanup, warning and guard thresholds, search
  grants and limits, shell exclusions, restricted formatting, validation
  receipts, bounded corrections and independent acceptance. Check
  [safeguards](docs/safeguards.md) before changing policy. Never weaken tests
  or controls to get a pass.
- Leave installed skills, launchers, clients, settings, permissions, inference
  services and consumer projects untouched. Test installation only in disposable
  synthetic destinations. Never link this tree into a live installation.
  Keep secrets, real traces, assignments, private paths, infrastructure and consumer guidance out of Git.
- Keep development and operation separate. Test the development runner
  with synthetic fixtures and offline checks only. Installing the skill, maintaining private
  profiles and running live batches are operator duties that follow the
  public docs and explicit authorization.
- Document actual defaults, trust boundaries and limitations. Label proposals
  separately. Review all changed and new files, stage only intended files,
  check staged whitespace and rerun QA. Preserve user edits, Git identity and
  remotes. Commit only when authorized. Never publish automatically.

# Developing Qwen Handoff

These instructions govern changes to the toolkit. [SKILL.md](skill/SKILL.md)
governs delegated work in a consuming checkout. Developing this project does
not authorize delegation or live inference.

- Keep the foreground supervisor, client retry evidence and scoped tools
  small and distinct. Keep runtime files under `skill/`, optional language
  guidance in its references, and development tests outside it. Use Python
  3.10+ and the standard library. Obtain approval for new dependencies.
- Run `make help` for targets, `make check` for syntax, `make test` for isolated
  regressions and `make qa` for both before acceptance. Use Git, Make, ripgrep
  and gofmt on PATH. Keep tests offline with temporary homes and checkouts,
  synthetic workers and synthetic session records. Exercise failure paths,
  partial edits and negative cases for each behavior change.
- Preserve authorization and pause boundaries, single-writer locking, Git
  identity checks, STOP, process cleanup, warning and guard thresholds, search
  grants and limits, shell exclusions, restricted formatting, validation
  receipts, bounded corrections and independent acceptance. Check
  [safeguards](docs/safeguards.md) before changing policy. Never weaken tests
  or controls to get a pass.
- Leave installed skills, launchers, clients, settings, permissions, inference
  services and consumer projects untouched. Never install or link this tree
  as part of development or QA. Keep secrets, real traces, assignments,
  private paths, infrastructure and consumer guidance out of Git.
- Document actual defaults, trust boundaries and limitations. Label proposals
  separately. Review all changed and new files, stage only intended files,
  check staged whitespace and rerun QA. Preserve user edits, Git identity and
  remotes. Commit only when authorized. Never publish automatically.

# Changelog

## Unreleased

- Established the independent skill tree and preserved 48 offline regressions
  using sanitized fixtures and a disposable test environment.
- Made model selection explicit with required `--model`. Moved Go instructions
  behind `--go` and separated host waiting guidance from the generic workflow.
- Removed consumer-specific assignment instructions and unsupported assumptions
  about the checks performed by a project's Makefile.
- Added offline Make targets and synthetic CLI, monitoring, validation,
  cancellation and edit-preservation tests.
- Documented launcher dependencies, compatibility assumptions, operational
  safeguards and proposed portability work.

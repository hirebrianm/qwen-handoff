# Changelog

## Unreleased

- Added strict private v1 profiles, canonical checkout identity and directory
  locking, direct client launch, optional wrappers and isolated work areas.
- Kept legacy launcher routing behind an explicit switch. Isolated offline
  fixtures from protected temporary paths supplied by external clients.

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

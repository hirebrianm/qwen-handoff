# Qwen Handoff v0.1.0

Qwen Handoff brings Qwen Code into a Codex development session. Agree on
one behavior and its acceptance criteria, delegate implementation and
project QA, then review the actual changes with Codex.

## Getting started

Use the [Codex installation prompt](../README.md#install-with-codex)
or [manual installation](installation.md) with a verified stable release.
Start with a [passive assessment](onboarding.md). The [tutorial](tutorial.md)
walks through a failing test and a correction in a disposable project.
For an existing installation, stop workers, preserve the installer, profiles
and backups, then follow [maintenance](installation.md#upgrade-rollback-and-removal).

## What to expect

- Use your existing [Qwen Code configuration](providers.md). Check the
  selected model, account, endpoint, permissions and hooks before sharing
  code. Hosted tool support and costs vary by provider.
- Describe formatting, lint and full QA in the assignment or a private
  [verification block](configuration.md#validation-compatibility). Project
  text can override a user default. Make is optional.
- Codex sizes assignments around the work and time available. A target
  ends dispatch. A hard deadline stops work. Each batch has a four-hour
  default deadline shared across parts, checks and corrections.
- Codex groups routine progress, relays blockers immediately and reports
  the outcome when the session ends. The [session report](faq.md#cost-and-speed)
  shows worker time and share, first-pass acceptance, unfinished work and
  remaining allowances. Missing measurements are explicit.

## Limits to keep in mind

Native tools can write even during an investigation. Back up valuable
edits. A stop leaves partial work in place. Handoff cannot certify what
a worker ran or recover overwritten files. Codex reviews the diff and
available evidence before acceptance. See [validation](validation.md)
and [recovery](diagnostics.md#operator-recovery).

Copyright 2026 Brian McGowan. Licensed under [Apache-2.0](../LICENSE).

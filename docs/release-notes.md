# Qwen Handoff v0.1.0-rc.6

Qwen Code chooses its own approval mode and tools on every launch. Review
the effective mode before upgrading. A permissive configuration can allow
writes and commands without prompting, including during investigations.

## Changes from RC5

- This unpublished correction removes private routing and temporary client
  homes. Back up RC5 and [review the migration](configuration.md#native-permissions-and-migration)
  before changing a selected profile or launcher. Verify the native account,
  endpoint, global instructions, hooks and permission decisions explicitly.
- A native Make result is now `qa_evidence=command_only`. Retire readers
  of `qa_passed` and `passed`. See [CLI outcomes](cli.md#outcomes).
  Keep project execution evidence separate from acceptance.
- Retired `--read-only` and `--validate-read-only` commands fail before
  launch. Use `--investigate` for a request for findings under normal
  native permissions. Add `--validate-investigation` for approved checks.
  If access must be limited, configure Qwen or the operating system.
- A recognized [native refusal or unavailable core tool](diagnostics.md#permission-reports)
  stops the batch without retry. Codex relays it immediately. The final
  record reports retained work. Routine updates can group related items.
  A running host is required to post chat messages.
- With a Make QA plan Qwen runs full QA after the last edit on each
  implementation attempt. A bare Make command must resolve to the configured
  program on the launch PATH. Handoff runs non-Make plans and explicit extra
  checks. Codex reviews changes and may run one final QA and build.

## Install or upgrade

Use macOS or Linux with Python 3.10+, Git, Codex and a compatible Qwen Code
client. Verify the source archive against the approved digest and follow
[installation](installation.md) or [the RC5 upgrade steps](installation.md#from-rc5-to-rc6).
Then ask Codex to **Use $qwen-handoff for this project**. Start with
[passive assessment](onboarding.md) and review the proposed checks before
running any project code.

Keep your RC5 backup. Review existing guidance for the old QA server,
shell bans and signed receipts. Move retired formatter settings into project
guidance. The default client can load credentials, hooks and ancestor
settings. Review [the client environment](configuration.md#client-environment)
before the first assignment. A profile alone cannot grant shell access.

## Acceptance and limitations

Disposable Qwen Code 0.30.6 trials used scripted loopback responses.
A real run and a dry run could return identical tool results. The
[examples](validation.md) reject common unsafe Make modes at parse time.
Verify your own setup before unattended work. No live provider or model
compatibility is certified.

QA evidence depends on a trusted client and is unsigned. Handoff
does not sandbox shell commands or restore overwritten files. Review
the full diff, preserve existing work and verify any ignored inputs that
affect validation. Test your provider and permissions in a disposable
project before unattended work.

This is a release candidate. Feedback on native permissions, QA reporting
and migration is welcome. Include the client version and a minimal
reproduction. Keep private settings, credentials and raw transcripts local.

Copyright 2026 Brian McGowan. Licensed under [Apache-2.0](../LICENSE).

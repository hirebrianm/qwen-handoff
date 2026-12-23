# Qwen Handoff v0.1.0-rc.5

RC5 puts routine quality checks in the same Qwen Code session as the
implementation. Discuss the design with Codex, agree on the scope and let
Qwen edit, format, run the project's checks and correct its own failures.
Codex reviews each result and can run one final QA and build for the session.

## What changes for a project

- Qwen Code uses its native tools and permissions in the selected checkout.
  Handoff no longer starts a tool server, filters the tool inventory or
  requires a separate formatter configuration.
- For a reviewed Make project, put the verified absolute Make executable
  and `qa` in [per-part checks](validation.md#running-an-approved-plan).
  Include lint and tests in that target. Qwen must pass full QA after its
  last edit on every implementation, correction and recovery.
- Handoff matches the foreground command to its native result and checks
  for later changes. A Make-only delivery with `checks_passed=0` is expected.
  The per-attempt outcome should be `developer_qa_passed`. Additional
  commands and [non-Make plans](../examples/README.md#without-make) still
  run under the supervisor.
- Numbered assignments emit progress with local time, branch and phase.
  Codex reports progress in the conversation and decides when to accept
  the work. A runner cannot reopen a closed chat.

## Install or upgrade

Use macOS or Linux with Python 3.10+, Git, Codex and a compatible Qwen Code
client. Verify the source archive against the approved digest and follow
[installation](installation.md) or [the RC4 upgrade steps](installation.md#from-rc4-to-rc5).
Then ask Codex to **Use $qwen-handoff for this project**. Start with
[passive assessment](onboarding.md) and review the proposed checks before
running any project code.

Keep your RC4 backup. Review existing guidance for the old QA server,
shell bans and signed receipts. Move retired formatter settings into project
guidance. The default client can load credentials, hooks and ancestor
settings. Review [private routing and native permissions](configuration.md#client-isolation)
before the first assignment. A profile alone cannot grant shell access.

## Acceptance and limitations

Live trials with Qwen Code 0.30.6 on macOS exercised new and existing
files, a missing final newline, failing lint and tests, corrections,
private routing, cancellation and deadlines. The client can report
successful shell output without an exit-code line. RC5 recognizes this
form and still requires an explicit successful client result.

Evidence depends on a trusted client. It is no longer signed. Handoff
does not sandbox shell commands or restore overwritten files. Review
the full diff, preserve existing work and verify any ignored inputs that
affect validation. Test your provider and permissions in a disposable
project before unattended work.

This is a release candidate. Feedback on native permissions, QA reporting
and migration is welcome. Include the client version and a minimal
reproduction. Keep private settings, credentials and raw transcripts local.

Copyright 2026 Brian McGowan. Licensed under [Apache-2.0](../LICENSE).

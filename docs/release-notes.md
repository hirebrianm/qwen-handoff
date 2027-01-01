# Qwen Handoff v0.1.2

Use your AI coding assistant to plan a change, delegate implementation
and checks to Qwen Code, and review the result in one conversation.
[Start in chat](getting-started.md#guided-setup) or
[prepare an existing project](onboarding.md#onboard-an-existing-project).

## What's new

- **Supervisor choice.** The skill separates supervision from host setup.
  Codex is the only operationally verified supervisor. For another assistant,
  [check its capabilities](supervisors.md#before-installing) before installing.
  Alternative supervisors remain experimental. Qwen Code is required.
- **Guided setup.** [Connect a model](providers.md#connect-in-chat),
  find its ID and try the [disposable exercise](tutorial.md#short-compatibility-trial).
  Keep your project's existing verification tools.
- **Clearer review.** The supervisor carries verified findings into focused
  corrections. Reports flag differences between worker claims and direct
  Make QA outcomes in the same attempt. A single run can cover many tests
  and packages. Check the approved plan and actual results before acceptance.
- **Visible costs.** [Diagnostics](cli.md#expenditure-diagnostics) show
  large generations, requested effort, missing usage and the combined cost
  of corrections and recoveries. Coverage can be partial. An effort request
  cannot guarantee provider behavior or impose a numerical token budget.

## Release notices and privacy

By default, during authorized development setup the supervisor can check
GitHub at most once a week and announce a newer stable release once.
GitHub sees connection details including your IP address. The check sends
no project details, credentials or inference data. There is no background
service or automatic upgrade. [Disable checks before first use](prompts.md#automatic-checks)
or [check manually](prompts.md#check-or-upgrade-handoff).

## Upgrade or roll back

Users of v0.1.1 and earlier need a [guided upgrade](prompts.md#upgrade-with-approval)
to receive notices. Stop workers and preserve any existing backup first.
Use the verified **v0.1.2 installer** for both upgrade and rollback.
[Layout 11](installation.md#upgrade-rollback-and-removal) installs 17 files.
Version 2 project profiles remain compatible. Older versions may reject
the new user preference. Keep a [compatible settings copy](configuration.md#automatic-release-checks)
for rollback. Confirm discovery in a fresh conversation.

Copyright 2026 Brian McGowan. Licensed under [Apache-2.0](../LICENSE).

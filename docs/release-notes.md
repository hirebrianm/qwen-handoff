# Qwen Handoff v0.1.0-rc.3

This is the third release candidate for v0.1.0. Try it in a disposable
checkout before you consider replacing an existing workflow.

I built Qwen Handoff so I could spend more of my time with Codex on design
decisions and code review. Once we agree on a plan, Codex can give Qwen Code
a small implementation task with explicit boundaries and a way to test the
result. You can use a local model or another compatible Qwen Code backend.

## Changes since RC2

- New-file creation refuses collisions. Edit an existing file with a unique
  anchor or append. Whole replacement requires a separate exact grant.
- Preserve actual pre-edit working copies outside the checkout. Preview
  recovery before applying it. Suspicious cumulative losses stop for
  independent review even when checks pass. Verified formatter changes
  remain recoverable when supervisor formatting invalidates developer
  evidence. Repeated formatter output does not inflate loss counts.
- Configure independent full Make QA in `checks` after every part.
  Reserve `final_checks` for extra checks on the combined result.
- See classified tool failures and read-range counts, distinguish completed
  investigations from validated work and check retained paths after STOP.
- Start with the [guided tutorial](tutorial.md), try the [consumer
  examples](../examples/README.md) and adapt the [prompt cookbook](prompts.md).

## What a handoff looks like

- Assess a checkout without running project code. Review its identity,
  choose a model and approve a validation plan in a private profile.
- Give Qwen a focused brief. Scoped search, explicit edit boundaries and a
  checkout lock help keep the work on task. The worker receives the full
  brief without the path to the supervisor's private assignment record.
- Let the project define its own tools. With approved Make targets, Qwen can
  run quick checks and must finish with fresh full QA. Without Make, approve
  explicit command vectors for the supervisor. Formatting requires an
  approved executable and named files.
- The supervisor independently runs the approved checks. A failed check can
  prompt a targeted correction. A successful handoff still needs human or
  supervising host review of the complete diff.
- Follow progress by local time, branch and assignment number. Use a deadline
  or a STOP file to interrupt work. Inspect retained edits before explicitly
  authorizing recovery.

## Try the candidate

On macOS or Linux, use Python 3.10+, Git with absolute rev-parse paths,
ripgrep, POSIX directory locks, fwalk and waitid with WNOWAIT. Install zone
data for named deadlines. The installer and supervisor use the Python
standard library. Live work also requires a compatible Qwen Code client,
an approved model and backend, and the project's own tools.

Verify the source archive against its checksum and review the source.
From the extracted directory, preview installation in a new private location
and apply it only after checking the destination.

```sh
python3 -I -B install.py --version
parent=$(mktemp -d)
parent=$(cd "$parent" && pwd -P)
DEST="$parent/qwen-handoff"
python3 -I -B install.py install --dest "$DEST"
python3 -I -B install.py install --dest "$DEST" --apply
python3 -I -B install.py status --dest "$DEST"
```

Expect version `0.1.0-rc.3`. Follow the README quick start to initialize
configuration outside the checkout, assess a test project and create a
private profile. Run the preflight doctor before starting a live assignment.

## Compatibility and trust

Disposable RC3 trials with Qwen Code 0.30.6 and a local model on Apple
Silicon macOS exercised isolated investigation, guarded creation,
substitution, replacement denial and approval, correction and Make QA.
Review for duplicates and unrelated changes even when tests pass.
Other clients and routes need separate verification. No hosted inference
was tested.

Tool restrictions and evidence checks do not sandbox the client. Approved
commands can execute checkout code and access local files or the network.
Review the actual startup inventory, executable paths, dependencies and
project checks. Stop if the client advertises unexpected authority. A lock
cannot prevent unrelated processes from editing files.

## Upgrading from RC2

Stop assignments, back up the current installation and configuration,
and verify any earlier rollback slot before moving it to private storage.
Keep valid schema 1 profiles. Review every assignment for independent
read and write grants. Never infer replacement authority from an edit
grant. Use `--allow-replace` only for deliberate single-part regeneration.
Legacy native writes are disabled. Review storage bounds, retention,
file metadata limitations and the [recovery procedure](editing.md).
Rehearse the managed upgrade and rollback before real work.

## Upgrading from RC1 or a development build

Stop assignments before upgrading. Keep private copies of the RC1 profiles.
Existing invocations need reviewed file or search grants. Use a separate
profile for the candidate. See the [migration guide](configuration.md#rc1-migration-and-assignment-permissions).
Select private client routing explicitly. Unrestricted legacy reads require
a separate opt-in. Clients omitting startup inventory now fail closed.
Use [installation and rollback](installation.md) to rehearse the switch.

Back up the skill and profiles first. The preview-first installer writes
manifest v5 and recognizes exact v1, v2, v3 and v4 layouts for upgrade and
rollback. The earlier `0.2.0-dev` label was unpublished. For an unmanaged
installation, rehearse a separate fresh install and preserve the original
tree for recovery. See `docs/installation.md`.

Legacy `--go`, the `go` profile field and direct `gofmt` write checks are
rejected. Migrate guidance and checks to a separate reviewed profile using
`docs/configuration.md`. Assessment consumers should read
`indicators.manifests` in place of the old language flags.

## Feedback and license

Please report installation, tool inventory, validation or recovery problems.
Include the operating system, Python and Qwen Code versions, a minimal
reproduction and the expected and observed results. Remove credentials,
private paths, prompts, source and client logs before sharing.

Copyright 2026 Brian McGowan. Licensed under the Apache License 2.0
(SPDX `Apache-2.0`). The archive and installed skill include LICENSE.

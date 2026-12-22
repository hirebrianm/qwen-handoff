# Qwen Handoff v0.1.0-rc.1

This is the first release candidate for v0.1.0. Try it in a disposable
checkout before you consider replacing an existing workflow.

I built Qwen Handoff so I could spend more of my time with Codex on design
decisions and code review. Once we agree on a plan, Codex can give Qwen Code
a small implementation task with explicit boundaries and a way to test the
result. You can use a local model or another compatible Qwen Code backend.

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

Expect version `0.1.0-rc.1`. Follow the README quick start to initialize
configuration outside the checkout, assess a test project and create a
private profile. Run the preflight doctor before starting a live assignment.

## Compatibility and trust

The preceding development build was exercised with Qwen Code 0.30.6 on
Apple Silicon macOS using a local model. Disposable Go, Python, Ruby and
mixed-language projects covered Make and explicit non-Make validation.
The candidate retains that runtime. Other client versions, platforms and
backends need their own live checks.

Tool restrictions and evidence checks do not sandbox the client. Approved
commands can execute checkout code and access local files or the network.
Review the actual startup inventory, executable paths, dependencies and
project checks. Stop if the client advertises unexpected authority. A lock
cannot prevent unrelated processes from editing files.

## Upgrading from a development build

Back up the skill and profiles first. The preview-first installer writes
manifest v4 and recognizes exact v1, v2 and v3 layouts for upgrade and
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

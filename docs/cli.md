# CLI reference

Version 0.1.0-rc.6. Run every entry point with `python3 -I -B` and an absolute
path so no bytecode is created in the tree. The runner is
`skill/scripts/run.py`. The helpers are `install.py` at the repository root
and `skill/scripts/config.py`, `assess.py` and `doctor.py` next to the
runner. In an installed copy, replace `skill/` with the installation
directory, for example `"$DEST/scripts/run.py"`.

For parallel `make test`, sequential `make test-profile` and covered QA,
see [development](development.md). The TLS fixtures use an `openssl` executable
on PATH and temporary certificates. They require no network connection.

## Runner

```text
python3 -I -B /absolute/path/to/skill/scripts/run.py BRIEF.md [options]
```

The runner reads each nonempty assignment file, changes to the canonical Git
root and locks the checkout for the batch. An existing HEAD is required. The
runner never creates branches, commits or publishes. Stdout carries the
published batch events. Pass `--help` to inspect options without launching a
worker.

### Options

| Option | Default | Meaning |
| --- | --- | --- |
| `BRIEF` (positional) | required | Private assignment file with the brief text |
| `--next FILE` | none | Repeatable. Next related assignment in a fresh worker context. Needs a per-part check |
| `--final-check CMD` | none | Full Make QA belongs to Qwen. Other checks run after this invocation’s last part |
| `--inspect-first` | off | Single part without scheduled checks. Native access stays unchanged. Ends as unverified attention |
| `--investigate` | off | Request findings under native permissions. No developer QA claim |
| `--validate-investigation` | off | Enable explicitly approved supervisor checks for analysis |
| `--client-settings FILE` | none | Private absolute routing file. Overrides the profile for this launch and selects a temporary home |
| `--context-file FILE` | none | Private absolute UTF-8 facts file outside checkout, 1 to 8192 bytes |
| `--unit LABEL` | batch directory name | Short behavioral label shared by follow-up attempts |
| `--item N` | absent | Positive host plan number, preserved through repairs |
| `--total N` | absent | Known plan size, requires item and cannot be smaller |
| `--milestone TEXT`, `--label TEXT` | absent | Nonblank printable status values up to 80 characters each |
| `--kind KIND` | `initial` | One of `initial`, `correction`, `recovery` |
| `--profile NAME` | none | Named profile under `~/.config/qwen-handoff/projects/` |
| `--launcher PATH` | `qwen` on PATH | Absolute normalized trusted client executable outside the checkout |
| `--legacy-launcher` | off | Verified qwen-project wrapper with external storage |
| `--model ID` | required | Explicit Qwen Code model identifier. A selected profile can inherit it from `user.json` |
| `--verified-output-limit N` | none | Positive operator-verified token cap, abandoned-response detection metadata only |
| `--check CMD` | none | Repeatable. Full Make QA belongs to Qwen. Other commands run as argument lists after each part |
| `--repairs N` | 1 | Supervisor check repairs per part, one of 0, 1 or 2 |
| `--protect PATH` | none | Repeatable. Extra validation dependency frozen for the batch |
| `--check-timeout S` | 120 | Per extra supervisor check in seconds, 1 to 3600 |
| `--warn S` | 600 | Quiet warning threshold in seconds |
| `--idle S` | 1200 | Quiet stop threshold in seconds |
| `--limit S` | unlimited | Total batch deadline in seconds |

Item, total, milestone and label are reporting metadata. They do not change
the worker's permissions or the time budget.
Qwen Code chooses its approval mode for every task. The runner does
not set tool grants, exclusions, approval mode or plan mode.
Keep `--unit` stable across corrections and recovery. Avoid sensitive text.
`--limit` covers preflight after argument parsing and all parts and retries.
See [host guidance](../skill/references/codex-waiting.md) for resolving a cutoff.

### Selection rules

- A model is required. An explicit `--model` wins over the profile and then
  the `user.json` default. Without a profile, pass `--model` on the CLI.
- A profile owns launcher and validation commands. Omit CLI checks and
  launcher overrides when using it. Inspection withholds configured checks.
  The command line can override the model or client routing and add protected
  inputs. Doctor checks profile routing, so verify launch overrides separately.
- Use `--check 'make qa'` to require Qwen to run full QA on every part.
  A literal root `qa:` Make target requires full QA for implementation.
  The supervisor never repeats that command for implementation, even if
  both lists include it. Other final checks run once per invocation.
  Codex may run a final QA and build separately at the end of a session.
  See [validation](validation.md) for developer QA and fast feedback.
- `--inspect-first` is a single unverified pass. `--investigate` requests
  findings with no automatic validation. To run explicitly approved checks
  add `--validate-investigation`. Neither option restricts Qwen's tools.
  Review changes and require fresh developer QA for implementation work.
- Use trusted external executables. Keep `0 < warn < idle` and positive
  limits. [Review migration](configuration.md#native-permissions-and-migration)
  before upgrading an existing project.

### Outcomes

- `review` with `qa_passed=true` and exit 0 follows successful validation of
  every part. For a Make-only implementation, expect `developer_qa_passed`
  in the pass record and `checks_passed=0` because the supervisor ran no
  commands. With extra checks the pass outcome is `checks_passed`.
  Codex still reviews the diff.
- A completed analysis without checks returns `review` and `qa_passed=false`.
  With explicit validation, `qa_passed=true` covers the requested supervisor
  checks alone. Neither result establishes implementation QA.
  Review any reported changes even for an investigation.
- A `permission` event signals a native refusal or need for confirmation.
  Relay it promptly, even without `--item`. The event includes `permission_issue`
  and may include `client_mode` and `permission_during_qa`. The batch stops
  without retry. Check the final `attention` record for retained changes.
  See [operator guidance](diagnostics.md#permission-reports).
- `attention` and a nonzero exit cover guard stops, timeouts, check failures,
  blocked reports, interruptions and inspection runs. Partial edits stay in
  the working tree.
- Argument errors exit through argparse with a usage message.
- The batch directory holds `status.json`, per-attempt `pass-*.json`, check
  logs and assignment records. Create an empty `STOP` file in the batch
  directory to request a stop. Confirm termination before resuming.

With `--item`, each phase emits a `progress` event. Status and events include `progress_line`, for
example `7:42 PM CST | feature/example | #7/17 | tests finished`. The timestamp
uses the host timezone. The branch describes the verified launch identity,
or `detached-` plus the short commit. A branch change stops the batch.
The host supplies the number, optional total and optional activity label.
The runner appends the phase. Hosts can [group events for chat](../skill/SKILL.md#report-useful-progress).
A finished worker still requires independent
acceptance. A stopped worker needs review of its reason and retained edits.

Guard stops report `reasoning_only`, `output_limit` or
`repetitive_generation` with a reason to preserve edits and reassess. See
[safeguards](safeguards.md) for thresholds and [diagnostics](diagnostics.md)
for client and recovery details.

## install.py

```text
python3 -I -B /absolute/path/to/install.py COMMAND --dest /absolute/.../qwen-handoff [--apply]
```

- Commands are `install`, `upgrade`, `rollback`, `uninstall` and `status`.
- `--dest` is required, absolute, symlink-free and must end in the exact
  leaf `qwen-handoff` inside an owned private parent directory.
- Preview is the default. `--apply` performs the mutation.
- `--version` prints the skill version and exits.
- Install and upgrade verify Git and POSIX `waitid` with `WNOWAIT`
  and `fwalk` support in Python. See [installation](installation.md).

## config.py

```text
python3 -I -B /absolute/path/to/skill/scripts/config.py --init [--apply]
```

Prepares `~/.config/qwen-handoff/` outside any checkout. Preview is the
default and refuses unsafe existing state. `--apply` creates only the missing
pieces and never overwrites existing settings. No other flags are accepted.
See [configuration](configuration.md).

## assess.py

```text
python3 -I -B /absolute/path/to/skill/scripts/assess.py [/absolute/path/to/project]
```

Prints a read-only report with the canonical identity, bounded indicators,
untrusted suggestions and risks. The directory defaults to the current
working directory. Run it from outside the checkout. See
[onboarding](onboarding.md).

## doctor.py

```text
python3 -I -B /absolute/path/to/skill/scripts/doctor.py --profile NAME
python3 -I -B /absolute/path/to/skill/scripts/doctor.py --model MODEL_ID --launcher /absolute/path/to/client
```

Read-only preflight for checkout identity, HEAD, private routing, model selection,
launcher and validation executables. Doctor does not launch Qwen or verify
effective permissions. A missing plan produces a warning.
Missing prerequisites, invalid external configuration or identity mismatch
exit nonzero. A profile owns its launcher, so omit `--launcher` with
`--profile`. See [diagnostics](diagnostics.md).

## Troubleshooting common errors

| Message | Cause and response |
| --- | --- |
| `specify a nonempty --model or configure a model` | No model was supplied. Pass `--model` or set `model` in the selected profile or `user.json` |
| `a profile owns launcher and validation commands` | Drop `--launcher`, `--legacy-launcher`, `--check` or `--final-check` when using `--profile` |
| `checkout identity does not match the expected profile` | The profile identity is stale. Re-run the assessment after moving, replacing or switching worktrees |
| `checkout is already locked by another writer` | Another batch or writer owns the checkout. Wait for it or stop it, then retry |
| `declare project QA with --check or --final-check` | Add the trusted final check or an exact `make qa` argv |
| `project QA required: include --check 'make qa' for each part` | The `Makefile` declares a `qa` target. Pass that exact command |
| `inspection must be a single part without execution` | `--inspect-first` takes no `--next`, `--check` or `--final-check` |
| `validation executable not found` | Resolve the tool to a trusted absolute path outside the checkout |
| Project version rejected | Reassess native access and separate write steps from validation |
| `PATH must exclude the checkout and its subdirectories` | Use trusted external tools, including virtual environments outside the checkout |
| `qwen launcher not found on PATH` | Install a compatible client or pass `--launcher`. PATH entries must be absolute |
| `qwen-project is unavailable` | Legacy mode needs the external wrapper on PATH |
| `safe worker cleanup requires waitid with WNOWAIT` | The platform lacks required POSIX facilities |
| `check <n> exit <code>, see check-*.log` | A trusted check failed. Read the private log, fix in scope and rerun |
| `native developer make qa missing, stale or failed` | Developer QA is absent, failed or predates an edit. Reassess with a narrower brief |
| `Git HEAD or branch changed during batch` | A concurrent writer acted. Preserve edits, review the tree and rerun |
| `stop requested` | A `STOP` file appeared. Confirm cleanup and retained edits |
| `unverified changes require inspection and project QA` | The expected ending of `--inspect-first`. Inspection and QA remain outstanding |
| Native tool or permission denied | Review the client policy and scope. Stop if authorization is insufficient |

Argument validation errors such as `empty check`, `empty assignment`,
`check timeout must be 1 to 3600 seconds` and
`need 0 < warn < idle and a positive limit if specified` exit with a usage
message. Correct the value and rerun.

# CLI reference

Version 0.1.0-rc.3. Run every entry point with `python3 -I -B` and an absolute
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
| `--next FILE` | none | Repeatable. Next related assignment in a fresh worker context. Needs `--check` at every boundary |
| `--final-check CMD` | none | Repeatable. Trusted argv run against the combined result after the final part |
| `--inspect-first` | off | Single part with worker edits allowed and all validation withheld. Ends as unverified attention |
| `--allow-replace FILE` | none | Repeatable, existing exact edit grant only, single part. See [recovery](editing.md) |
| `--read-file FILE` | none | Repeatable exact checkout read grant |
| `--search-dir DIR` | none | Repeatable relative directory for names and text |
| `--search-root DIR` | none | Repeatable search grant, including external directories |
| `--read-only` | off | Single analysis without edits or developer checks |
| `--validate-read-only` | off | Enable explicitly approved supervisor checks for analysis |
| `--isolate-client` | automatic with grants | Require a private client home |
| `--client-settings FILE` | none | Private absolute routing file |
| `--context-file FILE` | none | Private absolute UTF-8 facts file outside checkout, 1 to 8192 bytes |
| `--legacy-tools` | off | Explicit unrestricted native RC1 reads and root search |
| `--allow-broad-search DIR` | none | Repeatable. Only for an explicitly required `/`, `/Users` or home root |
| `--unit LABEL` | batch directory name | Short behavioral label shared by follow-up attempts |
| `--item N` | absent | Positive host plan number, preserved through repairs |
| `--total N` | absent | Known plan size, requires item and cannot be smaller |
| `--milestone TEXT`, `--label TEXT` | absent | Nonblank printable status values up to 80 characters each |
| `--kind KIND` | `initial` | One of `initial`, `correction`, `recovery` |
| `--profile NAME` | none | Named profile under `~/.config/qwen-handoff/projects/` |
| `--launcher PATH` | `qwen` on PATH | Absolute normalized trusted client executable outside the checkout |
| `--legacy-launcher` | off | Opt in to the original external `qwen-project` wrapper and storage layout |
| `--model ID` | required | Explicit Qwen Code model identifier. A selected profile can inherit it from `user.json` |
| `--verified-output-limit N` | none | Positive operator-verified token cap, abandoned-response detection metadata only |
| `--formatter PATH` | none | External file-scoped formatter, CLI plans only |
| `--format-file PATH` | none | Repeat for each existing formatter target also listed in `--allow-edit` |
| `--developer-format` | off | Also run the approved CLI or profile formatter before developer full Make QA |
| `--check CMD` | none | Repeatable. Trusted argv string parsed with shlex, never a shell |
| `--repairs N` | 1 | Supervisor check repairs per part, one of 0, 1 or 2 |
| `--protect PATH` | none | Repeatable. Extra validation dependency frozen for the batch |
| `--allow-edit PATH` | none | Repeatable. Grant scoped writes only to these relative files |
| `--check-timeout S` | 120 | Per-check deadline in seconds, 1 to 3600 |
| `--warn S` | 600 | Quiet warning threshold in seconds |
| `--idle S` | 1200 | Quiet stop threshold in seconds |
| `--limit S` | unlimited | Total batch deadline in seconds |

These optional fields appear in status, event JSON and pass records only.
Keep `--unit` stable across corrections and recovery. Avoid sensitive text.
`--limit` covers preflight after argument parsing and all parts and retries.
See [host guidance](../skill/references/codex-waiting.md) for resolving a cutoff.

### Selection rules

- A model is required. An explicit `--model` wins over the profile and then
  the `user.json` default. Without a profile, pass `--model` on the CLI.
- A profile owns the launcher and validation commands. Combining `--profile`
  with `--launcher`, `--legacy-launcher`, `--check`, `--formatter` or `--final-check`
  is rejected. Set `formatter` in the profile and name targets on the CLI.
- Specify [grants and routing](configuration.md#rc1-migration-and-assignment-permissions).
  All modes require exact startup inventory. Broad search and the legacy
  launcher require `--legacy-tools`. Read-only validation requires an
  explicit plan and `--validate-read-only` and never requests repairs.
- Except for `--inspect-first` and `--read-only`, each batch needs `--final-check` or an exact `make qa` argv
  among its checks. A `qa:` target matched in the `Makefile` requires that
  exact argv. The heuristic cannot understand every Make construct, so
  inspect real project requirements. Prefer `--check 'make qa'` for each
  part. A final-only full check runs independently just at the last part.
- `--inspect-first` takes no checks and no `--next`. A symlinked `Makefile`
  requires inspection. Omit checks in this mode, even when the Makefile
  has a QA target. A selected profile’s checks are withheld automatically.
- Check executables must exist and resolve outside the checkout. Use a
  dedicated formatter for writes. [Migrate retired options](configuration.md#legacy-go-compatibility-migration).
- `--check-timeout` must be 1 to 3600 seconds. Thresholds need
  `0 < warn < idle` and a specified `--limit` must be positive.
- Exact `make qa-fast` followed by `make qa` with the same executable
  requires an exact startup tool inventory and exposes `mcp__scoped__make_qa_fast`. Use [validation](validation.md)
  for ordering, write boundaries and evidence requirements.
- In implementation mode, exact `make qa` enables the fixed developer tool `mcp__scoped__make_qa`,
  which accepts no arguments and runs any approved developer formatting before
  `make qa`. Missing, failed or stale evidence blocks review. Verified
  [formatter results](editing.md#formatter-results) can be recovered even
  when supervisor formatting invalidates a developer pass.

### Outcomes

- `review` with `qa_passed=true` and exit 0 follows successful validation of
  every part. Review the diff independently anyway.
- A completed analysis without checks returns `review` and `qa_passed=false`.
- `attention` and a nonzero exit cover guard stops, timeouts, check failures,
  blocked reports, interruptions and inspection runs. Partial edits stay in
  the working tree.
- Argument errors exit through argparse with a usage message.
- The batch directory holds `status.json`, per-attempt `pass-*.json`, check
  logs and assignment records. Create an empty `STOP` file in the batch
  directory to request a stop. Confirm termination before resuming.

With `--item`, private status and JSON events include `progress_line`, for
example `19:42 CST | feature/example | #7/17 | tests finished`. The timestamp
uses the host timezone. The branch describes the verified launch identity,
or `detached-` plus the short commit. A branch change stops the batch.
The host supplies the number, optional total and optional activity label.
The runner appends the phase. A finished worker still requires independent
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
- Install and upgrade verify Git, ripgrep and POSIX `waitid` with `WNOWAIT`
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

Read-only preflight for checkout identity, HEAD, ripgrep, model selection,
launcher and validation executables. A missing plan produces a warning.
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
| `another handoff owns this checkout` | The artifact lock is held by an active batch. Inspect its `status.json` before retrying |
| `declare project QA with --final-check` | Add the trusted final check or an exact `make qa` argv |
| `project QA required: include --check 'make qa' for each part` | The `Makefile` declares a `qa` target. Pass that exact command |
| `symlinked Makefile requires inspection` | Inspect the link manually before authorizing edits or checks |
| `inspection must be a single part without execution` | `--inspect-first` takes no `--next`, `--check` or `--final-check` |
| `validation executable not found` | Resolve the tool to a trusted absolute path outside the checkout |
| `retired write check` | Migrate to a file-scoped wrapper and explicit file permissions |
| `PATH must exclude the checkout and its subdirectories` | Use trusted external tools, including virtual environments outside the checkout |
| `qwen launcher not found on PATH` | Install a compatible client or pass `--launcher`. PATH entries must be absolute |
| `qwen-project is unavailable` | Legacy mode needs the external wrapper on PATH |
| `safe worker cleanup requires waitid with WNOWAIT` | The platform lacks required POSIX facilities |
| `check <n> exit <code>, see check-*.log` | A trusted check failed. Read the private log, fix in scope and rerun |
| `developer make qa missing, stale or failed` | Developer QA is absent, failed or predates an edit. Reassess with a narrower brief |
| `Git HEAD or branch changed during batch` | A concurrent writer acted. Preserve edits, review the tree and rerun |
| `stop requested` | A `STOP` file appeared. Confirm cleanup and retained edits |
| `unverified changes require inspection and project QA` | The expected ending of `--inspect-first`. Inspection and QA remain outstanding |
| `Search and depth-one retry timed out` | Narrow the directory or use an exact path. Never widen grants to fix a timeout |

Argument validation errors such as `empty check`, `empty assignment`,
`check timeout must be 1 to 3600 seconds` and
`need 0 < warn < idle and a positive limit if specified` exit with a usage
message. Correct the value and rerun.

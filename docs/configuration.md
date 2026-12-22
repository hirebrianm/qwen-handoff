# Trusted profiles

Configuration lives outside the checkout, under `~/.config/qwen-handoff/`.
Use a user-owned `.config` without group or other write access. Set the
tool and projects directories to 0700 and files to 0600. Symlinks below
home and multiply linked files are rejected. Each UTF-8 JSON object is
limited to 64 KiB. Specify integer `"version": 1` in every file. Unknown
fields, duplicate keys and unsupported versions fail closed. Migrate by
reviewing a new version explicitly. The reader never rewrites files.

To prepare the tree, run `python3 -I -B /path/to/skill/scripts/config.py --init`
outside any checkout and add `--apply` to write. Preview is the default and
validates existing `.config`, `qwen-handoff` and
`projects/` directories and any existing `user.json`, refusing symlinks,
unsafe permissions and invalid settings, then lists what it would create.
`--apply` creates only the missing pieces, with directories at 0700 and a minimal
`user.json` containing `{"version": 1}` at 0600, created exclusively and
never overwritten. Valid existing user settings keep their exact bytes. The
command accepts no other flags, never adopts projects and never reads the
current directory.

Optional `user.json` supplies defaults for `model`, `launcher` and
`artifact_root`. A selected `projects/NAME.json` overrides those values.
Names use up to 64 ASCII letters, digits, underscores or hyphens, starting
with a letter or digit. Use absolute normalized paths. Keep secrets out of
guidance and command arguments.

Only a project profile can define checkout `identity`, inline `guidance`,
boolean `go`, and `checks` or `final_checks` as arrays of argument arrays
with absolute executables. Treat these files as executable authority. Verify
the project and every dependency before saving a plan. Repository files
cannot opt themselves in.

The identity pins the canonical checkout root, per-worktree Git directory
and common Git directory, plus filesystem device and inode numbers for the
root and per-worktree Git directory. Branches and detached HEAD states can
change between assignments. Linked worktrees need separate profiles. Moving
or replacing a checkout requires reassessment. Device or inode reuse is
possible, so this check does not authenticate repository contents.

Portable runtime helpers select an explicit absolute launcher or look for
`qwen` on PATH. Use trusted absolute PATH entries outside the checkout.
The default artifact base is `~/.local/state/qwen-handoff/`. Each checkout
gets a directory named by a SHA-256 digest of its identity. Use a private
artifact base outside the project and Git metadata. Symlinked components
and writable non-sticky ancestor directories are refused. The launcher
inherits client settings, a private `QWEN_WORK_DIR` and per-batch temporary
storage. A custom wrapper must honor these settings.

Select a profile with `run.py BRIEF --profile NAME`. The runner never
discovers profiles automatically. An explicit `--model` wins over project
then user defaults. A model is required. `--go` can enable guidance on a
single invocation. A profile owns the launcher and validation plan, so
combining it with command or launcher switches is rejected. Inspection
withholds both kinds of checks. Without a profile, specify `--model` and
the trusted plan on the CLI. Use `--launcher /absolute/path` for a compatible
executable. The opt-in `--legacy-launcher` mode uses the original external
`qwen-project` routing and may write inside a checkout with a `.qwen` directory.
Use that option only for an already trusted legacy setup.

A nonblocking advisory lock on the canonical checkout directory spans the
batch independently of profile or artifact location. Different worktrees
have distinct locks. Use a local filesystem supporting directory flock.
Older supervisors cannot observe this lock. Never mix active versions.

## Validation compatibility

Version 1 stays valid. A project owns its build and read-only checks.
Choose [reviewed vectors](onboarding.md#consumer-make-workflow) with
absolute programs outside the checkout. Approve Make targets separately.
The optional `qa-fast` command must precede full `qa` with the same Make
executable. Other build systems need no Make tool. Only the supervisor
executes generic vectors. No profile field grants a shell.

The opt-in legacy launcher still needs independent inventory and storage
checks. Keep generated output and caches outside the workspace.

### Legacy Go compatibility migration

The v1 profile boolean `go` and CLI flag `--go` include the
[Go reference](../skill/references/go.md) in each prompt. Neither authorizes
commands or formatting. Existing profiles stay unchanged. Explicitly approved
`gofmt -s -w FILE...` commands still run before full validation on the
assigned files. Fast checks never run the formatter.

For new plans, keep language requirements in private project guidance and
approve the project's own validation commands. For a write formatter, use a
direct supervisor plan with an external `--formatter` and list each target
with both `--format-file` and `--allow-edit`. The generic formatter runs
only under supervisor control. If formatting changes a developer-validated
tree, repeat full developer QA on the retained edits before review.

Migrate one trusted profile at a time. Compare the explicit file list,
commands and final evidence in a disposable checkout before retiring
legacy options. Consider deprecation only after operators have migrated.
There is no scheduled removal.

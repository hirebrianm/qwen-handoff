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
an absolute `formatter` executable, and `checks` or `final_checks` as arrays of argument arrays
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
then user defaults. A model is required. A profile owns the launcher and validation plan, so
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

The profile schema remains version 1 with the migration below. A project owns its build and read-only checks.
Choose [reviewed vectors](onboarding.md#consumer-make-workflow) with
absolute programs outside the checkout. Approve Make targets separately.
The optional `qa-fast` command must precede full `qa` with the same Make
executable. Other build systems need no Make tool. Only the supervisor
executes generic vectors. No profile field grants a shell.

The opt-in legacy launcher still needs independent inventory and storage
checks. Keep generated output and caches outside the workspace.

### Legacy Go compatibility migration

Stop workers before upgrading. Keep a private copy of the original profile,
assignment and installed tree. The installer never rewrites configuration.
A legacy `go` field, even false, is unknown. `--go` and direct `gofmt` check
vectors are rejected before any worker starts. This prevents an old write
step from becoming an unrestricted check.

1. Create a separate private profile under a new name with the same verified
   checkout identity. Leave the original available to the previous runtime.
   Remove the retired field and flag from the new plan. If the old setting
   enabled guidance, review the old reference and copy applicable project rules
   into `guidance`. Preserve existing guidance and every required check.
2. Replace a former `gofmt -s -w FILE...` check with a reviewed external
   wrapper that fixes those options, enforces the project's file policy and
   receives only approved paths. Set `"formatter": "/opt/project/bin/format-files"`
   in the new project profile or use `--formatter` without a profile.
   Never put writes in checks. Retain a distinct full validation command.
3. Repeat `--format-file src/main.go --allow-edit src/main.go` for each
   formatted file and allow other assigned edits explicitly. A configured
   wrapper requires targets at execution. For the former developer formatting
   step approve `--developer-format` with full `make qa`. Otherwise only the
   supervisor formats. Fast QA never formats. Any post-receipt change requires
   fresh full developer QA.
4. Rehearse on a disposable copy with its own reassessed identity, compare
   file scope, prompt guidance, command order and evidence. If verification
   fails, stop, preserve edits, [roll back](installation.md) and use the
   original private profile with the previous runtime.

# Trusted profiles

Configuration lives outside the checkout, under `~/.config/qwen-handoff/`.
Use a user-owned `.config` without group or other write access. Set the
tool and projects directories to 0700 and files to 0600. Symlinks below
home and multiply linked files are rejected. Each UTF-8 JSON object is
limited to 64 KiB. Use version 1 for users and 2 for projects. Unknown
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

Optional `user.json` supplies defaults including `model`, `launcher` and
`artifact_root`. A selected `projects/NAME.json` overrides those values.
Names use up to 64 ASCII letters, digits, underscores or hyphens, starting
with a letter or digit. Use absolute normalized paths. Keep secrets out of
guidance and command arguments.

Only a project profile can define checkout `identity`, extra protection,
and `checks` or `final_checks` as arrays of argument arrays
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
and writable non-sticky ancestor directories are refused.
See [client isolation](#client-isolation) for routing and temporary homes.

Select a profile with `run.py BRIEF --profile NAME --read-only`. The runner never
discovers profiles automatically. An explicit `--model` wins over project
then user defaults. A model is required. A profile owns the launcher and validation plan, so
combining it with command or launcher switches is rejected. Inspection
withholds both kinds of checks. Without a profile, specify `--model` and
the trusted plan on the CLI. Use `--launcher /absolute/path` for a compatible
executable. An explicit `--legacy-launcher` selects a reviewed qwen-project
wrapper with external storage.

A nonblocking advisory lock on the canonical checkout directory spans the
batch independently of profile or artifact location. Different worktrees
have distinct locks. Use a local filesystem supporting directory flock.
Older supervisors cannot observe this lock. Never mix active versions.

## Validation compatibility

Use the [consumer Make workflow](onboarding.md#consumer-make-workflow)
or [non-Make example](../examples/README.md#without-make).
Put `["/usr/bin/make", "qa"]` in `checks` after verifying the executable.
This requires Qwen to run full QA. The supervisor observes the result.
Leave `final_checks` empty unless you require extra commands on each
invocation. Keep the final session QA and build in the Codex brief.
Use `protect` for additional files that determine whether QA passes.
See [validation](validation.md) for the exact semantics.

## Native permissions and migration

1. Preserve the previous installation, working files and private profiles.
   Match the reported identity to the directory where you actually work.
   If a prior profile points at a temporary worktree, reassess the intended
   checkout and create a separate profile. Never copy the old identity.
2. Keep compatible v2 project profiles and v1 user defaults. Review both
   guidance fields. Remove obsolete requirements to use
   `mcp__scoped__make_qa`, to prohibit the QA shell command, or to wait for
   signed receipts. Describe the real project formatter, lint and QA steps.
   Move any retired `formatter` field to guidance as a reviewed command.
3. For older profiles, review and replace legacy language switches, path
   grants and scoped-tool instructions. Keep the original for rollback.
   Client and OS permissions govern actual access. A brief describes scope.
4. Run doctor, then try a small authorized change with a deliberate failing
   test, a correction and full QA. Verify the actual provider and permission
   decisions before leaving it unattended. See [diagnostics](diagnostics.md).

## Client isolation

By default the client uses its normal environment, including user settings,
hooks, workspace configuration and credentials. Review their effects in your
own trusted project. Handoff never searches ancestor directories for
`.qwen/.env` or relocates the checkout. The client itself may load these
files. A private client home is not an operating system sandbox.

Set `isolate_client` to true or provide `client_settings` to use a temporary
home per attempt. A routing file selects that mode even if the flag is false.
Use a real absolute path to owner-only [routing JSON](providers.md) outside
the checkout. The launcher receives PATH, locale and timezone where available,
plus temporary home, state and scratch paths. The runner carries over native
user permission rules, core and excluded tools, `tools.disabled` and folder
trust where supported. Verify the effective workspace settings and authentication.
An isolated launch cannot depend on a preexisting login in the original home.

In a disposable project, check the exact native command under the client's
noninteractive default mode. In Qwen Code 0.30.6, a native permission rule
for `run_shell_command(make qa)` matched the standalone command `make qa`.
The spelling `Bash(make qa)` alone did not enable the shell in that trial.
Review each command and its dependencies before authorizing it. If a tool
is disabled or a command is denied, stop and review the client settings.

## Where to put recurring decisions

Use user guidance for recurring engineering habits, project guidance for
tool commands and conventions, and the brief for the current behavior and
acceptance cases. Reference exact facts in a correction. Keep operator
progress preferences in Codex instructions. See the [prompt cookbook](prompts.md).

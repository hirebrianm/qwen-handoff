# Trusted profiles

Configuration lives outside the checkout, under `~/.config/qwen-handoff/`.
Use a user-owned `.config` without group or other write access. Set the
tool and projects directories to 0700 and files to 0600. Symlinks below
home and multiply linked files are rejected. Each UTF-8 configuration file is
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

User and project `guidance` are both included in each brief, in that order.
Keep them consistent. Project settings override shared defaults individually.
The reader checks each layer for retired routing before merging.
Without `--profile` the runner and doctor do not load either file.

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
See [client environment](#client-environment) for differences between processes.

Select a profile with `run.py BRIEF --profile NAME --investigate`. The runner never
discovers profiles automatically. An explicit `--model` wins over project
then user defaults. A model is required. A profile owns the launcher and validation plan, so
combining it with command or launcher switches is rejected. Inspection
schedules no checks. Native tools remain available. Without a profile, specify `--model` and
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

**Do not simply remove a rejected setting.** The old private path copied
only part of the native configuration. It could miss a deny rule or a
blocking hook. Switching to native discovery can also enable previously
excluded global hooks, `QWEN.md` instructions, tools and credentials or
select a different account, model or provider.

1. Pause workers. Back up the physical installation, registration, matching
   installer, both configuration layers, provider files and valuable edits
   in owner-only storage. Rehearse [maintenance](installation.md#from-rc5-to-rc6)
   on disposable copies. Preview before applying. Keep the original setup
   usable until you approve the replacement.
2. Inventory user defaults, **each** project profile, scripts, prompts and
   launcher environment privately. Any `client_settings` key (even null or
   empty), `--client-settings` (even empty), `--isolate-client` or enabled
   `isolate_client` stops dispatch. Boolean false by itself is harmless.
   No override can hide a retired route within a selected profile. Do not
   drop the profile to get past a refusal.
3. Select an operator-managed [native configuration](providers.md).
   From the intended root compare the actual executable, endpoint, account,
   model and data permissions using non-sensitive input and private provider
   logs or account controls. Do not print tokens or send project data to
   probe a route. Check system and project settings, trust, hooks, native
   instructions, environment files and headless approvals.
4. Prepare separate reviewed v1 user and v2 project copies without retired
   routes. Remove obsolete language, grant, formatter and QA server fields.
   Replace shell bans or receipt instructions with project formatting,
   lint and QA guidance. Reassess the actual checkout identity if it moved.
   A prior temporary checkout needs its own identity.
5. In a disposable account run doctor and compare direct and supervised
   behavior with the same root and native configuration. Check allowed
   reads, writes and shell commands, a deliberate denial and a blocking
   hook by their effects. Stop on unexpected access, missing controls or
   route differences. A matching mode label is insufficient. Rehearse a
   failing check, correction and fresh full QA.
6. Require operator approval before switching. To revert, stop workers,
   preview and apply rollback with the new installer, verify the restored
   payload and restore the matching profiles, native environment and
   registration. Do not mix active versions.

## Client environment

The runner launches the selected executable at the canonical checkout
root even from a subdirectory. Qwen discovers its own home, settings,
credentials, policies, environment files and tools. Handoff never parses
client dotenv files or rewrites settings. Use an absolute `QWEN_HOME`
if you need an unambiguous location. Check inherited and project-specific
configuration separately. No home selection enforces a sandbox.

| Process | Environment and files |
| --- | --- |
| Native client and its tools | Inherit the caller environment, including HOME, PATH, scratch variables and Make flags. Handoff removes only `GIT_DIR`, `GIT_WORK_TREE`, `GIT_COMMON_DIR` and `GIT_INDEX_FILE` and sets `QWEN_WORK_DIR` to the private batch. The client can change its child environment. |
| Extra supervisor commands | Keep HOME, PATH, LANG and LC_ALL when set. Set TMPDIR, TEMP and TMP to a private batch subdirectory, `GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_GLOBAL=/dev/null` and `GIT_TERMINAL_PROMPT=0`. No other inherited variables, including TZ, Make flags or credential variables. Programs can still read HOME and files. |
| Supervisor Git queries | Remove inherited `GIT_*` variables, disable system and global Git configuration and retain the other caller variables. Use trusted tools and dependencies. |

The client and separate commands start with the caller's umask. Client
logs and project outputs follow their own policies. The supervisor uses
0077 for its own files and private directories for assignments, status
and logs. Review native storage and scratch paths separately.
Use a trusted external virtual environment. A checkout-local PATH entry
can supply Git or an interpreter to a launcher using `/usr/bin/env`, even
with an absolute launcher. Remove that entry for supervision and invoke
project-local tools explicitly within reviewed project commands.

Qwen Code selects the approval mode for every assignment. A shell alias
or a choice in another interactive session may have no effect on the
launched executable. Inspect `client_mode` in status when the client supplies
it. A permissive mode can allow edits and commands without confirmation.

RC5 selected default mode for development and plan mode for analysis.
RC6 retires `--read-only` and `--validate-read-only`. Old invocations fail
before launch. Use `--investigate` to request findings. If write prevention
is essential, arrange it in Qwen Code or the operating system first.
Use `--validate-investigation` for explicitly approved investigation checks.
Update old prompts and local guidance before starting a worker.

Check the exact native command in a disposable project using the same
launcher and configuration. If a tool is disabled or a command is denied,
stop and review the client settings with the operator. Handoff never
adds rules to make a command succeed.

## Where to put recurring decisions

Use user guidance for recurring engineering habits, project guidance for
tool commands and conventions, and the brief for the current behavior and
acceptance cases. Reference exact facts in a correction. Keep operator
progress preferences in Codex instructions. See the [prompt cookbook](prompts.md).

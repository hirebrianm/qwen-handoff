# Trusted profiles

Configuration lives outside the checkout, under `~/.config/qwen-handoff/`.
Use a user-owned `.config` without group or other write access. Set the
tool and projects directories to 0700 and files to 0600. Symlinks below
home and multiply linked files are rejected. Each UTF-8 configuration file is
limited to 64 KiB. Use version 1 for users and 2 for projects. Unknown
fields, duplicate keys and unsupported versions fail closed. Migrate by
reviewing a new version explicitly. The reader never rewrites files.

[Set up a profile in chat](prompts.md#configure-qwen-owned-verification) or ask for the initial settings only.

```text
Help me prepare private Qwen Handoff settings.
https://github.com/hirebrianm/qwen-handoff/blob/main/docs/configuration.md

Ask before local access or commands. Use the guide and
config.py from my verified version. Preview setup outside
my project. Explain what is missing. Wait for approval
before creating anything. Keep existing settings intact.
No worker requests.
```

To prepare the tree yourself, run `python3 -I -B /path/to/skill/scripts/config.py --init`
outside any checkout and add `--apply` to write. Preview is the default and
validates existing `.config`, `qwen-handoff` and
`projects/` directories and any existing `user.json`, refusing symlinks,
unsafe permissions and invalid settings, then lists what it would create.
`--apply` creates only the missing pieces, with directories at 0700 and a minimal
`user.json` containing `{"version": 1}` at 0600, created exclusively and
never overwritten. Valid existing user settings keep their exact bytes. The
command never adopts projects or reads settings from the current directory.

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
and writable non-sticky ancestor directories are refused. Doctor checks
the same path restrictions without creating missing directories.
For continuity across sessions, keep the base stable and durable. Follow the
[checkpoint procedure](../skill/references/codex-waiting.md#assignment-checkpoint)
before resuming retained work. Changing the base does not migrate records.
See [client environment](#client-environment) for differences between processes.

Select a profile with `run.py BRIEF --profile NAME --investigate`. The runner never
discovers profiles automatically. An explicit `--model` wins over project
then user defaults. A model is required. A profile owns the launcher and validation plan, so
combining it with command or launcher switches is rejected. Inspection
schedules no checks. Native tools remain available. Without a profile, specify `--model` and
the approved verification plan in the assignment. Use `--launcher /absolute/path` for a compatible
executable. An explicit `--legacy-launcher` selects a reviewed qwen-project
wrapper with external storage.

A nonblocking advisory lock on the canonical checkout directory spans the
batch independently of profile or artifact location. Different worktrees
have distinct locks. Use a local filesystem supporting directory flock.
Older supervisors cannot observe this lock. Never mix active versions.

## Automatic release checks

[Turn checks on or off in chat](prompts.md#automatic-checks) or edit the setting yourself.

**Unreleased.** The optional user setting `check_for_updates` defaults
to `true`. To prevent the first automatic request, use a private editor
before supervised development. In `~/.config/qwen-handoff/user.json`
add the field to the existing object, preserving other settings. For
a new file use the [private setup](#trusted-profiles) above and save
this at mode 0600.

```json
{
  "version": 1,
  "check_for_updates": false
}
```

Use a JSON boolean. The separate update helper checks user settings
even without a project profile. A missing file keeps the default.
Unsafe, unreadable or invalid settings suppress automatic requests.
No project setting can enable or disable them. The helper never creates
or edits your configuration. You can still request a
[manual check](cli.md#release-checks).

**Using multiple installations?** Older releases reject unknown fields
when reading profiles. Keep a compatible private copy for rollback.
Removing this field restores the default for every newer installation
using that home. If you must share an older file, explicitly prohibit
automatic checks in your supervisor instructions before switching.

## Optional reasoning effort

Adaptive reasoning is available in v0.1.1 with a private project profile
and compatible Qwen Code settings. After reviewing the client, launcher,
model and provider, the operator must set `model` explicitly in the same
version 2 project profile as `reasoning_effort_env`. Neither `user.json`
nor `--model` can supply a missing project model. This profile fragment
lists distinct approved identifiers from least to most effort,
using the same character and length limits as profile names.

```json
{
  "model": "reviewed-model-id",
  "reasoning_effort_env": ["low", "high", "xhigh"]
}
```

The order guides the supervisor. No entry is a default. Changing the user default
leaves the approved model unchanged. Profiles without `reasoning_effort_env`
can still inherit the user default.
Use a separately reviewed profile for another model. Never infer support
from the names or translate an effort into a thinking budget.

The temporary mechanism depends on **operator-managed local Qwen Code
configuration** in a trusted checkout. It requires no engineering instructions
or assignment wording. Keep these settings private. Obtain separate approval
before changing anything. Preserve existing files, unrelated fields and the
intended standalone default. Skip this mechanism if that is impractical.

- In `.qwen/settings.json`, the exact `model.reasoningEffort` value must
  be `"${QWEN_HANDOFF_REASONING_EFFORT}"`.
- In `.qwen/.env`, define the standalone default, for example
  `QWEN_HANDOFF_REASONING_EFFORT=high`. Creating this file can prevent
  Qwen Code from discovering a project-root `.env`. Resolve conflicts first.
  Avoid a persistent shell export that overrides the default.

For explicit requests the runner checks the binding and file presence
before each launch. Use a real `.qwen` directory and single-link regular
files. The settings check accepts unambiguous UTF-8 JSON up to 64 KiB.
The check uses only dotenv file metadata. The operator must verify the default,
workspace trust and compatibility. A saved reasoning preference, provider
wire setting or incompatible client can override or ignore a request.
Do not use this mechanism when exact application must be guaranteed.

To remove it, finish active work, remove the profile field and stop passing
the flag. Restore only the native entries changed for this setup. Remove a
new file only if it contains nothing else. Older runners reject the new
profile field. See the [migration plan](architecture.md#temporary-reasoning-delivery).

## Validation compatibility

Both private files accept an optional nonblank `verification` string with
the same validation and file limits as guidance. The runner reads it
at the next profile launch and includes one selected block per development
attempt, including each part, repair, correction and recovery. Editing
the text requires no reinstall. It is trusted input to an agent with
native tool access. Handoff never interpolates, parses or executes the
text. Keep secrets out. Doctor identifies the source without printing it.

Give the project commands in order, including any separate lint step.
The runner supplies the direct execution and completion rules.
For example, merge this into an existing `user.json` if Make is your usual plan.

```json
{
  "version": 1,
  "verification": "Use the approved formatter on affected files. Run make qa."
}
```

For a different project, add this fragment to its existing
`projects/NAME.json`, keeping version 2 and the assessed identity.

```json
{
  "verification": "Run npm run lint, then npm test."
}
```

The first applicable row governs development.

| Configuration | Qwen's instructions |
| --- | --- |
| Exact Make or GNU Make executable named `make` or `gmake` with sole argument `qa` in either command list | Run that command on every attempt. It takes priority over both text fields |
| Project verification | Use the project block, even with separately approved supervisor extras |
| Other command entries only | Preserve the supervisor plan and suppress inherited verification |
| User verification with empty or omitted lists | Use the common block |
| No applicable block, including standalone use | Follow the approved assignment plan. Report a gap if no plan exists |

The supervisor runs other listed commands separately. Review them for
duplicates yourself. To switch from legacy Make, move required steps into
`verification`, add e.g. `"protect": ["Makefile", "rules.mk", "ci/check"]`
for actual dependencies and remove **all** full Make entries from both
`checks` and `final_checks`. Text alone triggers no Make input discovery.
Each `protect` entry must be a normalized checkout-relative path with
forward slashes and no `.git` component, including case variants such as
`.GIT`. Doctor and launch use the same case folding as input protection.
Review investigation checks separately. Run doctor again before delegation.
Move unconditional checks from user and project `guidance` to the
appropriate `verification` block. Leave conventions in guidance because
it reaches every mode unchanged. Investigation and inspection omit
developer verification even with approved investigation checks.
Inspection also defers formatting and testing until separate approval.
With extras, name any additional developer duties in the brief if no
worker block applies. An extra never satisfies a required developer
check. A supervisor-only plan needs no duplicate developer command.
See [validation](validation.md) for ownership and review.

## Native permissions and migration

For an existing setup, stop workers and preserve the installation, profiles,
native configuration and launcher before changing anything. See
[maintenance](installation.md#upgrade-rollback-and-removal). The installer
does not migrate profiles.

- If a private route is rejected, check **both** configuration layers
  and the launcher. Any `client_settings` key, even empty, or an
  `isolate_client` value other than boolean false is rejected. Do not
  bypass this check by dropping a profile or changing accounts.
- Review the intended [native configuration](qwen-code.md), including
  effective account, endpoint, model, instructions, hooks, tools and
  permissions. A change in discovery can alter all of them.
- After approval, prepare compatible user v1 and project v2 copies using
  only documented fields. Reassess moved checkouts. Keep old profiles
  for rollback. Review shell access and move any formatter or QA directions
  into [verification](#validation-compatibility).
- Check the launcher against [required interfaces](qwen-code.md#required-for-delegation). Run doctor
  and verify native behavior in a disposable project before switching.
  A mode label cannot establish actual access. Stop on unexpected behavior.

## Client environment

The runner launches the selected executable at the canonical checkout
root even from a subdirectory. Qwen discovers its own home, settings,
credentials, policies, environment files and tools. Handoff never parses
client dotenv files or rewrites settings. Use an absolute `QWEN_HOME`
if you need an unambiguous location. Check inherited and project-specific
configuration separately. No home selection enforces a sandbox.

An explicit approved effort sets `QWEN_HANDOFF_REASONING_EFFORT` only in
the native client environment below. Its tools can inherit the value.
Omission leaves inherited values alone.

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

Use `--investigate` to request findings. If write prevention
is essential, arrange it in Qwen Code or the operating system first.
Use `--validate-investigation` for explicitly approved investigation checks.
Update old prompts and local guidance before starting a worker.

With separate approval, check the exact native command in a disposable project using the same
launcher and configuration. If a tool is disabled or a command is denied,
stop and review the client settings with the operator. Handoff never
adds rules to make a command succeed.

## Where to put recurring decisions

Use user guidance for shared habits, project guidance for conventions,
verification for development checks and the brief for acceptance cases.
Reference verified facts in a correction. Keep progress, audio and
quiet-hours preferences in private host instructions. Audio defaults to
off. Quiet hours suppress audio only, without delaying reports or queuing
sounds. See the [prompt cookbook](prompts.md).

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
and writable non-sticky ancestor directories are refused.
See [client isolation](#client-isolation) for routing and temporary homes.

Select a profile with `run.py BRIEF --profile NAME --read-only`. The runner never
discovers profiles automatically. An explicit `--model` wins over project
then user defaults. A model is required. A profile owns the launcher and validation plan, so
combining it with command or launcher switches is rejected. Inspection
withholds both kinds of checks. Without a profile, specify `--model` and
the trusted plan on the CLI. Use `--launcher /absolute/path` for a compatible
executable. An explicit `--legacy-launcher` selects a reviewed qwen-project
wrapper with the same external storage and isolated environment.

A nonblocking advisory lock on the canonical checkout directory spans the
batch independently of profile or artifact location. Different worktrees
have distinct locks. Use a local filesystem supporting directory flock.
Older supervisors cannot observe this lock. Never mix active versions.

## Validation compatibility

A project owns its build and read-only checks.
Choose [reviewed vectors](onboarding.md#consumer-make-workflow) with
absolute programs outside the checkout. Approve Make targets separately.
For supervised implementation put full `qa` in `checks` to verify every
part independently. Leave `final_checks` empty unless you have additional
combined checks. Optional `qa-fast` goes before full `qa` in `checks` with
the same Make executable. Other build systems need no Make tool. Only the supervisor
executes generic vectors. No profile field grants a shell.

The opt-in legacy launcher still needs independent inventory and storage
checks. Keep generated output and caches outside the workspace.

### Legacy Go compatibility migration

Stop workers before upgrading. Keep a private copy of the original profile,
assignment and installed tree. The installer never rewrites configuration.
A legacy `go` field and `--go` are rejected. Project version 1 profiles
cannot run under the native model. Version 2 treats validation executables
uniformly. Never copy a former write command into a validation vector.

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
3. Repeat `--format-file src/main.go` for each
   formatted file. A configured
   wrapper requires targets at execution. For the former developer formatting
   step approve `--developer-format` with full `make qa`. Otherwise only the
   supervisor formats. Fast QA never formats. Any post-receipt change requires
   fresh full developer QA.
4. Rehearse on a disposable copy with its own reassessed identity, compare
   file scope, prompt guidance, command order and evidence. If verification
   fails, stop, preserve edits, [roll back](installation.md) and use the
   original private profile with the previous runtime.

## Native permissions and migration

With RC4 the worker can operate across the trusted checkout. File names in
a brief guide engineering work. They do not restrict client access. Only
use this mode where the entire checkout is suitable for delegation.

1. Keep the old installation, profiles and recovery evidence. Finish active
   work. Back up uncommitted files and review the [editing model](editing.md).
2. Run assessment again. Save its **version 2** project object under a
   new name. Review identity, launcher, model, validation inputs, commands,
   guidance and native permission policy. User defaults stay at version 1.
3. Version 1 projects and `read_files` or `search_dirs` fail closed. If
   equivalent restrictions are essential, keep RC3 or use external isolation
   and verify it before approving a new profile. Never just bump the number.
4. Retire `--allow-edit`, `--allow-replace`, `--read-file`, `--search-dir`,
   `--search-root`, `--allow-broad-search`, `--legacy-tools` and
   `--isolate-client`. Old switches are rejected. Keep explicit formatter
   targets. Run doctor and a disposable investigation before implementation.

A selected profile reads optional user defaults first. For example, a
private `user.json` can select an approved model and a separate routing file.

```json
{
  "version": 1,
  "model": "MODEL_ID",
  "client_settings": "/absolute/private/route.json",
  "guidance": "Preserve existing edits. Report missing evidence."
}
```

Merge the following fields into the assessed project profile, retaining
its exact `version` and `identity`. Verify all example paths and commands.
Use a separate file for a different checkout.

```json
{
  "guidance": "Keep parsing errors stable. Use the existing fixtures.",
  "protect": ["ci/check"],
  "checks": [["/usr/bin/make", "qa"]],
  "final_checks": []
}
```

Project defaults override user defaults for model, launcher, artifact root
and client settings. An explicit CLI model or routing path wins. Isolation is always on.
Additional protection is cumulative and applies
to exact validation input paths. It does not conceal their contents. Keep
secrets outside the workspace. The mandatory supervisor instructions
always govern. User guidance precedes project guidance, verified context
and the specific brief in every attempt. Resolve conflicts before launch.
Text cannot change commands or evidence requirements.

## Client isolation

The worker starts at the verified Git root with fresh HOME, QWEN_HOME,
temporary storage and telemetry for each attempt. Isolation is mandatory.
The transitional `isolate_client` setting accepts only true. Choose the
launcher and provider explicitly. Ambient credentials, shared hooks,
global instructions and unrelated settings are excluded.

Configure native permission rules in Qwen Code. The runner imports
`permissions.allow`, `permissions.ask` and `permissions.deny`. It adds
legacy `tools.exclude` entries to denials. An existing `tools.core` filter,
legacy `coreTools` or `excludeTools`, or unrecognized permission fields
require separate review and block launch. The user file is `$QWEN_HOME/settings.json` (default
`~/.qwen/settings.json`). These files must be owned, regular, single-link,
at most 64 KiB and protected from writes by others. Native approval works
in default mode. CLI approvals cover the selected tools, so verify effective
denials and ask rules with a disposable project. A missing required tool
stops the handoff. Never use a launcher that overrides approvals.

Qwen Code 0.30.6 can rewrite older workspace settings. Review and migrate
them separately before launch. A project `.qwen/settings.json` can use
schema 4 with permissions, privacy, UI, theme or language preferences.
For example, verify the following with a disposable project.

```json
{
  "$version": 4,
  "privacy": {"usageStatisticsEnabled": false},
  "permissions": {"deny": ["Read(./private/**)"]}
}
```

Handoff uses the client's MCP server allowlist. Ordinary `.mcp.json` files
may stay in place. Reserve server names `scoped` and `none`. Use plain
JSON objects. The preflight checks ownership, mode, regular file type and
the 64 KiB limit for settings, MCP and environment files. Workspace hooks,
extension directories, local settings overrides, linked configuration
and additional settings that could change startup require review. A
user folder-trust gate cannot be carried into an isolated home. The runner
stops when that gate is enabled. Preserve your trust policy.

For the nearest project or ancestor `.env`, Handoff passes variable names
to the client's `advanced.excludedEnvVars` setting. It does not copy their
values into worker settings. Nonempty assignments in `.qwen/.env` bypass
this client control and block launch. Use private routing for worker
credentials. Native exclusion affects environment loading only. File
contents can still be read by permitted tools and project commands.
Review system policy, workspace instructions, hooks and effective
permissions. A fresh home cannot isolate the filesystem or guarantee
that discovery tools hide names. Use OS isolation for confidential data.

Use `--client-settings` or `client_settings` for an explicitly trusted
routing-only JSON file outside the checkout in a private directory. Keep it
at 0600. Never copy the whole shared configuration. For example, start with
`{"model":{"name":"MODEL_ID"},"privacy":{"usageStatisticsEnabled":false}}`
and supply only required provider settings. Supported top-level fields are
`$version`, `modelProviders`, `security` (auth only), `model` (name, baseUrl,
maxSessionTurns), `privacy` (usageStatisticsEnabled) and `env` (OPENAI_API_KEY,
OPENAI_BASE_URL, LMSTUDIO_API_KEY, DASHSCOPE_API_KEY). Review provider and
auth objects yourself. Do not put credentials in prompts or argv. If routing
fails, verify these settings and the approved model before retrying.

Private session telemetry is sampled before normal cleanup, including
handled interruptions. Batch summaries and logs remain private. After a
crash or forced kill, verify no processes remain before securely removing
leftover client directories. Never share an active home across attempts.

## Where to put recurring decisions

Keep Codex planning, review and communication preferences in your project
instructions if desired. No global `AGENTS.md` change is required. Ask
Codex to review applicable instructions and supply the relevant subset
through user or project guidance. Files in the checkout cannot grant
executable authority. Worker guidance is text. Use profile fields and
explicit flags for enforceable boundaries. For a correction use a private
`--context-file` with objective, confirmed facts, remaining gap, paths,
symbols, failed approach, expected tests and work to preserve. Leave out
raw transcripts. See [prompts](prompts.md) for progress and deadlines.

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

Optional `user.json` supplies defaults including `model`, `launcher` and
`artifact_root`. A selected `projects/NAME.json` overrides those values.
Names use up to 64 ASCII letters, digits, underscores or hyphens, starting
with a letter or digit. Use absolute normalized paths. Keep secrets out of
guidance and command arguments.

Only a project profile can define checkout `identity`, read and search ceilings,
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

Select a profile with `run.py BRIEF --profile NAME --read-only --read-file FILE`. The runner never
discovers profiles automatically. An explicit `--model` wins over project
then user defaults. A model is required. A profile owns the launcher and validation plan, so
combining it with command or launcher switches is rejected. Inspection
withholds both kinds of checks. Without a profile, specify `--model` and
the trusted plan on the CLI. Use `--launcher /absolute/path` for a compatible
executable. The opt-in `--legacy-tools --legacy-launcher` mode uses the original external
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

## RC1 migration and assignment permissions

Stop active work before a managed upgrade. Save the installed version,
profiles and launcher privately. Keep the RC1 profiles for rollback. Start
with a separate v1 profile using the identity from [assessment](onboarding.md).
There is no automatic rewrite. RC1 invocations without file or directory
grants now stop. Review the client route and scope before retrying.

A selected profile reads optional user defaults first. For example, a
private `user.json` can select an approved model and a separate routing file.

```json
{
  "version": 1,
  "model": "MODEL_ID",
  "isolate_client": true,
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
  "read_files": ["src/parser.txt", "tests/cases.txt"],
  "search_dirs": ["src"],
  "protect": ["ci/check"],
  "checks": [["/usr/bin/make", "qa"]],
  "final_checks": []
}
```

Project defaults override user defaults for model, launcher, artifact root
and client settings. An explicit CLI model or routing path wins. Isolation,
once requested, stays on. Additional protection is cumulative and applies
to exact validation input paths. It does not conceal their contents. Keep
secrets outside every search grant. The mandatory supervisor instructions
always govern. User guidance precedes project guidance, verified context
and the specific brief in every attempt. Resolve conflicts before launch.
Text never changes grants, command vectors or evidence requirements.

- Each `--read-file` grants one existing checkout file. Each `--allow-edit`
  grants one existing or new file in an existing directory for this batch.
  Neither implies the other. No profile can grant edits. The scoped write
  tool permits creation, append and unique substitutions with read permission
  for substitutions. See [editing and recovery](editing.md) for the separate
  whole-file grant and newline policy.
  Use UTF-8 files up to 4 MiB. Reads default to 200 lines from line one,
  allow up to 500 lines and return at most 24,000 data bytes per call.
- Each `--search-dir` grants recursive names **and matching text** in a
  checkout directory. A regex can reveal whole lines even without file
  grants. Omit search for file-only work. Only grant `.` to permit the
  entire project. `--search-root` also accepts external paths. It no longer
  implicitly includes the checkout. Avoid broad or sensitive ancestors.
- If either project scope array is present, both form a ceiling and defaults.
  Missing arrays mean no grant of that type. Supplying any CLI read or
  search selector replaces both defaults together. Only listed files and
  listed directories or subdirectories are eligible. External search is
  unavailable with these ceilings. Separate parts if their permissions differ.
  To widen context, stop, review the need and authorize a new grant or profile.
- Use exact spellings and real paths. Private components, linked file
  operands and protected edits are refused. Text searches reject trees with
  hard-linked regular files. These checks assume a stable local filesystem
  and trusted client. Concurrent replacement and arbitrary project programs
  require independent OS isolation.

For analysis, use an approved private brief with a selected profile.

```sh
python3 -I -B "$DEST/scripts/run.py" "$BRIEF" --profile example \
  --read-only --read-file src/parser.txt
```

This withholds edits, formatting, developer QA and all profile checks.
A successful review without checks has `qa_passed=false`. For a separately
authorized supervisor plan, add `--validate-read-only`. A command can write
or execute project code even when called by a read-only assignment.
Snapshot differences stop acceptance. Passive assessment needs no worker.

## Client isolation

Scoped launches always isolate. Each attempt gets a fresh private HOME,
QWEN_HOME, working directory and temporary storage outside the checkout.
The worker inherits PATH and selected locale and time variables. It receives
no ambient credential environment, user hooks or global assignment file
through the normal home paths. Developer validation gets a separate home.
Review system settings, ancestor instructions and wrapper behavior. A wrapper
must respect the provided environment and leave the private working directory
in place. This is not a sandbox. Test the actual client and backend first.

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

For a separately approved unrestricted RC1 workflow only, `--legacy-tools`
enables native reads only with ambient settings and checkout-wide
search. It cannot combine with scoped grants, isolation or read-only mode.
It still requires startup inventory. Never use it to bypass a refusal.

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

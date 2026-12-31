# Onboarding an unfamiliar project

No checkout selected yet? Start with [readiness](../README.md#check-readiness).
Once you have selected a project, use the [onboarding prompt](prompts.md#assess-an-existing-project).

Choose a small, testable change first. For an existing repository, keep
its conventions, inspect uncommitted and untracked work and back up anything
valuable. For a new project, start with a working example and a test.
Review the files, initialize Git and make a baseline commit before delegation.
The [example projects](../examples/README.md) are ready to copy into a new
directory. Keep one writer in the chosen checkout.

## What belongs in the project

Use the team's existing layout. A small Python project might look like this.

```text
README.md             How to install, build, run and verify
AGENTS.md             Durable engineering and ownership rules
docs/architecture.md  Decisions, alternatives and constraints
docs/roadmap.md       Milestones, acceptance criteria and status
Makefile              Repeatable commands used locally and in CI
greeting.py           Implementation
test_greeting.py      Behavior and regression tests
```

An instruction file, roadmap and Makefile are helpful conventions.
Handoff requires none of them. Keep the current change and its acceptance
cases in the assignment. Put development checks in that brief or a
private profile. Qwen Code owns permissions, trust, hooks and provider
settings. Keep credentials, local paths and private profiles outside Git.

### Starter AGENTS.md

Create this Markdown file at the project root with team approval, or
merge useful rules into the existing guide. Tailor the examples to your
actual architecture. Avoid unconditional development commands that would
turn an investigation into implementation work.

```markdown
# Working in this project

- Follow the existing module boundaries and naming conventions.
  Reuse helpers before adding abstractions. Discuss new dependencies first.
- Keep changes within the agreed behavior. Preserve unrelated work.
  Ask before changing public interfaces, architecture or scope.
- For development, add a regression for each fix, cover boundary cases
  and update affected documentation. Keep existing checks meaningful.
- For investigations, report findings and gaps. Leave files unchanged.
- Obtain owner approval before changing settings, Git state or publishing.
```

Confirm both clients receive the rules. In a fresh
[Codex session](https://developers.openai.com/codex/guides/agents-md/),
ask which project instructions apply and have it summarize a distinctive
rule. For Qwen Code check [native discovery](qwen-code.md#keep-instructions-focused),
including trusted folders and custom filenames. During an authorized
small assignment ask the worker to identify that rule and check the
result against it. A correct answer can also come from reading the file
later. For stronger evidence check authorized, nonsecret loaded-file
indicators where available. Resolve conflicting or missing instructions
before depending on them.

## Assess before running commands

Onboarding starts with a passive, read-only assessment. Use trusted Python and Git executables on an
absolute PATH. Run the assessment from outside the checkout.

```sh
python3 -I -B /path/to/skill/scripts/assess.py "/path/to/project"
```

If omitted, the directory defaults to the current working directory. The report includes the following fields.

- The version 1 report includes a version 2 project `profile` with only
  the version and checkout `identity`. It pins the root and Git directories
  as described in [configuration](configuration.md). It grants no approvals.
- `indicators` contains bounded root-level observations. `manifests` is a flat
  inventory of root manifest file names, reported alongside guidance files,
  formatting configuration, test directories, CI including `.github/workflows`
  file names and plausible Makefile targets. Manifest names are never grouped by
  language and no manifest is opened, so the report makes no claim about a
  project's language or tooling and there is no broad recursion.
- `indicators.make.modifying` separates build, clean, install and formatting
  targets from candidate checks such as qa, lint and fmt-check. Any of these
  can modify files or run arbitrary code. Names never establish safety.
- `suggestions` contains untrusted argv lists derived only from the observed
  plausible Makefile targets, marked `"trusted": false`. A checkout without a
  `Makefile` yields no commands at all. They are inputs for review, never
  approvals. No language tool is inferred.
- `risks` lists compatibility and trust concerns such as workspace
  configuration, transitive make dependencies, submodules and refused
  symlinks.

## Trust boundaries

The assessment never executes project code, launches a client, writes
configuration or alters the checkout. Its only subprocess is the read-only
`git rev-parse` plumbing from `checkout.identify`, which removes Git environment
overrides, disables system and global Git settings and uses a trusted
absolute `PATH`. Empty or relative
`PATH` values and a `git` resolving inside the checkout are refused, and
the report is refused when the identified root does not contain the
assessed directory.

A `Makefile` is parsed only when it is a regular file within the 64 KiB
limit. Symlinks, FIFOs and oversized files are refused and reported as
risks, never followed or executed. Literal `include`, `-include` and `sinclude`
directives warn that transitive inputs need separate review. CI inspection refuses symlinked `.github`
or `workflows` paths and records symlinked workflow entries as risks.

Repository files cannot opt themselves in. Treat every indicator, hint and
risk as untrusted data. Verify each suggested tool, executable and
dependency yourself before authorizing anything.

## From report to trusted profile

For a first assignment, use the standalone model, launcher and checks.
A private profile saves recurring choices and binds them to one checkout.
It is optional.

1. Run the assessment and record the printed identity.
2. Independently verify the identity matches the canonical checkout you
   intend to onboard. Linked worktrees need separate profiles and moving or
   replacing a checkout requires reassessment.
3. Review the indicators and manually verify each suggested command and its
   transitive dependencies. A report without a `Makefile` suggests nothing, so
   take candidate commands from the project's own guidance instead. Never copy a
   suggestion into a profile without review.
4. Review an existing authorized profile first. For one-off work you can
   supply the model and verification plan directly. For a recurring plan,
   only after approval, create the trusted profile **outside** the checkout at
   `~/.config/qwen-handoff/projects/NAME.json`, following the private
   directory, ownership and permission rules in
   [configuration](configuration.md). Keep user defaults at version 1.
   New project profiles use version 2. Unknown fields fail closed.
5. Review [native permissions](configuration.md#native-permissions-and-migration)
   and run [Doctor](diagnostics.md#project-preflight) with the intended
   profile or standalone options. The runner never discovers profiles
   automatically. Confirm actual access through a separately authorized
   [first assignment](prompts.md#first-implementation).

Put recurring developer commands in [verification](configuration.md#validation-compatibility).
Move unconditional QA out of guidance, which reaches investigations.
Use `checks` and `final_checks` for separate supervisor commands with
absolute normalized executables. Existing full Make entries retain
developer ownership and take priority over the text. Keep secrets out.

### Consumer Make workflow

Review [build and verification examples](../examples/README.md#same-checks-for-everyone)
for Go, Python and JavaScript. Match your continuous integration (CI)
environment, make setup explicit and check that failures return nonzero.
With approval, establish a passing baseline and demonstrate a meaningful
failure in a disposable copy before relying on a new check. Protect
Makefiles, includes and scripts that determine acceptance. Text alone
does not discover these dependencies.

### Project guidance and commands

Use user guidance for shared practices and project guidance for local
conventions. Both reach every mode. Put development checks in
`verification` or, without a profile, directly in the assignment.
Keep any quick feedback distinct from full QA. For a session-wide final
check, ask Codex to run the approved QA and build once after all items.
A profile's `final_checks` apply to each invocation. See
[verification ownership](validation.md#attempts-and-extra-commands).

### Python example (`example-python.json`)

This example shows an explicitly approved command without Make. Verify
the interpreter, arguments and tests before creating a private profile.

```json
{
  "version": 2,
  "identity": {
    "root": "/example/project",
    "git_dir": "/example/project/.git",
    "common_dir": "/example/project/.git",
    "dev": 123,
    "ino": 123,
    "git_dev": 123,
    "git_ino": 123
  },
  "model": "<APPROVED_MODEL_NAME>",
  "verification": "Run /example/bin/python3 -B -m unittest discover -s tests and review failures."
}
```

Replace the whole identity object with the verified report identity and use approved model and tool paths. The numeric
identity fields are the device and inode integers from the assessment
report. If the report flagged workspace configuration, symlinked paths or
transitive make dependencies, resolve those risks before authorizing any
check.

## Begin supervised work

Use the [first assignment prompt](prompts.md#first-implementation) with
the agreed plan. Confirm actual edit and QA access here before unattended
work. Follow the [worked milestone](workflow.md) for planning, review,
local commits and owner-controlled delivery.

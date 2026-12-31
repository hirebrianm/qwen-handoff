# Onboarding an unfamiliar project

## Prepare a project in chat

Start with an idea in ordinary chat. If you already have a Git project,
[assess it first](prompts.md#assess-an-existing-project).
For an existing folder without Git, agree on what to preserve before setup.
You can start without `AGENTS.md`, Make, a profile or a roadmap.

```text
Help me plan a project for Qwen Handoff.
https://github.com/hirebrianm/qwen-handoff/blob/main/docs/onboarding.md

Ask about my idea and any existing conventions.
Discuss design choices, then propose a small first goal,
an example and a test. Draft only the instructions and
checks we need. Explain each file.
No local access, commands, edits, Git changes or workers.
```

**Review the plan.** Ask for revisions until the checks make sense.
For setup files, follow up in the same chat.

```text
Ask before folder access. Show me the setup files and wait
for approval. Make only those edits and show me the result.
Keep existing work. Ask separately before tests, Git setup
or a baseline commit. Review what Git would track. Exclude
secrets. No feature work, workers or publication.
```

Once you have a Git checkout with a first commit, [agree on one task](#begin-supervised-work).
For planning through delivery, [follow the export example](workflow.md).

## Prepare it yourself

**Already have a project?** Open it in your coding assistant. Preserve
existing conventions, inspect pending work and back up valuable files.
Use the [passive assessment prompt](prompts.md#assess-an-existing-project)
first. It checks which Git checkout you mean and suggests possible
commands without running the project. Confirm the branch, latest commit
and changes, including new files. Keep one writer.

**Starting from scratch?** Begin with one behavior and one test. You can
copy a complete [Python](../examples/python/) or [Go](../examples/go/)
sample into a new directory. Review the files and
[setup instructions](../examples/README.md), initialize Git and make a
baseline commit before delegation.

**Already have repeatable checks?** [Agree on one change](#begin-supervised-work)
and use them. Otherwise start below.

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

Continuous integration (CI) runs the team's checks on a hosted revision.
Use the same commands locally where practical. For a feature like
[exporting every page](workflow.md), keep the cursor design in the
architecture guide and the expected output in the milestone and tests.

Keep the current change and its acceptance cases in the assignment.
Put development checks in that brief or a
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

Confirm both clients receive the rules. Check your assistant's documented
project instructions, such as [Codex AGENTS.md discovery](https://developers.openai.com/codex/guides/agents-md/).
In a fresh conversation ask which files apply and request a distinctive
rule. An assistant may require a different entry point.
For Qwen Code check [native discovery](qwen-code.md#keep-instructions-focused),
including trusted folders and custom filenames. During an authorized
small assignment ask the worker to identify that rule and check the
result against it. A correct answer can also come from reading the file
later. For stronger evidence check authorized, nonsecret loaded-file
indicators where available. Resolve conflicting or missing instructions
before depending on them.

### Start with one repeatable check

Look at the README, build scripts, package scripts, CI and tests. If
nothing exists, choose one behavior with a clear expected result.
For pagination, supply two pages and assert every record in order.
Agree on the test and command with the owner before running or adding it.
If you cannot verify the behavior yet, make that gap the first discussion.

For the two [Python files](../examples/python/), run
`python3 -B -m unittest -v test_greeting` in the project terminal.
Expect exactly one passing test. In a disposable copy change the expectation
and [confirm the failure](tutorial.md#short-compatibility-trial). Restore
that copy's original expectation and confirm the pass. This guards against
a suite that succeeds without exercising your change.

### Starter Makefile

If your project uses Make, a single command can run the whole approved
quality assurance (QA) plan. Here's a small alternative for the greeting
files with [Ruff installed](../examples/README.md#developer-setup).
Use literal tabs before recipes. The default build imports the module.

```makefile
.PHONY: build fmt-check lint test qa

build:
	python3 -B -c "import greeting"

fmt-check:
	ruff format --isolated --no-cache --check .

lint:
	ruff check --isolated --no-cache .

test:
	python3 -B -m unittest -v test_greeting

qa: build fmt-check lint test
```

Run `make qa` at the root. Expect a successful import, clean formatting
and lint, and one passing test. A failing command should stop Make with
a nonzero exit. Review recipes and dependencies before approval.
The [full examples](../examples/README.md#same-checks-for-everyone)
add deliberate formatting and safeguards. See [JavaScript](../examples/README.md#javascript)
or [direct commands without Make](../examples/README.md#without-make).

## Begin supervised work

Agree on the model, provider, access, scope, budget and time.
[Choose checks and an optional profile](prompts.md#configure-qwen-owned-verification),
then [ask your assistant to run Doctor](diagnostics.md#project-preflight).
It checks local prerequisites without launching Qwen Code.
Use the [first assignment prompt](prompts.md#first-implementation) with
the agreed plan. Confirm actual edit and QA access here before unattended
work. Follow the [worked milestone](workflow.md) for planning, review,
local commits and owner-controlled delivery.

## Assess before running commands

The following reference explains the passive report and private profiles.
If your assistant already completed assessment, reuse the reviewed findings.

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
check, ask the supervisor to run the approved QA and build once after all items.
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

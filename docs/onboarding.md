# Onboarding an unfamiliar project

Onboarding starts with a passive, read-only assessment. Use a trusted Python and Git on a trusted
absolute PATH. Run the assessment from outside the checkout.

```sh
python3 -I -B /path/to/skill/scripts/assess.py "/path/to/project"
```

If omitted, the directory defaults to the current working directory. The report includes the following fields.

- `profile` holds just project version 2 and the identity. The same `identity` field provides the canonical
  checkout identity exactly as
  `checkout.identify` computes it (root, per-worktree and common Git
  directories, plus device and inode numbers for the root and Git
  directory). The profile proposal is **identity-only**. It never contains
  commands, guidance or any executable approval.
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

1. Run the assessment and record the printed identity.
2. Independently verify the identity matches the canonical checkout you
   intend to onboard. Linked worktrees need separate profiles and moving or
   replacing a checkout requires reassessment.
3. Review the indicators and manually verify each suggested command and its
   transitive dependencies. A report without a `Makefile` suggests nothing, so
   take candidate commands from the project's own guidance instead. Never copy a
   suggestion into a profile without review.
4. Create the trusted profile **outside** the checkout, at
   `~/.config/qwen-handoff/projects/NAME.json`, following the private
   directory, ownership and permission rules in
   [configuration](configuration.md). Keep user defaults at version 1.
   New project profiles use version 2. Unknown fields fail closed.
5. Review [native permissions](configuration.md#native-permissions-and-migration). The
   runner never discovers profiles automatically and a model is required.

Put recurring developer commands in [verification](configuration.md#validation-compatibility).
Move unconditional QA out of guidance, which reaches investigations.
Use `checks` and `final_checks` for separate supervisor commands with
absolute normalized executables. Existing full Make entries retain
developer ownership and take priority over the text. Keep secrets out.

### Consumer Make workflow

Use repeatable targets for setup, build, quick checks and complete QA.
Make the default build useful and list the targets in help. Humans and
agents can then repeat the same build during onboarding, development,
QA builds, CI and independent review. Keep setup explicit and separate.
Use ignored or external paths for build output and caches. Give each failed
check a nonzero exit and a short diagnostic naming the failing input.
For a small Python consumer, one possible reviewed Makefile is below.

```makefile
.DEFAULT_GOAL := build
.PHONY: help build qa-fast qa
help:
	@echo 'build  qa-fast  qa'
build:
	python3 -I -B -c 'import pathlib; p=pathlib.Path("app.py"); compile(p.read_bytes(), str(p), "exec")'
qa-fast: build
	ruff check --no-cache app.py tests
qa: qa-fast
	python3 -B -m unittest discover -s tests
```

For GNU Make, you can add the [parse-time guard](validation.md) to reject unsafe modes for explicit QA.
The [runnable examples](../examples/README.md) add formatting checks
and separate fix targets. Run tools in an external environment on PATH.
Use the verified identity and model as in the Python profile below.
For supervised implementation, require Qwen to run full QA after every
part, including the last. Substitute the verified absolute Make path.

```json
{
  "verification": "Run /usr/bin/make qa at the checkout root after your last change.",
  "protect": ["Makefile"],
  "checks": [],
  "final_checks": []
}
```

Text alone cannot discover Make inputs. Protect literal includes too. If QA delegates to a
script such as `ci/check`, add that path to the same `protect` array. Include any ignored inputs that determine acceptance.
See [validation integrity](validation.md).

Use `final_checks` only for extra commands that should run at the end
of **each invocation**. A repair repeats them and an earlier failure can skip them.
For a multi-item session ask Codex to run final
QA and build once after the last item. Put optional fast feedback in the
brief. See [validation alternatives](validation.md#fast-feedback-and-write-boundaries).

Without Make, use equivalent developer instructions. For a supervisor-only
plan instead, approve argument lists such as these.
Replace the examples with actual project commands. Protect additional
scripts and configuration explicitly.

```json
{
  "checks": [
    ["/example/bin/python3", "-I", "-B", "-c", "import pathlib; p=pathlib.Path('app.py'); compile(p.read_bytes(), str(p), 'exec')"],
    ["/example/bin/ruff", "check", "--no-cache", "app.py", "tests"]
  ],
  "final_checks": [["/example/bin/python3", "-B", "-m", "unittest", "discover", "-s", "tests"]]
}
```

### Project guidance and commands

Use verification for the formatter command and when to run it.
A Go project is onboarded exactly like any other project. Record the verified
identity, read the project's own guidance (the `AGENTS.md`, `CLAUDE.md`,
`GEMINI.md`, `QWEN.md` or `README.md` files the assessment reports) and approve concrete
commands explicitly. For example, approve `["/example/bin/make", "qa"]`
for complete QA and suggest `go test ./...` in the brief for feedback. Listing it
as an additional profile check schedules a separate supervisor run. Ensure you
have verified those executables and their transitive dependencies yourself.
Nothing in the assessment authorizes either command, and the report never groups
a checkout by language.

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

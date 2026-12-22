# Onboarding an unfamiliar project

Onboarding starts with a passive, read-only assessment. Use a trusted Python and Git on a trusted
absolute PATH. Run the assessment from outside the checkout.

```sh
python3 -I -B /path/to/skill/scripts/assess.py "/path/to/project"
```

If omitted, the directory defaults to the current working directory. The report includes the following fields.

- `profile` holds just version 1 and the identity. The same `identity` field provides the canonical
  checkout identity exactly as
  `checkout.identify` computes it (root, per-worktree and common Git
  directories, plus device and inode numbers for the root and Git
  directory). The profile proposal is **identity-only**. It never contains
  commands, guidance or any executable approval.
- `indicators` contains bounded root-level observations (Go, Python and generic
  manifests, guidance files, formatting configuration, test directories, CI
  including `.github/workflows` file names, and plausible Makefile
  targets). There is no broad recursion.
- `suggestions` contains validation hints as untrusted argv lists, marked
  `"trusted": false`. They are inputs for review, never approvals.
- `risks` lists compatibility and trust concerns such as workspace
  configuration, transitive make dependencies, submodules and refused
  symlinks.

## Trust boundaries

The assessment never executes project code, launches a client, writes
configuration or alters the checkout. Its only subprocess is the read-only
`git rev-parse` plumbing from `checkout.identify`, which runs with a clean
environment, no hooks, and a trusted absolute `PATH`. Empty or relative
`PATH` values and a `git` resolving inside the checkout are refused, and
the report is refused when the identified root does not contain the
assessed directory.

A `Makefile` is parsed only when it is a regular file within the 64 KiB
limit. Symlinks, FIFOs and oversized files are refused and reported as
risks, never followed or executed. CI inspection refuses symlinked `.github`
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
   transitive dependencies. Never copy a suggestion into a profile without
   review.
4. Create the trusted profile **outside** the checkout, at
   `~/.config/qwen-handoff/projects/NAME.json`, following the private
   directory, ownership and permission rules in
   [configuration](configuration.md). Every file requires
   `"version": 1`. Unknown fields fail closed.
5. Select the profile explicitly with `run.py BRIEF --profile NAME`. The
   runner never discovers profiles automatically and a model is required.

In a project profile, `checks` and `final_checks` are arrays of argv arrays
whose first element must be an absolute normalized path. Placeholders below
stand in for values you must read from your own assessment report and
verified tool locations. Keep secrets out of profiles and guidance.

### Consumer Make workflow

Use repeatable targets for setup, build, quick checks and complete QA.
Make the default build useful and list the targets in help. Humans and
agents can then repeat the same build during onboarding, development,
QA builds, CI and independent review. Keep setup explicit and separate.
Write build products and caches outside the checkout. Give each failed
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

Use the verified identity and model as in the Python profile below.
For that reviewed consumer, replace the validation fields with these
approved vectors. Omit the quick vector if only full QA is approved.

```json
{
  "checks": [["/example/bin/make", "qa-fast"]],
  "final_checks": [["/example/bin/make", "qa"]]
}
```

In a consumer without Make, approve the equivalent vectors directly.
Only the supervisor runs these. Replace examples with the actual project
commands. Protect additional scripts and configuration explicitly.

```json
{
  "checks": [
    ["/example/bin/python3", "-I", "-B", "-c", "import pathlib; p=pathlib.Path('app.py'); compile(p.read_bytes(), str(p), 'exec')"],
    ["/example/bin/ruff", "check", "--no-cache", "app.py", "tests"]
  ],
  "final_checks": [["/example/bin/python3", "-B", "-m", "unittest", "discover", "-s", "tests"]]
}
```

### Optional Go example (`example-go.json`)

```json
{
  "version": 1,
  "identity": {
    "root": "/example/project",
    "git_dir": "/example/project/.git",
    "common_dir": "/example/project/.git",
    "dev": 123,
    "ino": 123,
    "git_dev": 123,
    "git_ino": 123
  },
  "go": true,
  "model": "<APPROVED_MODEL_NAME>",
  "checks": [["/example/bin/go", "test", "./..."]],
  "final_checks": [["/example/bin/make", "qa"]]
}
```

### Python example (`example-python.json`)

```json
{
  "version": 1,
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
  "final_checks": [["/example/bin/python3", "-B", "-m", "unittest", "discover", "-s", "tests"]]
}
```

Replace the whole identity object with the verified report identity and use approved model and tool paths. The numeric
identity fields are the device and inode integers from the assessment
report. If the report flagged workspace configuration, symlinked paths or
transitive make dependencies, resolve those risks before authorizing any
check.

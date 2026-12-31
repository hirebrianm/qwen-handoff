# Two independent consumer projects

For a [short compatibility trial](../docs/tutorial.md#short-compatibility-trial),
use only [greeting.py](python/greeting.py) and [test_greeting.py](python/test_greeting.py).
That trial uses the Python standard library. Skip the tool setup below.

For the full examples, copy [python](python/) or [go](go/)
outside this checkout. Review the code and initialize each copy as a separate
Git repository with an initial commit. The
[engineering walkthrough](../docs/tutorial.md#comprehensive-engineering-walkthrough)
covers setup, a failing test and a correction with full Make QA.

## Optional personal guidance

[QWEN.md.example](QWEN.md.example) is a standalone example outside the
installed skill. Its name avoids default instruction discovery. Review
[existing instructions](../docs/qwen-code.md#keep-instructions-focused)
first. Adopt only useful, nonconflicting passages by choice. Copying the
whole example into multiple scopes can repeat or contradict team rules.
Neither sample project requires a global instruction file.

## Developer setup

- For the full Python example use Python 3.11+ on Linux or 3.13+ on macOS.
  Create a dedicated external
  virtual environment. Run these setup commands once in a trusted shell.
  Export the same PATH in the supervisor session and CI job. The tools must
  be available to subprocesses without interactive shell initialization.
- Go example only, install a supported Go toolchain for the 1.22 language
  level or later. Check `go version` and `command -v gofmt`. Use the same
  reviewed version in CI. This example has no external modules. The
  Makefile disables toolchain auto-download, the module proxy and workspace
  discovery. Keep caches in a writable location outside the checkout.

```sh
python3 -m venv "$HOME/.venvs/greeting-qa"
"$HOME/.venvs/greeting-qa/bin/python" -m pip install ruff==0.17.8
export PATH="$HOME/.venvs/greeting-qa/bin:$PATH"
ruff --version
```

## Same checks for everyone

Keep your existing build system. If you need a common interface,
start with the targets that help your project. Both sample Makefiles
support the core commands below. Inspect recipes before giving approval.
Even checks can write caches.

| Command | Purpose |
| --- | --- |
| `make` or `make build` | Import the Python module or build Go packages. Builds can produce artifacts. |
| `make fmt` | Rewrite source deliberately, then review the diff |
| `make fmt-check` | Reject formatting differences without repairing them |
| `make lint` | Run Ruff or Go vet for static analysis |
| `make test` | Run the project tests, including regression cases |
| `make qa-fast` | Optional quick feedback from formatting checks and lint |
| `make qa` | Build, check formatting and lint, run all tests and any additional project gates |

Two optional extensions **not defined in these samples** are
`make test-cover` for separate coverage measurement and `make clean`
to remove only known generated artifacts. The Go sample already reports
coverage during `make test`.

Use GNU Make for these examples. Run `make help` and `make qa`. Both QA
targets include the default build, formatting check, lint and tests.
Repeat full QA in CI and check `git status --short`.
`make fmt` belongs to the developer. Never grant it as a general check.
Python QA includes Ruff security checks. Go uses vet.
Both guard an explicit GNU Make `qa` goal at parse time.
Check that `MAKEFLAGS=-n make qa` fails before any recipes and that
normal `make qa` runs the tests. Finish formatting before the final QA
call and repeat QA after any edit. Review [limitations](../docs/validation.md).
Neither toy project ships Markdown. Add documentation lint when needed.

In a throwaway copy try adding spaces inside the test call, an unused
Python import or a wrong Go format verb, then an incorrect expected
greeting. Try one change at a time and verify failure without silent repair.
These are consumer decisions. The supervisor needs no language plugins.

## Profile recipes

Adapt the tutorial's private profile generator for each checkout. Use a
unique name, current assessment, approved model and project-specific guidance.
Use `greeting.py` and `test_greeting.py` for Python, `greeting.go` and
`greeting_test.go` for Go. The following fields work for either Makefile
when `/usr/bin/make` is the approved program. Add the verified identity
and version from that copy. For Qwen to run full QA after every part,
start with these validation fields.

```json
{
  "verification": "Use the approved formatter on affected files. Run /usr/bin/make qa.",
  "protect": ["Makefile"],
  "checks": [],
  "final_checks": []
}
```

Text alone does not trigger Make input discovery. If your Makefile invokes a separate script, add its exact path to
`protect`, for example `"protect": ["Makefile", "ci/check"]`. Include ignored validation
inputs. Leave ordinary development files and disposable caches out of
this list. See [validation integrity](../docs/validation.md).

Give the worker the relevant paths in the brief. Review native permissions.
Qwen runs full QA from the root using its native shell after the last
edit. If formatting fails, use the project's formatter on the intended
files and rerun full QA. Mention optional `make qa-fast` in the brief.
Both examples include lint in QA. If your project keeps lint separate,
ask Qwen to run it before QA. Repeat lint in the approved supervisor plan
only for a distinct check or an explicit requirement.

Use the approved absolute Make command if PATH selects a different executable.
Leave the optional final session check to the supervisor. Extra commands in `final_checks`
follow the last part per invocation. A repair repeats them and an earlier failure can skip them.

## Without Make

Run each approved command separately at the project root. For the
[Go sample](go/Makefile) use `go build ./...`, `gofmt -l *.go` (require
empty output as well as success), `go vet ./...` and
`go test -count=1 -cover ./...`. Keep the sample's toolchain and network
restrictions. Use the Makefile's explicit failure check for formatting
when automating this sequence.

### JavaScript

For JavaScript with a supported Node.js and npm, reuse existing package
scripts. For example, a project already using Prettier, ESLint and the
Node test runner with discovered tests could merge these entries into
its existing `package.json` scripts. Keep its locked tool versions and
configuration. No JavaScript tools are required by Handoff.

```json
{
  "scripts": {
    "fmt": "prettier --write .",
    "fmt:check": "prettier --check .",
    "lint": "eslint .",
    "test": "node --test",
    "qa": "npm run fmt:check && npm run lint && npm test"
  }
}
```

Review lifecycle hooks and dependencies before setup. With tools installed,
run `npm run qa`. Require the expected tests to run. Change an expected
value in a disposable copy and confirm that QA fails on that assertion.
Use `npm run fmt` only for approved development writes. Include the team's
build or type check in QA where applicable. Use the same plan in CI.

To try the scripts with existing tools in a disposable directory, use
the JSON above as `package.json`, add `eslint.config.mjs` with
`export default [{ rules: { "no-undef": "error" } }];` and save this
as `greeting.test.mjs`. Run `npm run qa`. Change just the expected greeting
to `Welcome, Sam!` to exercise the failure.

```js
import test from "node:test";
import assert from "node:assert/strict";
const greet = (name) => `Hello, ${name}!`;
test("greeting", () => assert.equal(greet("Sam"), "Hello, Sam!"));
```

### Python without Make

For a profile with Ruff and direct tests, copy just the two Python files
before the initial commit. Assess again. To have Qwen run the checks, add
`"verification": "Run ruff format --check ., ruff check . and python3 -B -m unittest discover."`
to that private profile after verifying both tools.

For a supervisor-only alternative, omit the text and use these fields
with the verified version and identity. Substitute real, reviewed
absolute programs. Test these vectors yourself. No shell expansion occurs.

```json
{
  "checks": [
    ["/opt/tools/ruff", "format", "--isolated", "--no-cache", "--check", "."],
    ["/opt/tools/ruff", "check", "--isolated", "--no-cache", "."]
  ],
  "final_checks": [["/opt/tools/python3", "-B", "-m", "unittest", "discover"]]
}
```

This plan checks style on every part and runs tests at the end. Move tests
to `checks` for every part. The supervisor runs these commands directly.
This suppresses inherited verification. Review the code and
diagnostics independently.

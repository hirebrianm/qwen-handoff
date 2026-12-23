# Two independent consumer projects

Copy [python](python/Makefile) or [go](go/Makefile) outside this checkout.
Initialize each copy as its own Git repository with an initial commit.
Review the code first. The [Python tutorial](../docs/tutorial.md) walks
through the exact setup, a failing test and a corrected implementation.

## Developer setup

- Python example only, use Python 3.11+ and create a dedicated external
  virtual environment. Run these setup commands once in a trusted shell.
  Export the same PATH in your Codex session and CI job. The tools must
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

Run `make help` then `make` (build), `make fmt-check`, `make lint`,
`make test` and `make qa`. Repeat full QA in CI and check `git status --short`.
`make qa-fast` checks style and lint. `make fmt` deliberately rewrites
source and belongs to the developer. Never grant it as a general check.
Python includes Ruff security checks. Go uses vet and reports test coverage.
Neither toy project ships Markdown. Add documentation lint when needed.

In a throwaway copy try adding spaces inside the test call, an unused
Python import or a wrong Go format verb, then an incorrect expected
greeting. Try one change at a time and verify failure without silent repair.
These are consumer decisions. The supervisor needs no language plugins.

## Profile recipes

Follow the tutorial's private profile generator for **each** checkout using
a different profile name, current assessment and appropriate files.
Use `greeting.py` and `test_greeting.py` for Python, `greeting.go` and
`greeting_test.go` for Go. The following fields work for either Makefile
when `/usr/bin/make` is the approved program. Add the verified identity
and version from that copy. For independent full QA after every part,
start with these validation fields.

```json
{
  "checks": [["/usr/bin/make", "qa"]],
  "final_checks": []
}
```

If your Makefile invokes a separate script, add its exact path to
`protect`, for example `"protect": ["ci/check"]`. Include ignored validation
inputs. Leave ordinary development files and disposable caches out of
this list. See [validation integrity](../docs/validation.md).

Give the worker the relevant paths in the brief. Review native permissions.
For optional fast feedback prepend `["/usr/bin/make", "qa-fast"]` to
`checks` using the same executable. The supervisor then runs both on
each part, even if full QA already includes those quick checks.

`checks` runs after each part including the last. Reserve `final_checks`
for additional combined checks. Listing full QA solely there provides no
independent full QA between parts. For Make QA assignments every worker
attempt still needs authenticated full evidence after the last edit.
Only grant an approved external file formatter on explicit paths as
described in [configuration](../docs/configuration.md). A project wrapper
can fix recurring style issues before full developer QA without broad
working-tree writes.

## Without Make

For a separate copy of just the two Python files, omit the Makefile
before the initial commit. Assess again and use the following fields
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
to `checks` for every part. Only the supervisor runs these generic vectors.
There is no developer-side Make tool or authenticated developer receipt
for them. Review code and diagnostics independently in all cases.

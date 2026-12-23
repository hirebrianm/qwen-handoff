# Validation integrity

Git lists tracked paths and nonignored new files using `git ls-files`.
Handoff hashes their working bytes, modes and symlink spellings and
records relevant parent directories. Existing uncommitted work counts.
The same selection feeds change reports, read-only comparisons and
developer QA digests. Handoff adds approved Make inputs, explicit
formatter targets, client startup files and `protect` paths **even when
ignored**. Git metadata, ordinary ignored output, nested repositories
and external dependencies need separate review. An ignored input that
you omit from the plan can change without invalidating a receipt.

For example, if `make qa` includes `rules.mk` and runs `ci/check`, Handoff
follows the literal include. Add `"protect": ["ci/check"]` to the project
profile. Include any other files that define what passes, such as an
ignored test configuration. Use exact files, not directories or globs.
A helper under `tools/`, a lock file or a package manifest has no special
status just because of its name.

Git uses repository ignore rules with global excludes disabled. A listing
failure stops verification. Each snapshot allows 50,000 entries, 256 MiB
of selected content and a 15-second cooperative deadline. Unrelated
ignored trees do not consume the content budget. Large tracked fixtures
still count. Selected special files and unstable reads stop verification.
The comparison cannot establish index integrity or detect all concurrent
or transient changes. Inspect staged and unstaged work separately.

The receipt helper authenticates a bounded chain of up to eight developer
events with a fresh per-attempt HMAC key. The signature binds the approved
plan, attempt, event order, times, result and post-check tree digest. It
detects invalid records and cross-attempt replay. It cannot authenticate a
hostile same-user process that can inspect the key, prove that a check is
meaningful or detect every rollback to an earlier valid prefix. Independent
validation and review remain required.

The validation subprocess environment carries HOME, PATH, LANG, LC_ALL and
temporary-directory variables when present. System and global Git configuration
and Git terminal prompts are disabled. Make overrides and ordinary client
credential variables are omitted. Commands can still read local files,
project Git configuration, tool caches and credentials accessible to the user.
Use a trusted environment and isolated execution where appropriate.

## Running an approved plan

For independent full QA after each part, put the approved Make QA vector
in `checks`. Use the verified program path for your project.

```json
{
  "checks": [["/usr/bin/make", "qa"]],
  "final_checks": []
}
```

Reserve `final_checks` for additional checks on the combined result.
An identical full Make QA vector in both lists runs once at the last
boundary. Keep quick checks before full QA. Developer receipts remain
mandatory on every implementation attempt with that plan. Analysis can
only request separately authorized supervisor checks.

A profile selects absolute validation executables. Direct CLI checks use
trusted shell-style quoting to form argument vectors. No shell is inserted.
The runner resolves executables outside the checkout before launch. The
operator still approves every argument, dependency and interpreter. Do not
approve shell snippets or arbitrary script execution based on repository hints.

An exact Make invocation with the single target `qa` enables the fixed
developer tool. It accepts an empty object. An approved formatter
requires exact, regular, single-link files within the checkout.
Both paths check the formatting scope. The worker cannot choose a command.
Other approved validation commands are supervisor-only.

The runner checks the branch, HEAD and checkout identity. A Make plan
freezes the root entry points, including alternate names, and literal
includes. Handoff also monitors `.qwen/settings.json`, local settings,
`.mcp.json`, `.env` and `.qwen/.env` at the checkout root. Protection
includes case and Unicode spelling variants. Use `--protect relative/file`
to add dependencies to a launch. Reassess infrastructure changes before
executing checks. `--inspect-first` allows edits without executing checks
and never approves them.

Read-only analysis freezes the selected snapshot. The report includes
a count and up to 100 paths. Check the complete diff and new files.
Detection occurs at boundaries, after writes may already have happened.

Each supervisor command and each developer invocation has an independent
120-second default budget. Set `--check-timeout` from 1 to 3600 seconds.
Output over 1 MiB fails validation. Diagnostics sent back to the worker
are limited to 6,000 source bytes plus a truncation marker. Keep check
logs private. On completed developer QA, inspect `*.developer-N.log` locally
for raw output. Success reports elapsed time and counts lines beginning
with `warning:` when present. Redaction of common secrets and home paths in
failure excerpts is best effort. Never authorize checks that emit secrets.
Treat logs and excerpts as untrusted data. Neither a noisy process nor a quiet one earns extra time.

The tool uses a private temporary plan file, removed when the attempt ends.
An interrupted invocation leaves a pending marker that blocks handoff.
A valid final receipt must match the current worktree and follow the last
observed edit. The supervisor still repeats the approved checks. Repeated
developer requests are limited to eight recorded invocations per attempt.
Interrupted supervisors can leave sensitive private artifacts behind.

## Fast feedback and write boundaries

For fast feedback plus independent full validation on every part, approve
`--check 'make qa-fast'` then `--check 'make qa'` with the same executable.
The alternative `--check 'make qa-fast' --final-check 'make qa'` runs only
the fast check independently on intermediate parts. It postpones independent
full QA until the last part. Both plans require fresh developer full QA
on every applicable attempt. The
optional `mcp__scoped__make_qa_fast` tool accepts only an empty object.
It never formats. A signed `developer_qa_fast` event consumes one of the
same eight requests. The last slot is reserved for `developer_qa`. Finish
with a successful full request after any fast call or edit. Status and
pass records separate `developer_qa_fast_*` from full `developer_qa_*`
runs, failures and seconds. The supervisor repeats the approved commands.
Use ignored or external locations for disposable output. Checks that change
the selected snapshot stop verification. Preserve edits and reassess.

Literal Make includes are followed recursively, including missing optional
inputs. Linked, external or dynamic include expressions require inspection.
This lightweight check cannot interpret Make. Review generated recipes,
sub-makes and indirect inputs yourself. If a validation dependency
needs editing, separate that change for independent review.

Prefer a read-only format check. For CLI plans a reviewed absolute
`--formatter /opt/project/bin/format-files` receives just the ordered
`--format-file src/item.py` values. The wrapper must fix options itself, accept
only those operands and disable discovery of extra targets. Even ignored targets
are included in the snapshot. The supervisor
runs it before validation. It checks exact names, links, boundaries and
checkout identity. A changed developer tree requires a new full developer
pass. See [formatter results](editing.md#formatter-results). A profile
can pin the wrapper using `formatter`. Either mode
requires explicit targets on each execution. To run the same wrapper before
developer full QA, add `--developer-format`. Fast checks never format.
Neither guidance nor a blanket
`make fmt` grants write authority. If the tool cannot respect file scope,
withhold formatting and ask the operator to format separately before fresh
full validation. Snapshot checks detect changes after execution and cannot
confine arbitrary programs. Only authorize trustworthy tools.

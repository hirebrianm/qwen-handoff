# Validation integrity

Workspace comparisons use bounded local snapshots of relative paths, modes,
regular file contents and symlink spellings. They include existing edits and
untracked or ignored files. They skip Git metadata, Python bytecode cache
directories and the legacy root `.qwen/work` tree. Symlink targets outside
the tree, concurrent changes between snapshots, Git index changes and external
dependencies require independent inspection. The digest reflects the contents without retaining source
text. Protect the local evidence and treat paths as sensitive.

Limits per scan are 50,000 entries, 256 MiB and a 15-second cooperative
deadline. Unsupported special files, scan errors and detected concurrent
changes stop verification. Use a small dedicated trusted checkout for large
projects. This comparison provides no OS isolation.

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

The runner checks the branch, HEAD and identity and freezes Makefiles,
`.mk` and `.mak` inputs, submodule metadata and selected root manifests
and workspace settings. Add `--protect relative/file` for each additional
script, include or configuration input. Protection also covers case and
canonical Unicode spelling variants, even on case-sensitive systems. Review
transitive dependencies manually. Reassess any infrastructure change
separately before execution.
`--inspect-first` permits edits but skips validation and never approves them.

Use repeatable `--allow-edit relative/file` to detect changes outside an
exact set, including newly created directories or output files. This can
also block generated files. Direct build products, coverage and tool caches
to private external scratch space. Ignoring them in Git does not exempt
them. Without edit grants, scoped sessions freeze the entire snapshot.
The report includes the count and up to 100 paths. Detection occurs at
boundaries, after writes may already have happened. Preserve the working
tree and review changes, including initial user edits.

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
Move check outputs and caches outside the checkout. Checks that change the
snapshot now stop verification. Preserve edits and reassess before retrying.

Literal Make includes are followed recursively, including missing optional
inputs. Linked, external or dynamic include expressions require inspection.
This lightweight check cannot interpret Make. Review generated recipes,
sub-makes and indirect inputs yourself. The tools directory, lock files,
installer, offline driver, CI definitions and root lint configuration also
receive protection. Use additional explicit protection for dependencies
specific to your project. Codex handles validation changes separately.

Prefer a read-only format check. For CLI plans a reviewed absolute
`--formatter /opt/project/bin/format-files` receives just the ordered
`--format-file src/item.py` values. Also specify `--allow-edit src/item.py`
and all other assigned files. The wrapper must fix options itself, accept
only those operands and disable discovery of extra targets. Bytecode
cache paths excluded from snapshots cannot be formatter targets. The supervisor
runs it before validation. It checks exact names, links, boundaries and
checkout identity. A changed developer tree requires a new full developer
pass, even when [formatter recovery](editing.md#formatter-results) is
available. A project profile can pin the wrapper using `formatter`. Either mode
requires explicit targets on each execution. To run the same wrapper before
developer full QA, add `--developer-format`. Fast checks never format.
Neither guidance nor a blanket
`make fmt` grants write authority. If the tool cannot respect file scope,
withhold formatting and ask the operator to format separately before fresh
full validation. Snapshot checks detect changes after execution and cannot
confine arbitrary programs. Only authorize trustworthy tools.

# Native edits and recovery

Qwen Code uses `read_file`, `edit` and `write_file` at the Git root.
It can create a missing file, inspect it, revise it, see a failed
project check and correct it in one attempt. Use narrow incremental
changes. Verify encoding, final newlines and file modes independently.

## Preserve existing work

Before delegating, inspect staged, unstaged, untracked and ignored work.
Save important files separately with permissions intact. For risky work
prefer a disposable worktree with a separate checkout-bound profile.
Git history alone cannot recover changes that were never committed.

Review [native permissions](configuration.md#client-isolation). The brief
describes intended scope. Native writes can replace whole files. Handoff
neither approves individual paths nor keeps a per-file journal. It checks
validation inputs and reports observed workspace changes. Keep private
data out of the client's reach using filesystem isolation where needed.

## Formatter results

Prefer project-owned format checks. When a write step is necessary,
approve a dedicated wrapper and explicit operands. Check the full diff
even after normal exit. A formatter can damage its assigned files or
leave partial output. Out-of-scope formatter changes stop validation.
If formatting changes bytes after developer QA, the receipt goes stale.
Preserve the result, review it and require a fresh full developer pass.

## Operator recovery

Stop the worker and verify cleanup. Preserve the current state separately.
Compare the baseline and result with `git status --short`, `git diff` and
`git diff --cached`. Inspect new files separately. Reconcile changes
against your independent backup and keep later edits. Never reset a
checkout automatically. Authorize corrections or recovery explicitly and
repeat validation. See [safeguards](safeguards.md).

## Historical RC3 evidence

Keep any RC3 batch directories private and unchanged. For an old journal
use the matching retained RC3 scripts or extract the verified RC3 archive
privately and set `RC3` to its `skill` directory. Use the original checkout
and branch. From the checkout root preview the exact recorded file.

```sh
python3 -I -B "$RC3/scripts/edits.py" "$BATCH" "$FILE"
```

Only after comparing the preview, current work and a separate backup
may the owner explicitly authorize the same RC3 command with `--apply`.
Stop on conflicts. RC4 neither consumes nor updates RC3 journals.

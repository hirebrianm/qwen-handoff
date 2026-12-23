# Safe editing and recovery

RC3 keeps RC2 profile schema 1. Replace legacy writing sessions with
explicit grants. Even `--legacy-tools` excludes native edit and write.
Never use ambient legacy reads for private work. Recheck the client
[inventory](diagnostics.md) after upgrading. No profile grants writes.

## Choose the smallest grant

Codex gives `--allow-edit PATH` for each relative file in an existing
directory. Add `--read-file PATH` independently for substitutions or
inspection of existing text. Search can reveal matching lines, but
does not authorize a substitution. Tools cannot grant themselves rights.

The scoped write tool takes `path`, `text` and one operation.

- `create` publishes a missing file at mode 0600 without overwriting a
  competing creation. This is the default without `old`.
- `edit` requires read permission and a nonempty exact `old` that occurs
  once, counting overlaps. Supplying `old` selects this operation by
  default. Use a short distinctive anchor and include it in the new text
  to insert next to it. Empty new text deletes the match. An absent,
  ambiguous or whole-content selector (even ignoring edge whitespace)
  fails. Request a narrow read when the current contents are uncertain.
- `append` adds nonempty text at EOF, including to an empty file.
  Include any needed separator. Neither create nor append needs a read.
- `replace` needs separate operator approval. For example, to regenerate
  one existing fixture, add both `--allow-edit sample.txt` and
  `--allow-replace sample.txt` to a single-part assignment. This grants
  no read. Automatic repairs share the same batch grants. Prefer
  `--repairs 0` for this operation. New correction or recovery batches
  must obtain their own exact grants. No wildcard or persistent permission.

Use owned, owner-writable, single-link regular UTF-8 files up to 4 MiB.
No NULs, mixed newlines, bare CR, special mode bits, symlinks or alias
spellings. LF in tool text matches the existing LF or CRLF convention.
A nonempty existing file must keep its final newline state and any
leading UTF-8 BOM. A single unterminated line defaults to LF for inserted
lines. Optional `final_newline=true` requests a terminator subject to
these rules. POSIX permission bits survive publication. Avoid files with
ACLs, extended attributes or special ownership needs. Inode, timestamps,
group and other metadata may change.

## What can still go wrong

The supervisor verifies the initial snapshot and records the actual
working file before launch. Each write checks identity, mode, time and
digest, stages bytes alongside the file, syncs them and rechecks the
parent and destination before atomic link or rename. Concurrent edits
can stop the assignment. A private pending fingerprint covers interruption
around publication. A forced kill can leave a `.handoff-*` staging file
or a second link. Inspect those manually before attempting recovery.

The checkout lock is advisory. There is a small race between verification
and publication or removal. Use a trusted local filesystem with one
writer. The client, formatter, validation programs and same-user processes
are trusted. External formatting has its own write behavior. Neither
snapshot comparisons nor this journal provide OS confinement.

For an original of N bytes a sticky review flag trips at cumulative
estimated loss of `min(4096, max(64, ceil(N/2)))` bytes or a result below
one quarter of N. Two or more lossy operations totaling at least 75% of
N also trigger review, including on small files. Each operation discounts a retained match or common
prefix and suffix. Appends are free. Formatter results get a separate
comparison against the original. Even approved replacements may end in
`attention` after successful checks. Repeated work may overcount and small
rewrites may escape detection. This heuristic spans a batch only.
Compare against original bytes, including comments and ordering, before
acceptance. Stop for explicit review of flagged work. A passing test run
cannot prove preservation.

## Operator recovery

Keep the private absolute batch directory from the event stream. Its
`recovery/` directory (0700) holds hashed names, private metadata and
0600 preimages. Up to 128 distinct edit paths and 32 MiB of initial bytes
per batch are allowed. Split larger assignments. Storage failures can
stop a pass. Preserve the entire batch including pending files.
Treat all such evidence like the source itself. Never include it in
worker context, search grants, support uploads or the repository.

Stop workers. At the same checkout root set `DEST` to the installed
skill and `BATCH` to the original absolute batch path. Preview first.

```sh
python3 -I -B "$DEST/scripts/edits.py" "$BATCH" sample.txt
# Only after confirming the preview and preserving any later work
python3 -I -B "$DEST/scripts/edits.py" "$BATCH" sample.txt --apply
git status --short
git diff
git diff --cached
```

The helper locks and checks checkout identity, branch and HEAD. It
requires the recorded file fingerprint or a matching pending publication.
It restores working bytes and mode, including preexisting untracked work,
or removes an unchanged newly created file. It never changes the index.
On refusal, keep both versions and reconcile privately. Never reset the
checkout. Inspect untracked files separately and rerun approved QA.
Recovery invalidates prior acceptance. There is no automatic expiry.
Retain batches through review and any rollback window. Afterwards remove
only the identified inactive batch under your private retention policy.

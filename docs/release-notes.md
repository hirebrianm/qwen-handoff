# Qwen Handoff v0.1.0-rc.4

Discuss the design with Codex, delegate implementation to Qwen Code and
bring the result back for independent review. The aim is to spend less
Codex time on routine implementation. Actual usage depends on the task,
model and review workload.

## Changes since RC3

Qwen Code now lists directories, finds and searches files, reads, creates
and edits through native tools at the checkout root. A worker can create
a file, inspect its work, correct failed checks and try again in one
assignment. The brief supplies scope and known facts. No file list is
required up front.

Handoff coordinates one foreground worker, checks tool inventory, enforces
deadlines and STOP, tracks changed paths and verifies validation evidence.
The MCP server offers only assigned Make QA. A successful developer pass
must follow the last edit, including in correction and recovery attempts.
The supervisor independently runs approved commands. Codex reviews the
entire result before acceptance.

## Try the candidate

Use a trusted macOS or Linux environment with Python 3.10+, Git,
POSIX directory locking, fwalk and waitid with WNOWAIT. Install a
compatible Qwen Code client and select an approved [provider](providers.md).
Start with a disposable project. From a verified extracted archive run

```sh
umask 077
parent=$(mktemp -d)
dest="$parent/qwen-handoff"
python3 -I -B install.py --version
python3 -I -B install.py install --dest "$dest"
python3 -I -B install.py install --dest "$dest" --apply
python3 -I -B install.py status --dest "$dest"
```

Expect 0.1.0-rc.4. Follow the [tutorial](tutorial.md) for persistent
discovery, private configuration and assessment. In a fresh Codex
conversation ask **Use $qwen-handoff for this project.** Review project
trust before authorizing any commands. Prefer full Make QA in per-part
checks. Projects without Make can supply [approved argument vectors](../examples/README.md#without-make)
for supervisor validation without a developer receipt.

## Compatibility and limitations

Disposable trials with Qwen Code 0.30.6 on Apple Silicon exercised native
discovery, read-only analysis, editing a newly created module, failed QA,
correction and fresh successful QA in one assignment. Verify other
clients, models and providers independently. A separate exact-byte
exercise failed to preserve a final newline and stopped at its deadline.
Use project-owned format checks and review file endings.

Isolated homes preserve reviewed routing and native permission rules.
Check project and system configuration before launch. Older workspace
settings may be rewritten automatically by the client. Preflight requires
schema 4 if workspace settings exist. Ordinary dotenv files, separate
MCP configuration and privacy preferences can remain in place under
the [client policy](configuration.md#client-isolation). Native
search does not have RC3's shallow retry. Keep searches narrow.
Inventory checks and workspace comparisons cannot sandbox same-user
processes. Inspect and protect every input that defines validation.

Git selects development files for monitoring. Ignored build products
generally stay out of the snapshot. Make entry points and literal
includes remain protected. Add exact paths to `protect` for other
validation dependencies, including ignored files. No special directory,
lock file, compiler or package manifest is presumed to define QA.

## Migration and recovery

Finish active work, back up the installation and existing working files,
then rehearse [upgrade and rollback](installation.md). Installer layout
6 recognizes the exact previous layouts including RC3. Keep the old
private profiles and [historical recovery evidence](editing.md#historical-rc3-evidence).
Follow [native migration](configuration.md#native-permissions-and-migration)
and create a new version 2 project profile. Never translate path grants
to unrestricted access automatically. RC4 has no custom editor, rewrite
heuristics or per-file restore command. Review new and deleted files as
carefully as modified ones. Use external isolation where access must be
restricted mechanically.

## Feedback and license

This is a release candidate. Report reproducible compatibility issues with
client and platform versions, expected behavior and a sanitized synthetic
example. Omit credentials, private paths, transcripts and project files.

Copyright 2026 Brian McGowan. Licensed under [Apache-2.0](../LICENSE).

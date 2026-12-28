# Installation and maintenance

For guided setup, [ask Codex to install](../README.md#install-with-codex).
For manual setup, use a trusted shell, a Codex host with skill support,
Git supporting absolute rev-parse paths and a filesystem with POSIX directory locking.
Use CPython 3.10+ on Linux or 3.13+ on macOS. Python added
[macOS waitid support](https://docs.python.org/3.13/library/os.html#os.waitid)
in 3.13. Check the actual build. It must expose `os.fwalk`, `os.killpg`,
`os.waitid` with `P_PID`, `WNOWAIT`, `WEXITED` and `WNOHANG`, and the
terminal child codes `CLD_EXITED`, `CLD_KILLED` and `CLD_DUMPED`.
Use the same interpreter for installation, [doctor](diagnostics.md)
and launch. The installer does not fetch anything. Named time zones
require system IANA time zone data. The commands below use `python3`
for the chosen interpreter.

## Verify the source

Find the latest published stable version in the
[official public repository](https://github.com/hirebrianm/qwen-handoff).
Check the release and its tag. Skip prereleases and stop if no stable version
is available. Use the full commit ID the tag points to, verified against
trusted release information. Check any published signature with a trusted
key. Never substitute a branch tip for a release.

For v0.1.0, set `REVIEWED_COMMIT` to that full ID. In a fresh shell,
fetch just the tag into an empty private directory. Stop on any failure.

```sh
set -eu
umask 077
: "${REVIEWED_COMMIT:?Supply the verified full release commit}"
source_dir=$(mktemp -d)
cd "$source_dir"
git init -q
git remote add origin https://github.com/hirebrianm/qwen-handoff.git
git fetch --no-tags origin refs/tags/v0.1.0
test "$(git rev-parse 'FETCH_HEAD^{commit}')" = "$REVIEWED_COMMIT"
git checkout -q --detach "$REVIEWED_COMMIT"
test "$(cat skill/VERSION)" = 0.1.0
```

Alternatively, if the publisher supplies the project tar and you have
a trusted digest for those exact bytes, set `EXPECTED_SHA256` and use
this block **instead** from the download directory. Automatically generated
archives can have different names, prefixes and digests.

```sh
set -eu
umask 077
archive=qwen-handoff-0.1.0.tar
printf '%s  %s\n' "${EXPECTED_SHA256:?Set the approved digest}" "$archive" | shasum -a 256 -c -
target=$(mktemp -d)
tar -xf "$archive" -C "$target"
cd "$target/qwen-handoff-0.1.0"
test "$(cat skill/VERSION)" = 0.1.0
```

Review the source before running it. Keep a verified copy including
`install.py`, `LICENSE` and `skill/` for maintenance. Store it outside
temporary directories. The installer does not install itself. See [archive reproduction](release.md#reproducible-source-archive).

## Install privately

Check Codex for existing registrations and locate any physical installation
and backups first. For an existing managed copy use [maintenance](#upgrade-rollback-and-removal).
Do not overwrite an unmanaged skill. Use a fresh private parent owned by
you, outside discovery and disjoint from the source. The destination must
be absolute and symlink-free with the exact leaf `qwen-handoff`.
The following example uses a new directory in your physical home.
Run from the verified source root. Check the version and preview before applying.

```sh
DEST="$(cd "$HOME" && pwd -P)/handoff-tools/qwen-handoff"
mkdir -m 700 "$(dirname "$DEST")"
python3 -I -B install.py --version
python3 -I -B install.py install --dest "$DEST"
```

Expect `0.1.0` and the intended new path. Then install and check for
`installed 0.1.0 verified (14 files)` for the stable release. The
unreleased development inventory has 16 files including `scripts/accounting.py` and `scripts/native.py`.

```sh
python3 -I -B install.py install --dest "$DEST" --apply
python3 -I -B install.py status --dest "$DEST"
diff -r -x .qwen-handoff.json -x LICENSE skill "$DEST"
cmp LICENSE "$DEST/LICENSE"
```

## Private installation and discovery

Keep exactly one registration. Check all applicable Codex skill locations,
including any existing `~/.codex/skills` entry. Skip linking if the installed
copy is already discoverable. For a host using the
[Codex user skills directory](https://developers.openai.com/codex/skills/),
use a trusted directory and link only the installed leaf.

```sh
mkdir -p "$HOME/.agents/skills"
LINK="$HOME/.agents/skills/qwen-handoff"
if test -e "$LINK" || test -L "$LINK"; then
  echo "Existing registration. Check its target before continuing." >&2
  exit 1
fi
ln -s "$DEST" "$LINK"
cmp "$LINK/SKILL.md" "$DEST/SKILL.md"
```

Restart the host if needed and open a fresh Codex conversation to
[verify discovery](../README.md#check-readiness). Confirm one enabled
skill resolving to the installed `SKILL.md` and check its sibling `VERSION`.
A file comparison alone cannot establish discovery. Keep source and backup
trees outside discovery. No inference is needed.

Try the [optional readiness prompt](../README.md#check-readiness) before
choosing a checkout. The installer leaves Qwen Code and personal guidance
alone. The setup guide, examples and installer remain in the verified
source copy.

## What the installer verifies

Omit `--apply` to preview every mutation. A preview checks prerequisites
and reports planned cleanup of verified leftover staging trees during
install, upgrade or rollback. Unrecognized staging or an incomplete tree
scan stops that operation. Preview and apply check write and search access
on the directories needed for renames and removal, including nested
directories in a tree scheduled for cleanup. Read-only files can still be
removed from writable directories. Removal is not transactional. Concurrent
changes, filesystem restrictions or later I/O errors can leave a partial
tree. Preserve it for inspection and recover from a verified backup.
Status verifies the active tree and labels a present backup unverified.
Use rollback preview to check recovery before relying on it. Installation
copies an explicit set of skill files with a private SHA-256 manifest.
Invoke scripts with `python3 -I -B` to avoid creating bytecode in the tree.
The installer rejects duplicate manifest fields and filenames. Its
manifest checks local consistency. Verify source identity separately.

## Upgrade, rollback and removal

Stop all batches. Back up the installation, existing backup slot,
registration and private configuration. Retain the matching old installer.
Use the verified new source root and set `DEST` to the physical installation.
Check `status` first. Choose **one** operation below. Review its preview,
then repeat that command with `--apply` only after approval.

| Operation | Preview command |
| --- | --- |
| Upgrade | `python3 -I -B install.py upgrade --dest "$DEST"` |
| Restore previous installation | `python3 -I -B install.py rollback --dest "$DEST"` |
| Remove active installation | `python3 -I -B install.py uninstall --dest "$DEST"` |

Upgrade verifies and stages a complete replacement beside the destination.
It saves the previous tree in `.qwen-handoff.backup` with its entry point
renamed to `SKILL.saved`. A second upgrade refuses to overwrite this backup.
After accepting the replacement, archive the backup privately elsewhere
before another upgrade. Rollback consumes the backup. Uninstall preserves
the backup and external configuration.

Renames are separate operations. An interruption can leave a missing
destination, a backup or `.qwen-handoff.staging`. Inspect all three before
proceeding. If promotion fails, automatic recovery restores the entry
point inside the backup before moving the directory back. If recovery
also fails, preview rollback. The backup can contain either `SKILL.saved`
or `SKILL.md`. A failed cleanup can leave staging files behind.
With a verified backup use rollback, including when the live
tree is missing. An incomplete or unfamiliar tree requires manual review.
Do not discard unexpected files. The stable installer writes a version 8 manifest.
The development installer writes version 10 and accepts upgrades from
versions 8, 9 and 10. Verify `SKILL.md`, `references/codex-waiting.md`,
`scripts/accounting.py` and `scripts/native.py` together, even when version numbers are unchanged.
The manifest identifies the file layout independently of the skill version.
Upgrading from version 7 removes the retired retry module. Rollback
restores the verified previous layout.
Keep the root [LICENSE](../LICENSE) next to `install.py`. The installer
verifies its SHA-256 and includes it in the installed directory. This
installer also recognizes the exact previous v1 through v7 layouts. Use the new
installer for maintenance until rollback completes. See the
[profile migration](configuration.md#native-permissions-and-migration)
before starting a worker. All layouts reject changed files,
missing entries and unexpected contents.

After upgrade or rollback, run `python3 -I -B install.py status --dest "$DEST"`,
compare against the corresponding trusted source and recheck discovery.
Restore matching profiles separately if needed. After removal, confirm
`not installed` and remove only the discovery symlink you verified still
points to that destination. Private profiles and batch records remain.

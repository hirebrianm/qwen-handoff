# Installation and maintenance

This is a release candidate. Start with a disposable destination and a
trusted checkout. Review the source before running any installer. Require
Git supporting absolute rev-parse paths and POSIX directory locking.
Use CPython 3.10+ on Linux or 3.13+ on macOS. Python added
[macOS waitid support](https://docs.python.org/3.13/library/os.html#os.waitid)
in 3.13. Check the actual build. It must expose `os.fwalk`, `os.killpg`,
`os.waitid` with `P_PID`, `WNOWAIT`, `WEXITED` and `WNOHANG`, and the
terminal child codes `CLD_EXITED`, `CLD_KILLED` and `CLD_DUMPED`.
Use the same interpreter for installation, [doctor](diagnostics.md)
and launch. The installer does not fetch anything.

## Verify the source

Use a published project tar with an independently trusted SHA-256 digest
or check out a reviewed commit. This example requires `shasum` and `tar`.
A hosting service's automatically generated archive can have different bytes. Run this from the directory
containing the project tar. Set `EXPECTED_SHA256` to the trusted digest
before running the block. It uses a new directory. Run in a fresh shell with error handling enabled.

```sh
set -eu
archive=qwen-handoff-0.1.0-rc.6.tar
printf '%s  %s\n' "${EXPECTED_SHA256:?Set the approved digest}" "$archive" | shasum -a 256 -c -
target=$(mktemp -d)
tar -xf "$archive" -C "$target"
cd "$target/qwen-handoff-0.1.0-rc.6"
python3 -I -B install.py --version
```

The expected version is `0.1.0-rc.6`. Run the installer from this directory.
See [release review](release.md) for reproducing the archive from Git.

## Install privately

Run `make build` in the development checkout to verify payload paths
and version consistency without installing. The runtime and installer
use only Python's standard library. Install system timezone data for
named-zone deadline calculations. Ruff, mypy, PyMarkdown and coverage
stay in the separate development environment. No Go tools are required.

Choose a real, existing private parent directory owned by your account.
Use the exact leaf `qwen-handoff` and an absolute path without symlinks.
The destination and source skill tree must be disjoint. The installer
checks directory identities in both directions, including case and
Unicode aliases on filesystems that treat them as the same name.
A private managed parent with one discovery link works well. Never point
this tool at an existing unmanaged operational skill. Existing installations
are not adopted. Use a separate disposable location first.

```sh
DEST=/absolute/private/directory/qwen-handoff
python3 -I -B install.py --version
python3 -I -B install.py install --dest "$DEST"
python3 -I -B install.py install --dest "$DEST" --apply
python3 -I -B install.py status --dest "$DEST"
```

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
The installer rejects duplicate fields, including repeated file names,
before acting on a manifest. The manifest checks local consistency. It cannot establish provenance. The operator must trust
the source, parent directory, same-user processes and installed copy.

## Upgrade, rollback and removal

Stop all batches and keep independent backups before maintenance. Preview
each relevant operation, then repeat it with `--apply` only after approval.

```sh
python3 -I -B install.py upgrade --dest "$DEST"
python3 -I -B install.py rollback --dest "$DEST"
python3 -I -B install.py uninstall --dest "$DEST"
```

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
Do not discard unexpected files. New installations write a version 8 manifest.
Upgrading from version 7 removes the retired retry module. Rollback
restores the verified previous layout.
Keep the root [LICENSE](../LICENSE) next to `install.py`. The installer
verifies its SHA-256 and includes it in the installed directory. This
installer recognizes the exact previous v1 through v7 layouts. Use the new
installer for maintenance until rollback completes. See the
[profile migration](configuration.md#native-permissions-and-migration)
before starting a worker. All layouts reject changed files,
missing entries and unexpected contents.

### From RC5 to RC6

1. Stop workers. Back up the managed tree, registration, any existing
   backup slot and private configuration. Keep RC5's matching installer.
   Check `status` against the physical destination. If a verified older
   backup occupies the slot, preserve it outside discovery before upgrading.
2. From the verified RC6 archive, preview the upgrade and check the paths.
   After approval, apply it and verify the 14-file installation.

   ```sh
   python3 -I -B install.py upgrade --dest "$DEST"
   python3 -I -B install.py upgrade --dest "$DEST" --apply
   python3 -I -B install.py status --dest "$DEST"
   ```

3. Keep one registration. Start a fresh Codex conversation, confirm
   the version and review the [client and profile changes](configuration.md#native-permissions-and-migration).
   Retired private routes require explicit migration. Do not drop their
   settings until the operator has verified the intended native account,
   endpoint, hooks and permissions. Rehearse first in a disposable home.
4. To return to RC5, stop workers. Preview `rollback` using RC6's installer,
   then repeat with `--apply` and verify `status`. Restore the matching
   private profile copies if you changed them. Restart discovery.

## Private installation and discovery

If a shared discovery directory is unsuitable for managed installs,
keep a private managed parent elsewhere and use one symlink to the
installed leaf. Give the installer the physical path on every operation.
See the [registration example](tutorial.md#4-verify-discovery). Never
register a working tree or a rollback copy. After uninstall confirm the
link target before removing only that symlink. Keep private configuration
and recovery evidence separate.

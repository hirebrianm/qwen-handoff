# Installation and maintenance

**First time?** [Install in Codex](#guided-installation-with-codex) ·
[Check another assistant](supervisors.md#before-installing) · [Manual setup](#manual-prerequisites)

**Already installed?** [Upgrade](prompts.md#upgrade-with-approval) · [Repair](prompts.md#repair-an-installation) ·
[Roll back](prompts.md#roll-back-handoff) · [Uninstall](prompts.md#uninstall-handoff)

**Privacy before first use.** This development version can check public
GitHub release metadata weekly by default. GitHub sees your IP address.
[Disable automatic checks in chat](prompts.md#automatic-checks)
before your first development session if preferred. Installer commands,
previews and discovery never initiate a release check.

## Guided installation with Codex

Ask Codex to check the [prerequisites](#manual-prerequisites) and guide
you through the [latest stable release](https://github.com/hirebrianm/qwen-handoff/releases/latest). If you also need
Qwen Code or a model, [start with guided setup](getting-started.md#guided-setup).

```text
Help me install the latest stable Qwen Handoff for Codex.
https://github.com/hirebrianm/qwen-handoff/releases/latest

Ask before local access, commands or staging files.
Check prerequisites, existing installs, registrations and
workers. Stop if busy, unsure or already installed.

Verify publisher, stable tag, commit, VERSION and available
integrity evidence. Stop on any mismatch. Use that release's
installation guide and installer. Never install from main.

Preview the install. Explain the path, registration, who
can see it and how to opt out of any update checks.
Wait for my approval.

Recheck idle status. Install privately. Verify status and
files against source. Create and check only the approved
registration. Keep the source. Give me the paths, version
and next steps for a fresh chat.

Keep Qwen Code, permissions, profiles, settings, projects
and backups intact. No workers, upgrades or publication.
```

**What success looks like.** The installed files match the reviewed source.
[Save the setup details](#keep-for-your-next-conversation) and open a
fresh chat to [check discovery](prompts.md#read-only-readiness).
[Installation stopped?](prompts.md#repair-an-installation)

## Manual prerequisites

Experimental evaluations use the same installer in isolation.
In a terminal, use a trusted shell, an assistant with local skill and command access,
Git supporting absolute rev-parse paths and a filesystem with POSIX directory locking.
Use CPython 3.10+ on Linux or 3.13+ on macOS. Python added
[macOS waitid support](https://docs.python.org/3.13/library/os.html#os.waitid)
in 3.13. Check the actual build. It must expose `os.fwalk`, `os.killpg`,
`os.waitid` with `P_PID`, `WNOWAIT`, `WEXITED` and `WNOHANG`, and the
terminal child codes `CLD_EXITED`, `CLD_KILLED` and `CLD_DUMPED`.
Use the same interpreter for installation, [Doctor](diagnostics.md#project-preflight)
and launch. The installer does not fetch anything. Named time zones
require system IANA time zone data. The commands below use `python3`
for the chosen interpreter.

## Verify the source

Open the [latest published release](https://github.com/hirebrianm/qwen-handoff/releases/latest).
Check the publisher, stable tag and release notes. Follow the tag's commit
link and copy the full commit ID. Compare with trusted release information
and verify any published signature with a trusted key. Stop on a mismatch,
a prerelease or a missing stable release. The latest link moves over time.
Record the tag and commit you reviewed for future maintenance.

In a fresh terminal, paste this block and enter the two reviewed values
when prompted. It fetches just that tag into a new private directory.
Stop on any failure. Follow the selected release for installer commands.
For experimental discovery, review [version limits](supervisors.md#prepare-a-disposable-evaluation)
and skip Codex registration.

```sh
set -eu
umask 077
{
  printf 'Stable tag (vX.Y.Z): '
  read -r TAG
  printf 'Full release commit ID: '
  read -r REVIEWED_COMMIT
  printf '%s\n' "$TAG" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+$' || exit 1
  source_dir=$(mktemp -d "$HOME/handoff-source.XXXXXXXX")
  cd "$source_dir"
  git init -q
  git remote add origin https://github.com/hirebrianm/qwen-handoff.git
  git fetch --no-tags origin "refs/tags/$TAG"
  test "$(git rev-parse 'FETCH_HEAD^{commit}')" = "$REVIEWED_COMMIT"
  git checkout -q --detach "$REVIEWED_COMMIT"
  test "v$(cat skill/VERSION)" = "$TAG"
  pwd -P
}
```

Alternatively, if the publisher supplies the project tar and you have
a trusted digest for those exact bytes, set `EXPECTED_SHA256` and use
this block **instead** from the download directory. Set `TAG` to the
reviewed stable tag including its leading `v`. Automatically generated
archives can have different names, prefixes and digests.

```sh
set -eu
umask 077
version="${TAG#v}"
archive="qwen-handoff-$version.tar"
printf '%s  %s\n' "${EXPECTED_SHA256:?Set the approved digest}" "$archive" | shasum -a 256 -c -
target=$(mktemp -d)
tar -xf "$archive" -C "$target"
cd "$target/qwen-handoff-$version"
test "$(cat skill/VERSION)" = "$version"
```

Review the source before running it. Keep a verified copy including
`install.py`, `LICENSE` and `skill/` for maintenance. Store it outside
temporary directories. The installer does not install itself. See [archive reproduction](release.md#reproducible-source-archive).

## Install privately

Check the assistant for existing registrations and locate any physical installation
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

Expect the reviewed version and the intended new path. Then install,
check for `installed` and `verified` with that version, and expect no
differences from the clean source.

```sh
python3 -I -B install.py install --dest "$DEST" --apply
python3 -I -B install.py status --dest "$DEST"
diff -r -x .qwen-handoff.json -x LICENSE skill "$DEST"
cmp LICENSE "$DEST/LICENSE"
```

## Private installation and discovery

Keep one physical installation and one effective registration per authorized
supervisor. For [experimental assistants](supervisors.md#prepare-a-disposable-evaluation),
return to the selected assistant's registration steps now. The installer
never changes registrations or client settings.

### Codex registration

Check all Codex skill locations, including existing `~/.codex/skills`
entries. Skip linking if already discoverable.

The [Codex user skills directory](https://developers.openai.com/codex/skills/)
below is shared. [Qwen Code](https://qwenlm.github.io/qwen-code-docs/en/users/features/skills/)
also scans `~/.agents/skills/` and project `.agents/skills/`. This can expose
supervisor instructions to the worker. Check visibility and name collisions
before using a shared path. Only link the installed leaf in a trusted directory
if that exposure is acceptable. Discovery grants no delegation authority.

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
[verify discovery](prompts.md#read-only-readiness). Confirm one enabled
skill resolving to the installed `SKILL.md` and check its sibling `VERSION`.
A file comparison alone cannot establish discovery. Keep source and backup
trees outside discovery. No inference is needed.

## Keep for your next conversation

Keep a private note of the verified source directory, installed directory,
release, registration, absolute Python and Qwen Code launcher paths, provider
and exact model ID if known. Include unresolved checks. Never include keys
or settings contents. Share only approved details with the next session.
A new conversation may have no previous context or authority.

Request a [read-only readiness check](prompts.md#read-only-readiness)
before the [disposable trial](tutorial.md#short-compatibility-trial).
The examples and installer remain in the source copy.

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

## Keeping Qwen Handoff up to date

**Unreleased.** Older installations, including the published v0.1.1, need the
[existing upgrade procedure](#upgrade-rollback-and-removal) once a
release includes this feature. Check your verified source and installed
files for `scripts/updates.py`. The version alone cannot tell you.

When preparing a new authorized development session, your assistant
can check GitHub once every seven days by default. It quietly skips
unavailable checks. There's no background service. A new stable version
gets one short notice with release notes. No files are installed.

- **Check now.** [Ask in chat](prompts.md#check-or-upgrade-handoff) or use the
  [terminal command](cli.md#release-checks). No project or Qwen Code needed.
- **Prefer no automatic requests?** [Opt out](configuration.md#automatic-release-checks).
  You can also use [GitHub notifications](https://docs.github.com/en/subscriptions-and-notifications/get-started/configuring-notifications)
  on the [repository](https://github.com/hirebrianm/qwen-handoff).
  Under **Watch → Custom**, select only **Releases**.
- **Ready to upgrade?** Use the [upgrade review prompt](prompts.md#upgrade-with-approval)
  or the manual procedure below. Review the changes before applying.

Verify a stable installation against trusted tagged source. Compare a
private build to its recorded development revision. If neither is known,
treat its origin as unknown. Two builds can share `VERSION` and differ in
behavior. A newer number alone cannot justify replacing development work.
Consider opting out on development machines.

## Upgrade, rollback and removal

**Choose one task in chat.** [Upgrade](prompts.md#upgrade-with-approval) ·
[Roll back](prompts.md#roll-back-handoff) · [Uninstall](prompts.md#uninstall-handoff)

Use the following commands only if you are handling the work yourself.

Stop all batches across hosts. Back up the installation, existing backup slot,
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
Do not discard unexpected files.

After upgrade or rollback, run `python3 -I -B install.py status --dest "$DEST"`,
compare against the corresponding trusted source and recheck discovery.
After removal, confirm `not installed` and remove only the registration
verified to point to that destination. Private profiles
and batch records remain.

**Development installer.** Layout 11 adds `scripts/updates.py` and
recognizes layouts 1–10. Use the newer installer for rollback from 11.
Restore [compatible user settings](configuration.md#automatic-release-checks)
separately before using an older profile reader. Private notice history
survives upgrades, rollback and removal.

### Upgrading from v0.1.0

Use the **v0.1.1 installer** for both upgrade and rollback. It recognizes
the 14-file v0.1.0 manifest (layout 8) and writes layout 10, adding
`scripts/accounting.py` and `scripts/native.py`. The old installer cannot
verify the new layout. Layout numbers are independent of release versions.
The new installer also recognizes layouts 1–7 and 9. Upgrading from layout 7
removes the retired retry module. Rollback restores the previous inventory.

Keep the root [LICENSE](../LICENSE) next to `install.py`. The installer
verifies its SHA-256 and includes it in the installed directory. All
layouts reject changed files, missing entries and unexpected contents.

Existing version 2 profiles need no changes. Before delegating, check
[client compatibility](qwen-code.md) including `--append-system-prompt`
and review [native measurements](cli.md#native-measurements).
[Adaptive reasoning](configuration.md#optional-reasoning-effort) is optional.
Older runners reject its profile field. Restore matching profiles separately
on rollback. For older profiles see [migration](configuration.md#native-permissions-and-migration).

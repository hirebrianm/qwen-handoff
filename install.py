#!/usr/bin/env python3
"""Isolated installer for the qwen-handoff skill tree: preview by default,
mutations only with --apply, an explicit runtime file list, an owner-only
sha256 manifest, staged writes serialized on the destination parent, a
private sibling backup and verified rollback."""

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import shutil
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "skill"
PRODUCT = "qwen-handoff"
MANIFEST, BACKUP = ".qwen-handoff.json", ".qwen-handoff.backup"
STAGING, VERSION_FILE = ".qwen-handoff.staging", "VERSION"
DIR_MODE, FILE_MODE, MAX_SIZE = 0o700, 0o600, 8 * 1024 * 1024
LICENSE_SHA256 = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
FILES_V3 = (
    "SKILL.md",
    "VERSION",
    "agents/openai.yaml",
    "references/codex-waiting.md",
    "scripts/assess.py",
    "scripts/budget.py",
    "scripts/checkout.py",
    "scripts/config.py",
    "scripts/doctor.py",
    "scripts/receipts.py",
    "scripts/retry_guard.py",
    "scripts/run.py",
    "scripts/runtime.py",
    "scripts/scoped_search.py",
    "scripts/validation.py",
    "scripts/workspace.py",
)
# Historical names are recognized only for exact upgrade and rollback manifests.
FILES_V1 = (*FILES_V3, "references/go.md")
FILES_V4 = (*FILES_V3, "LICENSE")
FILES_V5 = (*FILES_V4, "scripts/edits.py")
FILES_V6 = tuple(name for name in FILES_V4 if name != "scripts/scoped_search.py") + ("scripts/qa.py",)
FILES_V7 = tuple(name for name in FILES_V6 if name not in {"scripts/qa.py", "scripts/receipts.py"})
FILES_V8 = tuple(name for name in FILES_V7 if name != "scripts/retry_guard.py")
FILES_V9 = (*FILES_V8, "scripts/accounting.py")
FILES_V10 = (*FILES_V9, "scripts/native.py")
FILES = (*FILES_V10, "scripts/updates.py")
LAYOUTS = {
    1: FILES_V1,
    2: (*FILES_V1, "scripts/go_compat.py"),
    3: FILES_V3,
    4: FILES_V4,
    5: FILES_V5,
    6: FILES_V6,
    7: FILES_V7,
    8: FILES_V8,
    9: FILES_V9,
    10: FILES_V10,
    11: FILES,
}


def refuse(message):
    print(f"refused: {message}", file=sys.stderr)
    raise SystemExit(1)


def digest(path):
    if path.lstat().st_size > MAX_SIZE:
        refuse(f"file exceeds size limit: {path}")
    with path.open("rb") as handle:
        data = handle.read(MAX_SIZE + 1)
    if len(data) > MAX_SIZE:
        refuse(f"file exceeds size limit: {path}")
    return hashlib.sha256(data).hexdigest()


def source_file(name):
    """The single canonical license lives next to the installer."""
    return SOURCE.parent / name if name == "LICENSE" else SOURCE / name


def check_source():
    if SOURCE.is_symlink() or not SOURCE.is_dir():
        refuse(f"source tree missing or unsafe: {SOURCE}")
    hashes = {}
    for name in FILES:
        path = source_file(name)
        if path.parent.is_symlink():
            refuse(f"symlinked source directory refused: {path.parent}")
        try:
            info = path.lstat()
        except OSError:
            refuse(f"missing source file: {name}")
        if not stat.S_ISREG(info.st_mode):
            refuse(f"unsafe source file (not regular): {name}")
        if info.st_uid != os.geteuid() or info.st_nlink != 1:
            refuse(f"source file must be owned and single-link: {name}")
        if info.st_size > MAX_SIZE:
            refuse(f"file exceeds size limit: {path}")
        hashes[name] = digest(path)
    if hashes["LICENSE"] != LICENSE_SHA256:
        refuse("unexpected Apache License 2.0 text")
    return hashes


def contains(root, path):
    """Compare existing directory identities too, including case and Unicode aliases."""
    if path.is_relative_to(root):
        return True
    try:
        target = root.stat()
    except FileNotFoundError:
        return False
    for part in (path, *path.parents):
        try:
            if os.path.samestat(part.stat(), target):
                return True
        except FileNotFoundError:
            continue
    return False


def check_dest(raw):
    """Validate raw --dest text and return the normalized absolute Path.

    '..' is rejected before normalization so traversal cannot hide inside
    the argument, and only the exact product basename is accepted.
    """
    dest = Path(raw)
    if not dest.is_absolute():
        refuse("--dest must be an absolute path")
    if ".." in dest.parts:
        refuse(f"parent traversal in destination refused: {raw}")
    dest = Path(os.path.normpath(raw))
    if dest.name != PRODUCT:
        refuse(f"arbitrary destination basename refused: {dest.name!r}")
    for part in [*reversed(dest.parents), dest]:
        if part.is_symlink():
            refuse(f"symlink component refused: {part}")
    parent = dest.parent
    try:
        info = parent.lstat()
    except OSError:
        refuse(f"parent directory missing: {parent}")
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid():
        refuse(f"parent must be an owned directory: {parent}")
    if info.st_mode & 0o077 or not os.access(parent, os.W_OK | os.X_OK):
        refuse(f"parent directory must be private (owner-only, writable): {parent}")
    if contains(SOURCE, dest) or contains(dest, SOURCE):
        refuse("destination overlaps the source tree")
    return dest


@contextlib.contextmanager
def dest_lock(parent):
    """Serialize installer operations with a lock on the parent directory."""
    fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            refuse(f"destination parent is busy: {parent}")
        yield
    finally:
        os.close(fd)


def load_manifest(root):
    def unique(pairs):
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("duplicate manifest field")
        return fields

    path = root / MANIFEST
    try:
        info = path.lstat()
    except OSError:
        return None
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_mode & 0o077
        or info.st_nlink != 1
        or info.st_size > MAX_SIZE
        or info.st_uid != os.geteuid()
    ):
        refuse(f"manifest must be an owner-only regular file: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    except (OSError, ValueError, RecursionError):
        refuse(f"unreadable manifest: {path}")
    if not isinstance(data, dict):
        refuse(f"unrecognized manifest: {path}")
    # bool is a subclass of int, so True == 1 must be rejected explicitly.
    version_field = data.get("version")
    if (
        isinstance(version_field, bool)
        or not isinstance(version_field, int)
        or version_field not in LAYOUTS
        or data.get("product") != PRODUCT
    ):
        refuse(f"unrecognized manifest: {path}")
    files, version = data.get("files"), data.get("skill_version")
    if not isinstance(files, dict) or not files or not isinstance(version, str) or not version:
        refuse(f"unrecognized manifest fields: {path}")
    if set(files) != set(LAYOUTS[version_field]):
        refuse(f"manifest file list does not match the known tree: {path}")
    for sha in files.values():
        if not isinstance(sha, str) or len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            refuse(f"malformed hash in manifest: {path}")
    if version_field >= 4 and files["LICENSE"] != LICENSE_SHA256:
        refuse("unexpected license hash in manifest")
    return data


def scan_failure(error):
    raise error


def require_directory_change(path):
    if not os.access(path, os.W_OK | os.X_OK):
        refuse(f"directory must be writable and searchable to change entries: {path}")


def verify_tree(root, *, saved=False, removing=False):
    if root.is_symlink() or not root.is_dir():
        refuse(f"not a recognized {PRODUCT} tree: {root}")
    manifest = load_manifest(root)
    if manifest is None:
        refuse(f"not a recognized {PRODUCT} tree: {root}")
    files = manifest["files"]
    expected = {str(Path(n).parent) for n in files} - {"."}
    found = set()
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False, onerror=scan_failure):
        base = Path(dirpath)
        rel = base.relative_to(root).as_posix()
        info = base.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.geteuid():
            refuse(f"tree directories must be owned and owner-only: {rel}")
        if removing:
            require_directory_change(base)
        for name in dirnames + filenames:
            if (base / name).is_symlink():
                refuse(f"symlink in tree refused: {(base / name).relative_to(root)}")
        for name in dirnames:
            directory = (base / name).relative_to(root).as_posix()
            if directory not in expected:
                refuse(f"unexpected directory in tree: {directory}")
        for name in filenames:
            path = base / name
            rel = path.relative_to(root).as_posix()
            if base == root and name == MANIFEST:
                continue
            if saved and rel == "SKILL.saved":
                rel = "SKILL.md"
            elif saved and rel == "SKILL.md":
                refuse("unexpected active SKILL.md in backup")
            if rel not in files:
                refuse(f"unexpected file in tree: {rel}")
            info = path.lstat()
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_mode & 0o077
                or info.st_nlink != 1
                or info.st_uid != os.geteuid()
            ):
                refuse(f"tree files must be owned, regular and owner-only: {rel}")
            if digest(path) != files[rel]:
                refuse(f"tampered file: {rel}")
            found.add(rel)
    if found != set(files):
        refuse("tree does not match the manifest")
    if manifest["skill_version"] != (root / VERSION_FILE).read_text().strip():
        refuse("manifest version mismatch")
    return manifest


def write_tree(root, hashes):
    for name in FILES:
        target = root / name
        target.parent.mkdir(parents=True, mode=DIR_MODE, exist_ok=True)
        shutil.copyfile(source_file(name), target)
        os.chmod(target, FILE_MODE)
    skill_version = (SOURCE / VERSION_FILE).read_text().strip()
    if not skill_version:
        refuse(f"source VERSION is empty: {SOURCE / VERSION_FILE}")
    payload = {"version": 11, "product": PRODUCT, "skill_version": skill_version, "files": hashes}
    handle = os.open(root / MANIFEST, os.O_WRONLY | os.O_CREAT | os.O_EXCL, FILE_MODE)
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        json.dump(payload, stream, indent=1, sort_keys=True)
        stream.write("\n")


def purge(root, *, apply):
    """Check all containing directories before the first unlink, including on preview."""
    require_directory_change(root.parent)
    manifest = verify_tree(root, removing=True)
    if not apply:
        return
    for name in manifest["files"]:
        os.unlink(root / name)
    os.unlink(root / MANIFEST)
    for name in ("scripts", "references", "agents"):
        if (root / name).is_dir():
            os.rmdir(root / name)
    os.rmdir(root)


def discard(root):
    """Best-effort removal of the staging names this invocation created."""
    if root.is_symlink() or not root.is_dir():
        return
    for name in (*FILES, MANIFEST):
        path = root / name
        with contextlib.suppress(OSError):
            if not path.parent.is_symlink() and not path.is_symlink() and path.is_file():
                path.unlink()
    for name in ("scripts", "references", "agents"):
        with contextlib.suppress(OSError):
            (root / name).rmdir()
    try:
        root.rmdir()
    except OSError:
        print(f"warning: inspect leftover staging tree {root}", file=sys.stderr)


def backup_state(backup):
    if backup.is_symlink() or not backup.exists():
        refuse(f"no backup to roll back: {backup}")
    if not backup.is_dir():
        refuse(f"backup is not a directory: {backup}")
    if (backup / "SKILL.md").exists() and (backup / "SKILL.saved").exists():
        refuse(f"both SKILL.md and SKILL.saved present: {backup}")
    return backup


def clear_stage(stage, apply):
    """Drop a leftover staging tree once it is a recognized install."""
    if not stage.exists() and not stage.is_symlink():
        return
    if stage.is_symlink() or not stage.is_dir():
        refuse(f"staging path is not a directory: {stage}")
    purge(stage, apply=apply)
    if not apply:
        print(f"would remove verified leftover staging tree {stage}")


def do_install(dest, apply):
    if dest.exists() or dest.is_symlink():
        refuse(f"destination already exists: {dest} (use upgrade)")
    hashes = check_source()
    stage = dest.parent / STAGING
    clear_stage(stage, apply)
    if not apply:
        print(f"would install {len(FILES)} files into {dest}")
        return
    stage.mkdir(mode=DIR_MODE)
    try:
        write_tree(stage, hashes)
        verify_tree(stage)
        os.rename(stage, dest)
    except (OSError, SystemExit):
        discard(stage)
        refuse(f"install failed: {dest}")
    print(f"installed {len(FILES)} files into {dest}")


def restore_backup(backup, dest, renamed_saved):
    # Keep the backup in its known slot until the entry point is usable.
    saved, entry = backup / "SKILL.saved", backup / "SKILL.md"
    if renamed_saved:
        os.rename(saved, entry)
    try:
        os.rename(backup, dest)
    except OSError:
        if renamed_saved:
            os.rename(entry, saved)
        raise


def do_upgrade(dest, apply):
    if not dest.is_dir() or dest.is_symlink():
        refuse(f"no installation to upgrade: {dest}")
    verify_tree(dest)
    require_directory_change(dest)  # Rename the old entry point after moving the tree.
    hashes = check_source()
    backup, stage = dest.parent / BACKUP, dest.parent / STAGING
    if backup.exists() or backup.is_symlink():
        refuse(f"refusing to clobber existing backup: {backup}")
    clear_stage(stage, apply)
    if not apply:
        print(f"would stage a verified upgrade of {dest} and keep {backup}")
        return
    stage.mkdir(mode=DIR_MODE)
    try:
        write_tree(stage, hashes)
        verify_tree(stage)
    except (OSError, SystemExit):
        discard(stage)
        refuse(f"staged upgrade failed; previous state untouched: {stage}")
    moved = hidden = False
    try:
        os.rename(dest, backup)
        moved = True
        os.rename(backup / "SKILL.md", backup / "SKILL.saved")
        hidden = True
        os.rename(stage, dest)
    except OSError:
        try:
            if moved and os.path.lexists(dest):
                refuse(f"upgrade recovery stopped. Inspect both {dest} and {backup}")
            if moved:
                restore_backup(backup, dest, hidden)
        except OSError:
            refuse(f"upgrade recovery incomplete. Inspect {backup} and preview rollback")
        discard(stage)
        refuse("upgrade failed; previous state restored")
    print(f"upgraded {dest}; previous version kept at {backup}")


def do_rollback(dest, apply):
    backup = backup_state(dest.parent / BACKUP)
    stage = dest.parent / STAGING
    if dest.exists() or dest.is_symlink():
        if not dest.is_dir() or dest.is_symlink():
            refuse(f"existing destination is not a directory: {dest}")
        # The replaced installation will be purged after the swap.
        verify_tree(dest, removing=True)
    saved = backup / "SKILL.saved"
    renamed_saved = saved.exists()
    try:
        verify_tree(backup, saved=renamed_saved)
    except (OSError, SystemExit):
        refuse(f"rollback failed; backup failed verification: {backup}")
    if renamed_saved:
        require_directory_change(backup)
    clear_stage(stage, apply)
    if not apply:
        if dest.exists():
            print(f"would remove the replaced installation after restoring {backup}")
        print(f"would restore {backup} to {dest}")
        return
    if dest.exists():
        os.rename(dest, stage)
    try:
        restore_backup(backup, dest, renamed_saved)
    except OSError:
        if stage.exists() and not dest.exists():
            os.rename(stage, dest)
        refuse(f"rollback failed; previous state kept: {backup}")
    if stage.exists():
        try:
            purge(stage, apply=True)
        except (OSError, SystemExit):
            print(f"warning: stale tree remains: {stage}", file=sys.stderr)
    print(f"rolled back {dest} from {backup}")


def do_uninstall(dest, apply):
    if not dest.exists():
        refuse(f"nothing to uninstall: {dest}")
    purge(dest, apply=apply)
    if not apply:
        print(f"would remove the verified installation at {dest}")
        return
    print(f"uninstalled {dest}")


def do_status(dest):
    if dest.exists() or dest.is_symlink():
        try:
            manifest = verify_tree(dest)
        except (SystemExit, OSError):
            print(f"unrecognized or tampered tree: {dest}")
            return 1
        state = f"installed {manifest['skill_version']} verified ({len(manifest['files'])} files)"
    else:
        state = "not installed"
    backup = dest.parent / BACKUP
    print(f"{dest}: {state}; backup: {'present, unverified' if os.path.lexists(backup) else 'none'}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Preview or apply isolated qwen-handoff installs.", prog="install.py", allow_abbrev=False
    )
    parser.add_argument(
        "command", nargs="?", choices=("install", "upgrade", "rollback", "uninstall", "status")
    )
    parser.add_argument("--dest", help="absolute installation directory")
    parser.add_argument("--apply", action="store_true", help="perform the mutation instead of previewing")
    parser.add_argument("--version", action="store_true", help="print the skill version and exit")
    args = parser.parse_args(argv)
    if sys.version_info < (3, 10):  # noqa: UP036 - explicit installation floor
        refuse("Python 3.10 or newer required")
    if args.version:
        try:
            print((SOURCE / VERSION_FILE).read_text(encoding="utf-8").strip())
        except OSError as error:
            refuse(f"cannot read version: {error}")
        return 0
    if not args.command:
        parser.error("a command is required")
    if args.command in ("install", "upgrade"):
        if not shutil.which("git"):
            refuse("missing prerequisite on PATH: git")
        required = (
            "waitid",
            "P_PID",
            "WNOWAIT",
            "WEXITED",
            "WNOHANG",
            "CLD_EXITED",
            "CLD_KILLED",
            "CLD_DUMPED",
            "killpg",
            "fwalk",
        )
        for key in required:
            if not hasattr(os, key):
                refuse(f"missing os.{key} in this Python build. Use Python 3.10+ on Linux or 3.13+ on macOS")
    if not args.dest:
        parser.error("--dest is required")
    try:
        dest = check_dest(args.dest)
        if args.command == "status":
            return do_status(dest)
        with dest_lock(dest.parent):
            {
                "install": do_install,
                "upgrade": do_upgrade,
                "rollback": do_rollback,
                "uninstall": do_uninstall,
            }[args.command](dest, args.apply)
    except OSError as error:
        refuse(f"operation failed: {error}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

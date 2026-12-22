"""Bounded, deterministic filesystem snapshots for validation receipts.

``snapshot(root)`` maps relative POSIX paths to sha256 identifiers over entry
type, permission mode and content: regular files contribute their bytes,
symlinks their target spelling and directories their mode. The walk never
follows symlinks and refuses special files. It sees existing edits, dotfiles
and ignored or untracked files alike, skips ``.git`` entries, ``__pycache__``
directories and the legacy root ``.qwen/work`` tree (no other ``.qwen``
exemption), and fails closed with ValueError on walk errors, changing files
or budget overruns (entry count, total bytes, wall time). ``digest`` hashes
a snapshot, ``changes`` compares two snapshots and ``protected`` filters the
validation-infrastructure subset used by receipts and out-of-scope reports;
comparing protected views with ``changes`` tracks protected-file additions
and deletions.
"""

import hashlib
import json
import os
import re
import stat
import time
import unicodedata
from pathlib import Path

MAX_ENTRIES = 50000
MAX_TOTAL_BYTES = 256 * 1024 * 1024
MAX_SECONDS = 15.0

PROTECTED_NAMES = ("Makefile", "GNUmakefile", "makefile", ".gitmodules")
PROTECTED_SUFFIXES = (".mk", ".mak", ".lock")
PROTECTED_ROOT = (
    "pyproject.toml",
    "go.mod",
    "go.sum",
    "package.json",
    ".qwen/settings.json",
    "install.py",
    "tests/offline.py",
    ".pymarkdown.json",
    ".ruff.toml",
    "ruff.toml",
    ".mypy.ini",
    "mypy.ini",
    ".coveragerc",
    "setup.cfg",
    "tox.ini",
    "package-lock.json",
    "pnpm-lock.yaml",
    "requirements.txt",
    "Dockerfile.qa",
    "Dockerfile.qa.dockerignore",
    ".gitlab-ci.yml",
    ".gitlab/qa-builder.yml",
    ".github/workflows/qa.yml",
)


def make_inputs(root):
    """Follow only literal relative includes. Protect missing optional inputs too."""
    todo = ["Makefile", "GNUmakefile", "makefile"]
    seen: set[str] = set()
    remaining = 2**20
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        if len(seen) > 512:
            raise ValueError("too many Make inputs, inspect first")
        path = Path(root) / name
        if path.resolve() != path or path.is_symlink():
            raise ValueError("linked Make input requires inspection")
        if not path.exists():
            continue
        if not path.is_file() or path.stat().st_size > remaining:
            raise ValueError("unsafe or oversized Make input")
        text = path.read_bytes()
        remaining -= len(text)
        for line in text.decode(errors="replace").splitlines():
            if match := re.match(r"^ *(?:-?include|sinclude)\s+(.+)", line):
                for entry in match[1].partition("#")[0].split():
                    if (
                        not re.fullmatch(r"(?:\./)?[\w./+-]+", entry)
                        or entry.startswith("/")
                        or ".." in Path(entry).parts
                    ):
                        raise ValueError("dynamic or external Make include requires inspection")
                    todo.append(str(Path(entry)))
    return sorted(seen)


def _ident(kind, mode, data):
    return hashlib.sha256(f"{kind}:{mode:o}\n".encode() + data).hexdigest()


def digest(state):
    """Stable hex digest of a snapshot mapping using sorted JSON."""
    payload = json.dumps(state, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def changes(before, after):
    """Sorted relative paths added, deleted or altered between snapshots."""
    return sorted(path for path in set(before) | set(after) if before.get(path) != after.get(path))


def protected(state, extra=()):
    """Return the validation-infrastructure subset of a snapshot mapping.

    Covers Makefile, GNUmakefile, makefile, ``*.mk`` and ``*.mak`` at any
    depth, ``.gitmodules``, the root ``pyproject.toml``, ``go.mod``,
    ``go.sum``, ``package.json`` and ``.qwen/settings.json``, plus the exact
    additional relative paths given in ``extra``.
    """

    # Freeze all spelling variants conservatively, without widening edit scope.
    def key(name):
        return unicodedata.normalize("NFC", name).casefold()

    exact = {key(name) for name in (*extra, *PROTECTED_ROOT)}
    names = {key(name) for name in PROTECTED_NAMES}
    result = {}
    for rel, ident in state.items():
        normalized = key(rel)
        if (
            normalized in exact
            or normalized == "tools"
            or normalized.startswith("tools/")
            or os.path.basename(normalized) in names
            or normalized.endswith(PROTECTED_SUFFIXES)
        ):
            result[rel] = ident
    return result


def _walk_error(error):
    raise error


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mode, info.st_mtime_ns, info.st_ctime_ns)


def snapshot(root):
    """Return ``{relative POSIX path: sha256 identifier}`` for a checkout.

    Never follows symlinks and refuses special files; fails closed with
    ValueError on errors, changing files or budget overruns.
    """
    top = os.fspath(root)
    try:
        root_info = os.lstat(top)
    except OSError as exc:
        raise ValueError(f"snapshot root cannot be inspected: {exc}") from None
    if stat.S_ISLNK(root_info.st_mode) or not stat.S_ISDIR(root_info.st_mode):
        raise ValueError(f"snapshot root must be a real directory: {top}")
    state = {}
    total = 0
    count = 0
    deadline = time.monotonic() + MAX_SECONDS
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        for dirpath, dirnames, filenames, fd in os.fwalk(
            top, topdown=True, follow_symlinks=False, onerror=_walk_error
        ):
            if time.monotonic() > deadline:
                raise ValueError(f"snapshot exceeded {MAX_SECONDS:g}s deadline")
            base = os.path.relpath(dirpath, top).replace(os.sep, "/")
            keep = []
            for name in dirnames:
                rel = name if base == "." else f"{base}/{name}"
                if name in (".git", "__pycache__") or rel == ".qwen/work":
                    continue
                info = os.lstat(name, dir_fd=fd)
                count += 1
                if count > MAX_ENTRIES:
                    raise ValueError(f"snapshot exceeded {MAX_ENTRIES} entries")
                if stat.S_ISLNK(info.st_mode):
                    target = os.readlink(name, dir_fd=fd)
                    state[rel] = _ident("symlink", info.st_mode & 0o7777, os.fsencode(target))
                else:
                    state[rel] = _ident("dir", info.st_mode & 0o7777, b"")
                keep.append(name)
            dirnames[:] = keep
            for name in filenames:
                if name == ".git":
                    continue
                if time.monotonic() > deadline:
                    raise ValueError(f"snapshot exceeded {MAX_SECONDS:g}s deadline")
                rel = name if base == "." else f"{base}/{name}"
                info = os.lstat(name, dir_fd=fd)
                count += 1
                if count > MAX_ENTRIES:
                    raise ValueError(f"snapshot exceeded {MAX_ENTRIES} entries")
                mode = info.st_mode & 0o7777
                if stat.S_ISLNK(info.st_mode):
                    target = os.readlink(name, dir_fd=fd)
                    state[rel] = _ident("symlink", mode, os.fsencode(target))
                    continue
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError(f"refusing special file: {rel}")
                if total + info.st_size > MAX_TOTAL_BYTES:
                    raise ValueError(f"snapshot exceeded {MAX_TOTAL_BYTES} bytes")
                checksum = hashlib.sha256(f"file:{mode:o}\n".encode())
                with os.fdopen(os.open(name, flags, dir_fd=fd), "rb") as handle:
                    if _stamp(os.fstat(handle.fileno())) != _stamp(info):
                        raise ValueError(f"file changed before snapshot: {rel}")
                    while chunk := handle.read(65536):
                        total += len(chunk)
                        if total > MAX_TOTAL_BYTES:
                            raise ValueError(f"snapshot exceeded {MAX_TOTAL_BYTES} bytes")
                        if time.monotonic() > deadline:
                            raise ValueError(f"snapshot exceeded {MAX_SECONDS:g}s deadline")
                        checksum.update(chunk)
                    if _stamp(os.lstat(name, dir_fd=fd)) != _stamp(info):
                        raise ValueError(f"file changed during snapshot: {rel}")
                state[rel] = checksum.hexdigest()
    except OSError as exc:
        raise ValueError(f"snapshot failed: {exc}") from None
    return state


def policy(state, extra, allowed):
    """Freeze infrastructure and, when requested, everything outside edit scope."""
    paths = set(extra) | set(allowed)
    for name in paths:
        if (
            not name
            or name.startswith("/")
            or "\\" in name
            or os.path.normpath(name) != name
            or any(part in ("", ".", "..", ".git", "__pycache__") for part in name.split("/"))
            or name.startswith(".qwen/work/")
        ):
            raise ValueError("scope requires normalized checkout-relative file names")
    return {
        "extra": extra,
        "infra": digest(protected(state, extra)),
        "allow": allowed,
        "rest": outside(state, allowed),
    }


def outside(state, allowed):
    if not allowed:
        return None
    names = set(allowed)
    return digest({name: value for name, value in state.items() if name not in names})


def verify(state, rules):
    if digest(protected(state, rules["extra"])) != rules["infra"]:
        raise ValueError("validation infrastructure changed, preserve edits and review before execution")
    if rules.get("frozen") and digest(state) != rules["frozen"]:
        raise ValueError("read-only workspace changed, preserve and review")
    if outside(state, rules["allow"]) != rules["rest"]:
        raise ValueError("change outside assigned paths, preserve edits and review")

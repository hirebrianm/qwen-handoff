"""Observe Git development files and the approved plan's inputs without following links."""

import hashlib
import json
import os
import re
import selectors
import stat
import subprocess as sp
import time
import unicodedata
from pathlib import Path

import checkout

# Literal include expansion can fan out independently of checkout size.
MAKE_MAX_ENTRIES = 50000
MAKE_MAX_BYTES = 256 * 1024 * 1024
MAKE_MAX_SECONDS = 15.0
DEFAULT_IDLE = 1800


def make_inputs(root, *, deadline=float("inf")):
    """Track Make entry points and literal includes. Leave Make syntax to Make."""
    todo = ["Makefile", "GNUmakefile", "makefile"]
    seen: set[str] = set()
    deadline = min(deadline, time.monotonic() + MAKE_MAX_SECONDS)
    total = entries = 0
    while todo:
        checkout.remaining(deadline)
        entries += 1
        name = todo.pop()
        _check_input(name)
        if name in seen:
            continue
        seen.add(name)
        path = Path(root) / name
        if not path.is_file() or path.resolve() != path or path.stat().st_size > 2**20:
            continue
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError("Make input must be a regular file")
            data = stream.read(2**20 + 1)
        total += len(data)
        if total > MAKE_MAX_BYTES or len(data) > 2**20:
            raise ValueError("Make discovery exceeded byte budget")
        for line in data.decode(errors="replace").splitlines():
            checkout.remaining(deadline)
            if match := re.match(r"^ *(?:-?include|sinclude)\s+(.+)", line):
                for entry in match[1].partition("#")[0].split():
                    if (
                        not entry.startswith("/")
                        and re.fullmatch(r"(?:\./)?[\w./+-]+", entry)
                        and ".." not in Path(entry).parts
                    ):
                        if entries + len(todo) >= MAKE_MAX_ENTRIES:
                            raise ValueError("Make discovery exceeded entry budget")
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
    changed = [name for name, value in before.items() if after.get(name) != value]
    changed.extend(name for name in after if name not in before)
    changed.sort()
    return changed


def _key(name):
    return unicodedata.normalize("NFC", name).casefold()


def protected(state, extra=()):
    """Compare the approved plan inputs at review boundaries."""
    exact = {_key(name) for name in extra}
    if not exact:
        return {}
    return {name: value for name, value in state.items() if _key(name) in exact}


def _include(names, name):
    # Include ancestors so ignored trees can be pruned without losing declared inputs.
    while name and name not in names:
        names.add(name)
        name = name.rpartition("/")[0]


def _selection(root, inputs, remaining, idle):
    """Stream Git paths, bounding silence and sharing the batch deadline."""
    selected: set[str] = set()
    required: set[str] = set()
    for name in inputs:
        _include(required, _key(_check_input(name)))
    selected.update(required)
    cmd = [
        checkout.trusted_git(root),
        "--no-optional-locks",
        "-c",
        "core.fsmonitor=false",
        "-c",
        f"core.excludesFile={os.devnull}",
        "ls-files",
        "-z",
        "--cached",
        "--others",
        "--exclude-standard",
    ]
    remaining()
    with (
        selectors.DefaultSelector() as watch,
        sp.Popen(  # noqa: S603 - fixed Git query
            cmd, cwd=root, env=checkout.git_environment(), stdout=sp.PIPE, stderr=sp.DEVNULL
        ) as proc,
    ):
        try:
            if proc.stdout is None:
                raise ValueError("Git workspace listing pipe unavailable")
            watch.register(proc.stdout, selectors.EVENT_READ)
            pending = b""
            until = time.monotonic() + idle
            while True:
                wait = min(remaining(), until - time.monotonic())
                if wait <= 0:
                    raise ValueError("Git workspace listing timed out")
                if not watch.select(min(wait, 1)):
                    continue
                chunk = os.read(proc.stdout.fileno(), 65536)
                if not chunk:
                    break
                *paths, pending = (pending + chunk).split(b"\0")
                for path in paths:
                    if not path:
                        raise ValueError("Git workspace listing failed on an empty path")
                    _include(selected, _key(os.fsdecode(path.rstrip(b"/"))))
                until = time.monotonic() + idle
            if proc.wait(timeout=min(checkout.TIMEOUT, remaining())) or pending:
                raise ValueError("Git workspace listing failed or incomplete")
        except sp.TimeoutExpired:
            raise ValueError("Git workspace listing timed out") from None
        finally:
            if proc.returncode is None:
                proc.kill()
    return selected, required


def _walk_error(error):
    raise error


def _identity(info):
    return info.st_dev, info.st_ino, info.st_mode


def _stamp(info):
    return _identity(info), info.st_size, info.st_mtime_ns, info.st_ctime_ns


def snapshot(root, inputs=(), *, deadline=float("inf"), idle=DEFAULT_IDLE, cancel=None):
    """Fingerprint selected files without following links or returning partial results."""
    next_check = 0.0

    def remaining():
        nonlocal next_check
        if cancel is not None and time.monotonic() >= next_check:
            cancel()
            next_check = time.monotonic() + 1
        return checkout.remaining(deadline)

    top = os.fspath(root)
    try:
        root_info = os.lstat(top)
    except OSError as exc:
        raise ValueError(f"snapshot root cannot be inspected: {exc}") from None
    if stat.S_ISLNK(root_info.st_mode) or not stat.S_ISDIR(root_info.st_mode):
        raise ValueError(f"snapshot root must be a real directory: {top}")
    state = {}
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        selected, required = _selection(top, inputs, remaining, idle)
        pending_dirs = {".": _identity(root_info)}
        for dirpath, dirnames, filenames, fd in os.fwalk(
            top, topdown=True, follow_symlinks=False, onerror=_walk_error
        ):
            remaining()
            base = os.path.relpath(dirpath, top).replace(os.sep, "/")
            if pending_dirs.pop(base, None) != _identity(os.fstat(fd)):
                raise ValueError(f"directory changed during snapshot: {base}")
            entries = dirnames + filenames
            dirnames.clear()
            for name in entries:
                if name == ".git":
                    continue
                remaining()
                rel = name if base == "." else f"{base}/{name}"
                key = _key(rel)
                if key not in selected:
                    continue
                info = os.lstat(name, dir_fd=fd)
                mode = info.st_mode & 0o7777
                if stat.S_ISDIR(info.st_mode):
                    state[rel] = _ident("dir", mode, b"")
                    pending_dirs[rel] = _identity(info)
                    dirnames.append(name)
                    continue
                if stat.S_ISLNK(info.st_mode):
                    if key in required:
                        raise ValueError(f"linked validation input requires review: {rel}")
                    target = os.readlink(name, dir_fd=fd)
                    if _stamp(os.lstat(name, dir_fd=fd)) != _stamp(info):
                        raise ValueError(f"link changed during snapshot: {rel}")
                    state[rel] = _ident("symlink", mode, os.fsencode(target))
                    continue
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError(f"refusing special file: {rel}")
                checksum = hashlib.sha256(f"file:{mode:o}\n".encode())
                with os.fdopen(os.open(name, flags, dir_fd=fd), "rb") as handle:
                    if _stamp(os.fstat(handle.fileno())) != _stamp(info):
                        raise ValueError(f"file changed before snapshot: {rel}")
                    # A growing file must never extend its own scan indefinitely.
                    left = info.st_size
                    while left:
                        remaining()
                        chunk = handle.read(min(left, 65536))
                        if not chunk:
                            raise ValueError(f"short read during snapshot: {rel}")
                        left -= len(chunk)
                        checksum.update(chunk)
                    if handle.read(1) or _stamp(os.lstat(name, dir_fd=fd)) != _stamp(info):
                        raise ValueError(f"file changed during snapshot: {rel}")
                state[rel] = checksum.hexdigest()
        # fwalk can skip a directory replaced by a symlink after lstat.
        if pending_dirs:
            raise ValueError("directory disappeared during snapshot")
    except OSError as exc:
        raise ValueError(f"snapshot failed: {exc}") from None
    except MemoryError:
        raise ValueError("insufficient memory for workspace snapshot") from None
    if cancel is not None:
        cancel()
    checkout.remaining(deadline)
    return state


def valid_input(name: str) -> bool:
    """Protected inputs must be exact checkout paths outside Git metadata."""
    return "\\" not in name and all(_key(part) not in ("", ".", "..", ".git") for part in name.split("/"))


def _check_input(name):
    if not valid_input(name):
        raise ValueError("scope requires normalized checkout-relative file names outside .git")
    return name


def policy(state, extra):
    """Freeze the validation infrastructure for the entire assignment."""
    paths = {_check_input(name) for name in extra}
    return {
        "inputs": sorted(paths),
        "infra": digest(protected(state, extra)),
    }


def verify(state, rules):
    if digest(protected(state, rules["inputs"])) != rules["infra"]:
        raise ValueError("validation infrastructure changed, preserve edits and review before execution")

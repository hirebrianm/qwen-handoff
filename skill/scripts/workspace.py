"""Observe Git development files and the approved plan's inputs without following links."""

import hashlib
import json
import os
import re
import stat
import subprocess as sp
import tempfile
import time
import unicodedata
from pathlib import Path

import checkout

MAX_ENTRIES = 50000
MAX_TOTAL_BYTES = 256 * 1024 * 1024
MAX_SECONDS = 15.0


def make_inputs(root, *, deadline=float("inf")):
    """Track Make entry points and literal includes. Leave Make syntax to Make."""
    todo = ["Makefile", "GNUmakefile", "makefile"]
    seen: set[str] = set()
    deadline = min(deadline, time.monotonic() + MAX_SECONDS)
    total = entries = 0
    while todo:
        checkout.remaining(deadline)
        entries += 1
        if entries > MAX_ENTRIES:
            raise ValueError("Make discovery exceeded entry budget")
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
        if total > MAX_TOTAL_BYTES or len(data) > 2**20:
            raise ValueError("Make discovery exceeded byte budget")
        for line in data.decode(errors="replace").splitlines():
            checkout.remaining(deadline)
            if match := re.match(r"^ *(?:-?include|sinclude)\s+(.+)", line):
                todo.extend(
                    str(Path(entry))
                    for entry in match[1].partition("#")[0].split()
                    if re.fullmatch(r"(?:\./)?[\w./+-]+", entry)
                    and not entry.startswith("/")
                    and ".." not in Path(entry).parts
                )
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


def _key(name):
    return unicodedata.normalize("NFC", name).casefold()


def protected(state, extra=()):
    """Compare the approved plan inputs at review boundaries."""
    exact = {_key(name) for name in extra}
    return {name: value for name, value in state.items() if _key(name) in exact}


def _selection(root, inputs, deadline):
    """List tracked and new development files, plus exact inputs even when ignored."""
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
    with tempfile.TemporaryFile() as stream:
        try:
            result = sp.run(  # noqa: S603 - fixed Git query
                cmd,
                cwd=root,
                env=checkout.git_environment(),
                stdout=stream,
                stderr=sp.DEVNULL,
                timeout=min(checkout.TIMEOUT, checkout.remaining(deadline)),
                check=False,
            )
        except sp.TimeoutExpired:
            raise ValueError("Git workspace listing timed out") from None
        if result.returncode:
            raise ValueError("Git workspace listing failed")
        if stream.tell() > MAX_ENTRIES * 4096:
            raise ValueError("workspace listing exceeds path budget")
        stream.seek(0)
        paths = stream.read()
    if paths.count(b"\0") > MAX_ENTRIES:
        raise ValueError(f"snapshot exceeded {MAX_ENTRIES} entries")
    selected = {_key(os.fsdecode(name.rstrip(b"/"))) for name in paths.split(b"\0") if name}
    required = {_key(_check_input(name)) for name in inputs}
    # Include ancestors so ignored trees can be pruned without losing declared inputs.
    for names in (selected, required):
        for name in list(names):
            while "/" in name:
                name = name.rpartition("/")[0]
                if name in names:
                    break
                names.add(name)
    return selected | required, required


def _walk_error(error):
    raise error


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mode, info.st_mtime_ns, info.st_ctime_ns)


def snapshot(root, inputs=(), *, deadline=float("inf")):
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
    deadline = min(deadline, time.monotonic() + MAX_SECONDS)
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        selected, required = _selection(top, inputs, deadline)
        for dirpath, dirnames, filenames, fd in os.fwalk(
            top, topdown=True, follow_symlinks=False, onerror=_walk_error
        ):
            if time.monotonic() > deadline:
                raise ValueError(f"snapshot exceeded {MAX_SECONDS:g}s deadline")
            base = os.path.relpath(dirpath, top).replace(os.sep, "/")
            entries = dirnames + filenames
            dirnames.clear()
            for name in entries:
                if name == ".git":
                    continue
                if time.monotonic() > deadline:
                    raise ValueError(f"snapshot exceeded {MAX_SECONDS:g}s deadline")
                rel = name if base == "." else f"{base}/{name}"
                key = _key(rel)
                if key not in selected:
                    continue
                info = os.lstat(name, dir_fd=fd)
                count += 1
                if count > MAX_ENTRIES:
                    raise ValueError(f"snapshot exceeded {MAX_ENTRIES} entries")
                mode = info.st_mode & 0o7777
                if stat.S_ISDIR(info.st_mode):
                    state[rel] = _ident("dir", mode, b"")
                    dirnames.append(name)
                    continue
                if stat.S_ISLNK(info.st_mode):
                    if key in required:
                        raise ValueError(f"linked validation input requires review: {rel}")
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

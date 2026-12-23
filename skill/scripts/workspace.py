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

# Files the native client can load at startup, including ignored workspace configuration.
CLIENT_INPUTS = (".qwen/settings.json", ".qwen/settings.local.json", ".qwen/.env", ".env", ".mcp.json")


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


def _key(name):
    return unicodedata.normalize("NFC", name).casefold()


def protected(state, extra=()):
    """Freeze only launch configuration and the approved plan's dependencies."""
    exact = {_key(name) for name in (*CLIENT_INPUTS, *extra)}
    return {name: value for name, value in state.items() if _key(name) in exact}


def _selection(root, inputs):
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
                timeout=checkout.TIMEOUT,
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
    required = {_key(name) for name in (*CLIENT_INPUTS, *inputs)}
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


def snapshot(root, inputs=()):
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
        selected, required = _selection(top, inputs)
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
                        raise ValueError(f"linked validation or client input requires review: {rel}")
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


def policy(state, extra, files=()):
    """Freeze the validation infrastructure for the entire assignment."""
    paths = set(extra) | set(files)
    for name in paths:
        if (
            not name
            or name.startswith("/")
            or "\\" in name
            or os.path.normpath(name) != name
            or any(part in ("", ".", "..", ".git") for part in name.split("/"))
        ):
            raise ValueError("scope requires normalized checkout-relative file names")
    return {
        "extra": extra,
        "inputs": sorted(paths),
        "infra": digest(protected(state, extra)),
    }


def verify(state, rules):
    if digest(protected(state, rules["extra"])) != rules["infra"]:
        raise ValueError("validation infrastructure changed, preserve edits and review before execution")
    if rules.get("frozen") and digest(state) != rules["frozen"]:
        raise ValueError("read-only workspace changed, preserve and review")

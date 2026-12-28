"""Canonical checkout identity and a per-checkout directory lock.

``identify`` maps any directory inside a work tree to the exact identity dict
the project profile validates (``config.identity``), using only trusted
``rev-parse`` queries with a clean Git environment: no inherited ``GIT_*``
overrides, no fsmonitor, no optional locks, no hooks and no working-tree
status. ``locked_checkout`` holds a nonblocking exclusive ``flock`` on the
canonical root directory itself, so no lock file or artifact is ever created.
"""

import contextlib
import fcntl
import os
import shutil
import subprocess as sp
import time
from pathlib import Path

TIMEOUT = 10
_REV_PARSE = ("--no-optional-locks", "-c", "core.fsmonitor=false", "rev-parse", "--path-format=absolute")


def git_environment():
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    return env


def touches_tree(path: str | Path, root: str | Path) -> bool:
    """Deny paths within a protected tree, including aliases and missing leaves.

    resolve() can retain alternate case or Unicode spellings on macOS.
    Check existing ancestor identities as well. Never use this to grant access.
    """
    path, root = Path(path), Path(root)
    if path.is_relative_to(root):
        return True
    try:
        target = root.stat()
    except FileNotFoundError:
        return False
    for candidate in {path, path.resolve()}:
        for entry in (candidate, *candidate.parents):
            try:
                if os.path.samestat(entry.stat(), target):
                    return True
            except (FileNotFoundError, NotADirectoryError):
                continue
    return False


def trusted_git(directory: str | Path) -> str:
    """Reject local tools before asking Git for the repository root."""
    if any(not os.path.isabs(d) for d in os.environ.get("PATH", "").split(os.pathsep)):
        raise ValueError("PATH must contain only absolute entries")
    git = shutil.which("git")
    if not git:
        raise ValueError("git not found on PATH")
    start = Path(directory).resolve()
    for root in (start, *start.parents):
        if root != start and not os.path.lexists(root / ".git"):
            continue
        if touches_tree(git, root):
            raise ValueError("git resolves inside the checkout")
        if any(touches_tree(entry, root) for entry in os.environ["PATH"].split(os.pathsep)):
            raise ValueError("PATH must exclude the checkout and its subdirectories")
    return git


def remaining(deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise ValueError("batch deadline")
    return seconds


def _rev_parse(cwd, *flags, count=None, deadline=float("inf")):
    try:
        proc = sp.run(  # noqa: S603 - reviewed argv, no shell
            [trusted_git(cwd), *_REV_PARSE, *flags],
            cwd=cwd,
            env=git_environment(),
            text=True,
            capture_output=True,
            timeout=min(TIMEOUT, remaining(deadline)),
            check=False,
        )
    except sp.TimeoutExpired:
        raise ValueError("git rev-parse timed out") from None
    except OSError as exc:
        raise ValueError(f"git rev-parse cannot run: {exc.strerror or exc}") from None
    if proc.returncode != 0:
        detail = proc.stderr.strip() or f"exit {proc.returncode}"
        raise ValueError(f"git rev-parse failed: {detail}")
    lines = proc.stdout.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    # A resolved path containing a newline makes the value list ambiguous.
    if len(lines) != (len(flags) if count is None else count):
        raise ValueError("git rev-parse returned ambiguous values")
    return lines


def head(root, *, deadline=float("inf")):
    commit, branch = _rev_parse(root, "HEAD", "--abbrev-ref", "HEAD", count=2, deadline=deadline)
    return commit, branch


def identify(path, *, deadline=float("inf")):
    """Return the canonical identity dict for the checkout containing ``path``."""
    return _observe(path, False, deadline)[0]


def observe(path, *, deadline=float("inf")):
    """Read identity and both HEAD fields in the same Git process."""
    return _observe(path, True, deadline)


def _observe(path, require_head, deadline):
    try:
        path = os.fspath(path)
    except TypeError:
        raise ValueError("path must be a string or path-like object") from None
    if not isinstance(path, str) or "\0" in path or "\n" in path:
        raise ValueError("path must be a string without NUL or newline characters")
    if not os.path.isdir(path):
        raise ValueError(f"not a directory: {path}")
    root = os.path.realpath(path)
    flags = [
        "--is-inside-work-tree",
        "--is-bare-repository",
        "--show-toplevel",
        "--git-dir",
        "--git-common-dir",
    ]
    if require_head:
        flags.extend(("HEAD", "--abbrev-ref", "HEAD"))
    inside, bare, top, git_dir, common, *revision = _rev_parse(
        root, *flags, count=7 if require_head else 5, deadline=deadline
    )
    if bare == "true":
        raise ValueError("bare repository has no checkout root")
    if inside != "true":
        raise ValueError("path is not inside a work tree")
    for value in (top, git_dir, common):
        if not value.startswith("/") or os.path.normpath(value) != value:
            raise ValueError(f"git returned a non-canonical path: {value}")
    try:
        top, git_dir, common = (os.path.realpath(p, strict=True) for p in (top, git_dir, common))
        top_info = os.stat(top)
        git_info = os.stat(git_dir)
    except OSError as exc:
        raise ValueError(f"checkout paths cannot be inspected: {exc.strerror or exc}") from None
    return {
        "root": top,
        "git_dir": git_dir,
        "common_dir": common,
        "dev": top_info.st_dev,
        "ino": top_info.st_ino,
        "git_dev": git_info.st_dev,
        "git_ino": git_info.st_ino,
    }, tuple(revision)


@contextlib.contextmanager
def locked_checkout(path, expected=None, *, deadline=float("inf")):
    with writer_lock(path, expected, deadline=deadline) as (identity, _):
        yield identity


@contextlib.contextmanager
def writer_lock(path, expected=None, *, deadline=float("inf")):
    """Yield the verified identity and descriptor while exclusively flocking the root directory.

    The identity is taken before locking, the opened root is verified against
    its fstat and the identity is re-checked under the lock. A mismatched
    ``expected`` identity, a changed root, a symlink or contention raise
    ``ValueError``. The descriptor closes on every exit path.
    """
    before = identify(path, deadline=deadline)
    if expected is not None and before != expected:
        raise ValueError("checkout identity does not match the expected profile")
    try:
        fd = os.open(before["root"], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError as exc:
        raise ValueError(f"checkout root cannot be opened: {exc.strerror or exc}") from None
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ValueError("checkout is already locked by another writer") from None
        info = os.fstat(fd)
        if (info.st_dev, info.st_ino) != (before["dev"], before["ino"]):
            raise ValueError("checkout root changed while locking")
        after = identify(path, deadline=deadline)
        if after != before:
            raise ValueError("checkout identity changed while locking")
        yield after, fd
    finally:
        os.close(fd)

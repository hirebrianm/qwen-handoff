"""Portable worker-launch support: launcher resolution, private work areas, safe environments.

``executable`` validates the configured ``qwen`` launcher or finds one on PATH
without running it. ``work_directory`` maps a checkout identity onto a private
per-checkout artifact area outside the checkout and its Git directories.
``worker_environment`` prepares private scratch for separate supervisor checks.
"""

import hashlib
import json
import os
import shutil
import stat
from pathlib import Path

import checkout

DEFAULT_BASE = ".local/state/qwen-handoff"


def platform_issue():
    """Check the running interpreter, since POSIX bindings vary between builds."""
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
    )
    for key in required:
        if not hasattr(os, key):
            return f"safe worker cleanup requires waitid with WNOWAIT and process groups (missing os.{key})"
    if not hasattr(os, "fwalk"):
        return "workspace snapshots require fwalk"
    return None


def _lstat(path):
    try:
        return os.lstat(path)
    except FileNotFoundError:
        return None


def _safe_components(path):
    """Reject symlinked components and group or other writable non-sticky ancestors."""
    for part in [*reversed(Path(path).parents), Path(path)]:
        info = _lstat(part)
        if info is None:
            continue
        if stat.S_ISLNK(info.st_mode):
            raise ValueError(f"refusing symlinked path component: {part}")
        if stat.S_ISDIR(info.st_mode) and info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX:
            raise ValueError(f"refusing group or other writable ancestor: {part}")


def _verify_private(path):
    info = _lstat(path)
    if info is None or not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError(f"must be a directory owned 0700 by the current user: {path}")


def _private_dir(path, *, create=True):
    """Create missing components 0700; existing directories are verified, never chmodded."""
    path = Path(path)
    _safe_components(path)
    missing = []
    current = path
    while _lstat(current) is None:
        missing.append(current)
        current = current.parent
    if not current.is_dir():
        raise ValueError("work directory requires directory ancestors")
    if not create and missing:
        return path
    for part in reversed(missing):
        try:
            os.mkdir(part, 0o700)
        except FileExistsError:
            # Another checkout may be creating the shared state base at the
            # same time. Verify the winner before descending through it.
            _safe_components(part)
            _verify_private(part)
        except OSError as exc:
            raise ValueError(f"cannot create work directory {part}: {exc.strerror or exc}") from None
    _verify_private(path)
    return path


def check_path(root):
    """Avoid checkout-controlled helpers even for an absolute launcher or check."""
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        path = Path(entry)
        if not path.is_absolute():
            raise ValueError("PATH entries must be absolute")
        if checkout.touches_tree(path, root):
            raise ValueError("PATH must exclude the checkout and its subdirectories")


def _path_launcher():
    if any(not os.path.isabs(entry) for entry in os.environ.get("PATH", "").split(os.pathsep)):
        raise ValueError("PATH entries must be absolute")
    if found := shutil.which("qwen"):
        return found
    raise ValueError("qwen launcher not found on PATH")


def executable(configured=None, *, root):
    """Return an absolute path to the qwen launcher; never run it.

    A configured value must be an absolute normalized path. Without one, ``qwen``
    (never ``qwen-project``) is selected from absolute PATH entries. Symlinks are
    resolved for validation but the original path is preserved for launching.
    """
    if configured is None:
        configured = _path_launcher()
    try:
        path = os.fspath(configured)
    except TypeError:
        raise ValueError("configured executable must be a string or path-like") from None
    if not isinstance(path, str) or not path.startswith("/") or "\0" in path:
        raise ValueError("configured executable must be an absolute path")
    if path.startswith("//") or os.path.normpath(path) != path:
        raise ValueError("executable path must be normalized")
    if checkout.touches_tree(path, root):
        raise ValueError(f"executable is inside the current checkout: {path}")
    try:
        info = os.stat(path)
    except OSError as exc:
        raise ValueError(f"executable cannot be inspected: {exc.strerror or exc}") from None
    if not stat.S_ISREG(info.st_mode) or not os.access(path, os.X_OK):
        raise ValueError(f"executable must be a regular executable file: {path}")
    return path


def work_directory(identity, artifact_root=None, *, create=True):
    """Return the prepared private work directory for one checkout identity.

    With create=False, validate the same paths without creating any directories.
    The per-checkout directory is named by the sha256 of the sorted canonical
    identity JSON under the base, isolating checkouts without name routing.
    """
    try:
        protected = [identity[key] for key in ("root", "git_dir", "common_dir")]
    except (TypeError, KeyError):
        raise ValueError("identity must be the dict returned by checkout.identify") from None
    for value in protected:
        if not isinstance(value, str) or not value.startswith("/"):
            raise ValueError("identity paths must be absolute strings")
    if artifact_root is None:
        base = Path.home().resolve() / DEFAULT_BASE
    else:
        base = Path(os.fspath(artifact_root))
        if not base.is_absolute():
            raise ValueError("artifact_root must be an absolute path")
        base = Path(os.path.normpath(base))
    for value in protected:
        if checkout.touches_tree(base, value) or checkout.touches_tree(value, base):
            raise ValueError("artifact root overlaps the checkout or its Git directories")
    _private_dir(base, create=create)
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    work = _private_dir(base / digest, create=create)
    _private_dir(work / "assignments", create=create)
    return work


def worker_environment(batch):
    """Carry only the variables used by separate supervisor checks."""
    env = {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL", "HOME") if key in os.environ}
    tmp = _private_dir(Path(batch) / "tmp")
    for key in ("TMPDIR", "TMP", "TEMP"):
        env[key] = str(tmp)
    return env


def client_environment(folder, reasoning_effort=None):
    """Use native discovery from the checkout root. Keep Git location overrides out."""
    env = os.environ.copy()
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        env.pop(key, None)
    env["QWEN_WORK_DIR"] = str(folder)
    # Temporary delivery pending QwenLM/qwen-code#22667.
    if reasoning_effort is not None:
        env["QWEN_HANDOFF_REASONING_EFFORT"] = reasoning_effort
    return env

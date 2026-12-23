"""Portable worker-launch support: launcher resolution, private work areas, safe environments.

``executable`` validates the configured ``qwen`` launcher or finds one on PATH
without running it. ``work_directory`` maps a checkout identity onto a private
per-checkout artifact area outside the checkout and its Git directories.
``worker_environment`` returns a sanitized copy of the environment for one batch.
"""

import hashlib
import json
import os
import stat
import tempfile
from contextlib import ExitStack, contextmanager
from pathlib import Path

import checkout
import config
import retry_guard

DEFAULT_BASE = ".local/state/qwen-handoff"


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


def _private_dir(path):
    """Create missing components 0700; existing directories are verified, never chmodded."""
    path = Path(path)
    _safe_components(path)
    missing = []
    current = path
    while _lstat(current) is None:
        missing.append(current)
        current = current.parent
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
    entries = os.environ.get("PATH", "").split(os.pathsep)
    for entry in entries:
        if not entry.startswith("/"):
            raise ValueError(f"PATH entries must be absolute: {entry}")
    for entry in entries:
        candidate = os.path.join(entry, "qwen")
        if os.path.lexists(candidate):
            return candidate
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


def work_directory(identity, artifact_root=None):
    """Return the prepared private work directory for one checkout identity.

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
    _private_dir(base)
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    work = _private_dir(base / digest)
    _private_dir(work / "assignments")
    return work


def worker_environment(batch):
    """Carry only the variables used by validation and isolated launches."""
    env = {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL", "TZ", "HOME") if key in os.environ}
    tmp = _private_dir(Path(batch) / "tmp")
    for key in ("TMPDIR", "TMP", "TEMP"):
        env[key] = str(tmp)
    return env


def routing(path, root):
    """Load an explicitly trusted, private client routing file, never ambient settings."""
    if not path:
        return None
    file = Path(path)
    if not file.is_absolute() or file.resolve() != file or checkout.touches_tree(file, root):
        raise ValueError("client settings require a real absolute file outside the project")
    config._check_dir(file.parent, "client settings", private=True)
    raw = config._read_file(file, "client settings")
    if not raw:
        raise ValueError("missing private client settings")
    data = config._parse(raw, "client settings")
    for obj, allowed in [
        (data, {"$version", "env", "security", "modelProviders", "model", "privacy"}),
        (data.get("security", {}), {"auth"}),
        (data.get("model", {}), {"name", "baseUrl", "maxSessionTurns"}),
        (data.get("env", {}), {"OPENAI_API_KEY", "OPENAI_BASE_URL", "LMSTUDIO_API_KEY", "DASHSCOPE_API_KEY"}),
        (data.get("privacy", {}), {"usageStatisticsEnabled"}),
    ]:
        if not isinstance(obj, dict) or obj.keys() - allowed:
            raise ValueError("only reviewed client routing settings are supported")
    if not isinstance(data.get("modelProviders", {}), dict) or any(
        not isinstance(v, str) for v in data.get("env", {}).values()
    ):
        raise ValueError("invalid client routing")
    return raw


def native_settings(path, root, isolate=False):
    """Leave discovery to Qwen. For a temporary home, retain the user's native access rules."""
    if not path and not isolate:
        return None
    settings = json.loads(routing(path, root) or b"{}")
    home = Path(os.environ.get("QWEN_HOME") or Path.home() / ".qwen")
    # Only an absent file is optional. A broken settings link must fail resolution.
    if _lstat(home / "settings.json") is not None:
        home = home.resolve(strict=True)
        source = (home / "settings.json").resolve(strict=True)
        if checkout.touches_tree(home, root) or checkout.touches_tree(source, root):
            raise ValueError("private routing cannot import user settings from the checkout")
        raw = config._read_file(source, "native settings", native=True)
        if raw is None:
            raise ValueError("native settings disappeared during private import")
        data = config._parse(raw, "private routing needs plain JSON in native settings")
        for key in ("permissions", "tools", "coreTools", "excludeTools", "approvalMode"):
            if key in data:
                settings[key] = data[key]
        security = config._fields(data.get("security", {}), "native settings", "security")
        if "folderTrust" in security:
            settings.setdefault("security", {})["folderTrust"] = security["folderTrust"]
    return json.dumps(settings).encode()


@contextmanager
def client_home(args, folder):
    """Use the native client environment unless private settings were explicitly selected."""
    with ExitStack() as stack:
        if getattr(args, "routing", None) is not None or getattr(args, "isolate_client", False):
            tmp = stack.enter_context(tempfile.TemporaryDirectory(dir=folder, prefix="client-"))
            home = Path(tmp)
            qwen = home / ".qwen"
            work = home / "work"
            for d in (work, qwen, home / "tmp"):
                d.mkdir(mode=0o700)
            if getattr(args, "routing", None):
                (qwen / "settings.json").write_bytes(args.routing)
            source = getattr(args, "worker_env", os.environ)
            env = {k: source[k] for k in ("PATH", "LANG", "LC_ALL", "TZ") if k in source}
            for name in (
                "SANDBOX",
                "QWEN_SANDBOX",
                "QWEN_SANDBOX_IMAGE",
                "QWEN_SANDBOX_NET",
                "QWEN_SANDBOX_PROXY_COMMAND",
                "QWEN_CODE_TRUSTED_FOLDERS_PATH",
                "QWEN_CODE_SYSTEM_SETTINGS_PATH",
                "QWEN_CODE_SYSTEM_DEFAULTS_PATH",
                "QWEN_CODE_SAFE_MODE",
                "QWEN_CODE_DISABLE_WORKFLOWS",
                "QWEN_CODE_DISABLE_LSP",
                "QWEN_CODE_DISABLE_CRON",
                "QWEN_CODE_DISABLE_ARTIFACT",
            ):
                if name in os.environ:
                    env[name] = os.environ[name]
            env.update(
                HOME=tmp,
                QWEN_HOME=str(qwen),
                QWEN_WORK_DIR=str(work),
                TMPDIR=str(home / "tmp"),
                TMP=str(home / "tmp"),
                TEMP=str(home / "tmp"),
            )
        else:
            env = {
                k: v
                for k, v in os.environ.items()
                if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")
            }
            env["QWEN_WORK_DIR"] = str(folder)
            qwen = Path(env.get("QWEN_HOME") or Path.home() / ".qwen")
        token = retry_guard.SESSION_HOME.set(qwen)
        try:
            args.client_env = env
            yield
        finally:
            retry_guard.SESSION_HOME.reset(token)
            args.client_env = None

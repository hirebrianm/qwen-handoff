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
from contextlib import contextmanager
from pathlib import Path

import checkout
import config
import retry_guard

WORK_DIRS = ("assignments", "tmp", "logs", "scripts", "evidence", "screenshots")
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
    for name in WORK_DIRS:
        _private_dir(work / name)
    return work


def worker_environment(work, batch):
    """Return a sanitized COPY of the environment for one worker batch.

    Inherited ``GIT_*`` overrides and shell startup variables are dropped; the
    global environment is never mutated.
    """
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GIT_") and key not in ("BASH_ENV", "ENV")
    }
    env["QWEN_WORK_DIR"] = str(work)
    try:
        batch = Path(os.fspath(batch))
    except TypeError:
        raise ValueError("batch must be a string or path-like") from None
    tmp = _private_dir(batch / "tmp")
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


def native_settings(path, root):
    """Import permissions only. Native workspace discovery still requires a trusted checkout."""
    settings = json.loads(routing(path, root) or b"{}")
    home = Path(os.environ.get("QWEN_HOME") or Path.home() / ".qwen")
    if not home.is_absolute() or home.resolve() != home or checkout.touches_tree(home, root):
        raise ValueError("native settings must be external to the checkout")
    # Qwen searches ancestors for .env even with an isolated HOME.
    for parent in (root, *root.parents):
        if any(os.path.lexists(parent / name) for name in (".env", ".qwen/.env")):
            raise ValueError("Qwen can load workspace or ancestor .env files. Use a clean trusted worktree")
    if (root / ".qwen").is_symlink() or any(
        os.path.lexists(root / name)
        for name in (".mcp.json", ".qwen/extensions", ".qwen/hooks", ".qwen/settings.local.json")
    ):
        raise ValueError("review workspace Qwen integrations in a clean worktree before delegation")
    permissions: dict[str, list[str]] = {}
    for folder in (home, root / ".qwen"):
        raw = config._read_file(folder / "settings.json", "native settings", native=True)
        if raw is None:
            continue
        data = config._parse(raw, "native settings")
        if folder != home and (type(data.get("$version")) is not int or data["$version"] != 4):
            raise ValueError(
                "Qwen Code may rewrite project settings. Review client schema 4 separately before launch"
            )
        if folder != home and data.keys() - {"$version", "permissions"}:
            raise ValueError("use only native permissions in project settings or a clean trusted worktree")
        policy = data.get("permissions", {})
        tools = data.get("tools", {})
        if not isinstance(policy, dict) or not isinstance(tools, dict):
            raise ValueError("invalid native permission settings")
        if "core" in tools or data.keys() & {"coreTools", "excludeTools"}:
            raise ValueError("review native tool restrictions before launch. Use explicit permission denials")
        if policy.keys() - {"allow", "ask", "deny"}:
            raise ValueError("unsupported native permission settings. Review client policy before launch")
        for field, rules in (
            ("deny", policy.get("deny", [])),
            ("deny", tools.get("exclude", [])),
            ("ask", policy.get("ask", [])),
            ("allow", policy.get("allow", [])),
        ):
            if not isinstance(rules, list) or not all(
                isinstance(rule, str) and rule.strip() for rule in rules
            ):
                raise ValueError("invalid native permission rules")
            if rules:
                permissions.setdefault(field, []).extend(rules)
    if permissions:
        settings["permissions"] = permissions
    return json.dumps(settings).encode()


@contextmanager
def client_home(args, folder):
    """Give each isolated attempt a fresh home and telemetry namespace at the verified checkout."""
    if not getattr(args, "isolate_client", False):
        yield
        return
    with tempfile.TemporaryDirectory(dir=folder, prefix="client-") as tmp:
        home = Path(tmp)
        qwen = home / ".qwen"
        work = home / "work"
        for d in (work, qwen, home / "tmp", home / "validation"):
            d.mkdir(mode=0o700)
        if args.routing:
            (qwen / "settings.json").write_bytes(args.routing)
        env = {k: args.worker_env[k] for k in ("PATH", "LANG", "LC_ALL", "TZ") if k in args.worker_env}
        env.update(
            HOME=tmp,
            QWEN_HOME=str(qwen),
            QWEN_WORK_DIR=str(work),
            TMPDIR=str(home / "tmp"),
            TMP=str(home / "tmp"),
            TEMP=str(home / "tmp"),
        )
        token = retry_guard.SESSION_HOME.set(qwen)
        try:
            args.client_env = env
            args.client_cwd = Path.cwd()
            yield
        finally:
            retry_guard.SESSION_HOME.reset(token)
            args.client_env = None
            args.client_cwd = None

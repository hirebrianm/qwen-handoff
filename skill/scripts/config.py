"""External user defaults and v2 project settings, loaded from the home config tree only.

Reads optional ``user.json`` defaults and a required ``projects/<name>.json``
from ``Path.home()/".config/qwen-handoff"`` and merges them. Validation stays
strict and local; settings existence, command execution and identity matching
are checked later by the supervisor. Nothing is created automatically; the
opt-in ``--init [--apply]`` CLI only prepares the private tree on request.
"""

import argparse
import json
import os
import posixpath
import re
import stat
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import workspace

CONFIG_ROOT = ".config/qwen-handoff"
USER_FILE = "user.json"
PROJECTS_DIR = "projects"
MAX_FILE_BYTES = 64 * 1024
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
IDENTITY_PATHS = ("root", "git_dir", "common_dir")
IDENTITY_NUMBERS = ("dev", "ino", "git_dev", "git_ino")
SHARED_FIELDS = ("model", "launcher", "artifact_root", "verification")
PROJECT_FIELDS = (
    "identity",
    "reasoning_effort_env",
    "guidance",
    "checks",
    "final_checks",
    "protect",
)


def _error(label, where, problem):
    return ValueError(f"{label}: {where}: {problem}")


def _show(key):
    return repr(key if len(key) <= 40 else key[:40] + "...")


def _profile_name(name):
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise ValueError(
            "Profile name must start with an ASCII letter or digit and "
            "contain only ASCII letters, digits, underscore or hyphen, "
            "at most 64 characters."
        )
    return name


def _check_dir(path, source, private):
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        raise ValueError(f"{source}: directory is missing; nothing is created automatically") from None
    except OSError as exc:
        raise ValueError(f"{source}: cannot be inspected: {exc.strerror or exc}") from None
    if stat.S_ISLNK(info.st_mode):
        raise ValueError(f"{source}: must not be a symlink")
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError(f"{source}: must be a directory")
    if info.st_uid != os.getuid():
        raise ValueError(f"{source}: must be owned by the current user")
    if info.st_mode & 0o022:
        raise ValueError(f"{source}: must not be writable by group or other")
    if private and info.st_mode & 0o077:
        raise ValueError(f"{source}: must not grant group or other access")


def _open_private(path, label, *, dir_fd=None):
    return _open_owned(path, label, forbidden=0o077, dir_fd=dir_fd)


@contextmanager
def _open_owned(path, label, *, forbidden, dir_fd=None):
    """Open once and revalidate the same owned file. Callers bound their own reads."""
    try:
        info = os.lstat(path, dir_fd=dir_fd)
    except FileNotFoundError:
        yield None, None
        return
    except OSError as exc:
        raise _error(label, "file", f"cannot be inspected: {exc.strerror or exc}") from None
    if stat.S_ISLNK(info.st_mode):
        raise _error(label, "file", "must not be a symlink")
    if not stat.S_ISREG(info.st_mode):
        raise _error(label, "file", "must be a regular file")
    if info.st_uid != os.getuid():
        raise _error(label, "file", "must be owned by the current user")
    if info.st_mode & forbidden:
        raise _error(label, "file", "must not grant group or other access outside the allowed mode")
    if info.st_nlink != 1:
        raise _error(label, "file", "must not be a hard link")
    # O_NOFOLLOW refuses a symlink swapped in after lstat; O_NONBLOCK keeps a
    # swapped FIFO from stalling the open before fstat can reject it.
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dir_fd)
    except OSError:
        raise _error(label, "file", "cannot be opened without following symlinks") from None
    try:
        with os.fdopen(fd, "rb") as stream:
            opened = os.fstat(fd)
            if (
                not os.path.samestat(info, opened)
                or not stat.S_ISREG(opened.st_mode)
                or opened.st_nlink != 1
                or opened.st_uid != os.getuid()
                or opened.st_mode & forbidden
            ):
                raise _error(label, "file", "changed while opening; refusing to read it")
            yield stream, info
    except OSError as exc:
        raise _error(label, "file", f"cannot be read: {exc.strerror or exc}") from None


def _read_file(path, label, *, dir_fd=None):
    """Read a private Handoff file."""
    with _open_private(path, label, dir_fd=dir_fd) as (stream, _):
        if stream is None:
            return None
        data = stream.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise _error(label, "file", f"exceeds the {MAX_FILE_BYTES}-byte limit")
    return data


def _reject_constant(token):
    raise ValueError(f"unsupported constant {token}")


def _unique_fields(pairs):
    """Build an object while rejecting duplicate keys at every nesting level."""
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(f"duplicate field {_show(key)}")
        fields[key] = value
    return fields


def _parse(data, label):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise _error(label, "file", "must be valid UTF-8") from None
    try:
        node = json.loads(text, object_pairs_hook=_unique_fields, parse_constant=_reject_constant)
    except json.JSONDecodeError as exc:
        raise _error(
            label, "file", f"must be JSON, but line {exc.lineno} column {exc.colno} is malformed"
        ) from None
    except ValueError as exc:
        raise _error(label, "file", f"must be JSON, but {exc}") from None
    except RecursionError:
        raise _error(label, "file", "must be JSON, but nesting is too deep") from None
    if not isinstance(node, dict):
        raise _error(label, "file", "must contain a JSON object")
    return node


def _fields(node, label, where):
    if not isinstance(node, dict):
        raise _error(label, where, "must be a JSON object")
    return node


def _known(label, where, fields, allowed):
    unknown = fields.keys() - allowed
    if unknown:
        raise _error(label, where, "has unknown fields " + ", ".join(_show(key) for key in sorted(unknown)))


def _string(value: object, label: str, where: str) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or "\0" in value
        or any("\ud800" <= char <= "\udfff" for char in value)
    ):
        raise _error(label, where, "must be a non-blank string without NUL or unpaired surrogate characters")
    return value


def _abs_path(value: object, label: str, where: str) -> str:
    value = _string(value, label, where)
    if not value.startswith("/") or value.startswith("//") or posixpath.normpath(value) != value:
        raise _error(label, where, "must be an absolute normalized path string")
    return value


def _number(value, label, where):
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise _error(label, where, "must be a non-negative integer")
    return value


def _version(value, label, where):
    if not isinstance(value, int) or isinstance(value, bool) or value != 1:
        raise _error(label, where, "must be the integer 1")
    return value


def _argv_list(value: object, label: str, where: str) -> list[list[str]]:
    if not isinstance(value, list):
        raise _error(label, where, "must be a list of argv lists")
    for index, argv in enumerate(value):
        at = f"{where}[{index}]"
        if not isinstance(argv, list) or not argv:
            raise _error(label, at, "must be a non-empty argv list")
        for position, argument in enumerate(argv):
            part = f"{at}[{position}]"
            if position == 0:
                _abs_path(argument, label, part)
            else:
                _string(argument, label, part)
    return value


def _identity(node, label):
    fields = _fields(node, label, "identity")
    expected = set(IDENTITY_PATHS) | set(IDENTITY_NUMBERS)
    missing = expected - fields.keys()
    if missing:
        raise _error(
            label, "identity", "is missing fields " + ", ".join(_show(key) for key in sorted(missing))
        )
    _known(label, "identity", fields, expected)
    identity = {}
    for key in IDENTITY_PATHS:
        identity[key] = _abs_path(fields[key], label, f"identity.{key}")
    for key in IDENTITY_NUMBERS:
        identity[key] = _number(fields[key], label, f"identity.{key}")
    return identity


def _optional(value, label, where):
    return {
        "model": _string,
        "verification": _string,
        "launcher": _abs_path,
        "artifact_root": _abs_path,
    }[where](value, label, where)


MIGRATION = (
    "private routing retired (client_settings / isolate_client). Before removing these options, "
    "select and verify your native Qwen account, endpoint, model, instructions, hooks and permissions"
)


def retired_options(parser):
    def reject(_value):
        raise argparse.ArgumentTypeError(MIGRATION)

    parser.add_argument("--client-settings", type=reject, help=argparse.SUPPRESS)
    parser.add_argument("--isolate-client", nargs="?", const="true", type=reject, help=argparse.SUPPRESS)


def _native_fields(node, label):
    fields = _fields(node, label, "root")
    if "client_settings" in fields or fields.get("isolate_client", False) is not False:
        raise ValueError(f"{label}: {MIGRATION}")
    return {key: value for key, value in fields.items() if key != "isolate_client"}


def _validate_user(node, label):
    fields = _native_fields(node, label)
    _known(label, "root", fields, {"version", "guidance", "check_for_updates", *SHARED_FIELDS})
    if "version" not in fields:
        raise _error(label, "root", "is missing required field version")
    _version(fields["version"], label, "version")
    profile: dict = {"version": 1}
    if "check_for_updates" in fields:
        if not isinstance(fields["check_for_updates"], bool):
            raise _error(label, "check_for_updates", "must be a boolean")
        profile["check_for_updates"] = fields["check_for_updates"]
    if "guidance" in fields:
        profile["user_guidance"] = _string(fields["guidance"], label, "guidance")
    for key in SHARED_FIELDS:
        if key in fields:
            profile[key] = _optional(fields[key], label, key)
    return profile


def _validate_project(node, label):
    fields = _native_fields(node, label)
    if "formatter" in fields:
        raise ValueError("retired formatter field: describe the approved formatter in verification")
    if fields.keys() & {"read_files", "search_dirs"}:
        raise ValueError(
            "retired read_files/search_dirs limits: review native permissions before creating a new profile"
        )
    _known(label, "root", fields, {"version", *SHARED_FIELDS, *PROJECT_FIELDS})
    if "version" not in fields:
        raise _error(label, "root", "is missing required field version")
    if type(fields["version"]) is not int or fields["version"] != 2:
        raise _error(
            label,
            "version",
            "native tools require project version 2 after access review. Keep the old profile for rollback",
        )
    if "identity" not in fields:
        raise _error(label, "root", "is missing required field identity")
    profile = {"version": 2, "identity": _identity(fields["identity"], label)}
    if "reasoning_effort_env" in fields:
        if "model" not in fields:
            raise _error(label, "reasoning_effort_env", "requires an explicit project model")
        efforts = fields["reasoning_effort_env"]
        if (
            not isinstance(efforts, list)
            or not efforts
            or any(not isinstance(v, str) or not NAME.fullmatch(v) for v in efforts)
            or len(set(efforts)) != len(efforts)
        ):
            raise _error(label, "reasoning_effort_env", "expected a nonempty list of distinct identifiers")
        profile["reasoning_effort_env"] = efforts
    for key in SHARED_FIELDS:
        if key in fields:
            profile[key] = _optional(fields[key], label, key)
    if "guidance" in fields:
        profile["guidance"] = _string(fields["guidance"], label, "guidance")
    for key in ("checks", "final_checks"):
        if key in fields:
            profile[key] = _argv_list(fields[key], label, key)
    if "protect" in fields:
        values = fields["protect"]
        if not isinstance(values, list):
            raise _error(label, "protect", "expected a list")
        for path in values:
            name = _string(path, label, "protect")
            if not workspace.valid_input(name):
                raise _error(label, "protect", "expected normalized checkout-relative paths outside .git")
        profile["protect"] = values
    return profile


def check_reasoning_files(root):
    """Check the interim binding only. Never open dotenv or disclose native settings."""
    try:
        directory = os.open(root / ".qwen", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            dotenv = os.stat(".env", dir_fd=directory, follow_symlinks=False)
            settings = os.stat("settings.json", dir_fd=directory, follow_symlinks=False)
            if any(not stat.S_ISREG(f.st_mode) or f.st_nlink != 1 for f in (dotenv, settings)):
                raise ValueError("expected single-link regular files in .qwen")
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            with os.fdopen(os.open("settings.json", flags, dir_fd=directory), "rb") as stream:
                opened = os.fstat(stream.fileno())
                if not os.path.samestat(settings, opened) or opened.st_nlink != 1:
                    raise ValueError("native settings changed while opening")
                data = stream.read(MAX_FILE_BYTES + 1)
        finally:
            os.close(directory)
    except OSError:
        raise ValueError("reasoning requires accessible .qwen/settings.json and .qwen/.env") from None
    if len(data) > MAX_FILE_BYTES:
        raise ValueError(f".qwen/settings.json exceeds {MAX_FILE_BYTES} bytes")
    try:
        model = _parse(data, "settings").get("model")
    except ValueError:
        raise ValueError("reasoning requires unambiguous JSON in .qwen/settings.json") from None
    if not isinstance(model, dict) or model.get("reasoningEffort") != "${QWEN_HANDOFF_REASONING_EFFORT}":
        raise ValueError("missing model.reasoningEffort placeholder in .qwen/settings.json")


def check_reasoning(profile, model, effort=None):
    """Call only after verifying this profile's checkout identity."""
    approved = profile.get("reasoning_effort_env")
    if not approved:
        raise ValueError("--reasoning-effort requires a project profile with reasoning_effort_env")
    if not model or model != profile.get("model"):
        raise ValueError("reasoning approval requires the configured profile model")
    if effort is not None and effort not in approved:
        raise ValueError("reasoning effort not approved by the project profile")
    check_reasoning_files(Path(profile["identity"]["root"]))


def load_user(*, require_tree=False) -> dict:
    """Validate optional user settings independently of any project selection."""
    home = Path.home().resolve()
    config = home / CONFIG_ROOT
    for path in (home / ".config", config):
        if not require_tree and _absent(path):
            return {}
        _check_dir(path, path.name, private=path == config)
    data = _read_file(config / USER_FILE, USER_FILE)
    return {} if data is None else _validate_user(_parse(data, USER_FILE), USER_FILE)


def load_profile(name):
    """Return the merged profile dict for ``name``; user values first, project values override."""
    _profile_name(name)
    home = Path.home().resolve()
    config = home / CONFIG_ROOT
    profile = load_user(require_tree=True)
    _check_dir(config / PROJECTS_DIR, f"{CONFIG_ROOT}/{PROJECTS_DIR}", private=True)
    label = f"{PROJECTS_DIR}/{name}.json"
    profile.pop("check_for_updates", None)
    project_data = _read_file(config / label, label)
    if project_data is None:
        raise _error(
            label, "file", "project profile is missing; create it with version 2 and an identity object"
        )
    project = _validate_project(_parse(project_data, label), label)
    profile.update(project)
    if "verification" in profile:
        profile["verification_source"] = "project" if "verification" in project else "user"
    return profile


INIT_USER = b'{"version": 1}\n'


def _absent(path):
    try:
        os.lstat(path)
    except FileNotFoundError:
        return True
    return False


def init_config(apply):
    """Validate the home config tree and return plan lines, creating the
    missing private directories and user.json only when ``apply`` is set.
    Existing files are never rewritten, so valid user settings keep bytes."""
    home = Path.home().resolve()
    config = home / CONFIG_ROOT
    plan = []
    for path, label, private in (
        (home / ".config", ".config", False),
        (config, CONFIG_ROOT, True),
        (config / PROJECTS_DIR, f"{CONFIG_ROOT}/{PROJECTS_DIR}", True),
    ):
        if _absent(path):
            plan.append((path, label, 0o700))
        else:
            _check_dir(path, label, private)
    user = config / USER_FILE
    data = _read_file(user, USER_FILE)
    if data is None:
        plan.append((user, f"{CONFIG_ROOT}/{USER_FILE}", 0o600))
    else:
        _validate_user(_parse(data, USER_FILE), USER_FILE)
    if not plan:
        return ["config tree is present and valid; nothing to do"]
    verb = "created" if apply else "would create"
    lines = [
        f"{verb} {label} as a {mode:04o} {'directory' if mode == 0o700 else 'file'}"
        + ("" if mode == 0o700 else f" containing {INIT_USER.decode().strip()}")
        for _, label, mode in plan
    ]
    if apply:
        for path, _, mode in plan:
            if mode == 0o700:
                path.mkdir(mode)
                _check_dir(path, path.name, private=True)
            else:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
                try:
                    os.fchmod(fd, mode)
                    if os.write(fd, INIT_USER) != len(INIT_USER):
                        raise ValueError("incomplete user.json initialization")
                finally:
                    os.close(fd)
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--init", action="store_true", help="validate and prepare the private config tree")
    parser.add_argument(
        "--apply", action="store_true", help="with --init, create missing directories and user.json"
    )
    args = parser.parse_args(argv)
    if not args.init:
        parser.error("--init is required; --apply alone does nothing")
    try:
        for line in init_config(args.apply):
            print(line)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: cannot write the config tree: {exc.strerror or exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Supervisor-only stable release notices. Never imported by the worker workflow."""

import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config
import runtime

SCRIPTS = Path(__file__).resolve().parent
WEEK_NS = 7 * 86400 * 10**9
REPO = "hirebrianm/qwen-handoff"
API = f"/repos/{REPO}/releases"
LIMIT = 64 * 1024
MEDIA_TYPE = "application/vnd.github+json"


def version(text: str) -> tuple[int, ...]:
    if not isinstance(text, str) or len(text) > 64 or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", text):
        raise ValueError("expected a stable version")
    numbers = tuple(map(int, text.split(".")))
    if ".".join(map(str, numbers)) != text:
        raise ValueError("ambiguous version")
    return numbers


def fetch() -> str:
    """One verified HTTPS GET. No redirects, credentials, archives or remote text in output."""
    import http.client
    import ssl
    from datetime import datetime, timezone

    client = http.client.HTTPSConnection("api.github.com", timeout=2, context=ssl.create_default_context())
    try:
        client.request(
            "GET",
            API + "/latest",
            headers={"User-Agent": "qwen-handoff", "Accept": MEDIA_TYPE},
        )
        with client.getresponse() as response:
            size = response.length
            if (
                response.status not in (200, 404)
                or len(response.headers.get_all("Content-Type", [])) != 1
                or response.headers.get_content_type() not in ("application/json", MEDIA_TYPE)
                or "Content-Encoding" in response.headers
                or len(response.headers.get_all("Transfer-Encoding", [])) != int(response.chunked)
                or len(response.headers.get_all("Content-Length", [])) != (0 if response.chunked else 1)
                or (
                    not response.chunked
                    and (size is None or not re.fullmatch(r"[0-9]+", response.headers["Content-Length"]))
                )
                or (size is not None and size > LIMIT)
            ):
                raise ValueError("unexpected response")
            data = response.read(LIMIT + 1)
            if len(data) > LIMIT or (size is not None and size != len(data)):
                raise ValueError("invalid response size")
            release = config._parse(data, "release")
            if response.status == 404:
                if (
                    release.get("message") == "Not Found"
                    and release.get("status", "404") == "404"
                    and release.keys() <= {"message", "status", "documentation_url"}
                ):
                    return ""
                raise ValueError("unknown resource")
            if "message" in release or "status" in release:
                raise ValueError("conflicting release status")
    finally:
        client.close()
    tag = release["tag_name"]
    if (
        release["draft"] is not False
        or release["prerelease"] is not False
        or not isinstance(tag, str)
        or not tag.startswith("v")
        or release["url"] != f"https://api.github.com{API}/{release['id']}"
        or type(release["id"]) is not int
        or release["id"] <= 0
    ):
        raise ValueError("unexpected release")
    published = datetime.strptime(release["published_at"], "%Y-%m-%dT%H:%M:%SZ")
    if (
        published.isoformat() + "Z" != release["published_at"]
        or published.replace(tzinfo=timezone.utc).timestamp() > time.time()
    ):
        raise ValueError("invalid publication time")
    version(tag[1:])
    return tag[1:]


def latest() -> str:
    """Bound DNS and the entire response, including a trickling peer, in one foreground child."""
    from urllib.request import getproxies

    if getproxies().keys() & {"http", "https", "all", "socks"}:
        raise ValueError("direct access unavailable")
    code = "import sys; sys.path.insert(0, sys.argv[1]); import updates; print(updates.fetch())"
    result = subprocess.run(  # noqa: S603 - fixed isolated interpreter and installed code
        [sys.executable, "-I", "-B", "-S", "-c", code, str(SCRIPTS)],
        env={},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=4,
        check=True,
    )
    if result.stdout == b"\n":
        return ""
    value = result.stdout.decode("ascii").removesuffix("\n")
    version(value)
    return value


@contextmanager
def locked_state():
    """Exclude competing checks without waiting or taking a checkout lock."""
    home = Path.home()
    if not home.is_absolute() or ".." in home.parts:
        raise ValueError("unknown home")
    config._check_dir(home, "home", private=False)
    folder = home / runtime.DEFAULT_BASE / "updates"
    runtime._safe_components(folder)
    for parent in (folder, *folder.parents):
        if not config._absent(parent / ".git") or not config._absent(parent / ".qwen-handoff.json"):
            raise ValueError("state inside a checkout or installation")
    runtime._private_dir(folder.parent)
    runtime._private_dir(folder)
    path = folder / "state.json"
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not os.path.samestat(os.fstat(fd), folder.lstat()):
            raise ValueError("state directory changed")
        data = config._read_file(path, "state")
        state: dict = {"attempt_ns": None, "announced": None}
        if data is not None:
            record = config._parse(data, "state")
            if record.keys() != state.keys() or record == state:
                raise ValueError("invalid state")
            state = record
        attempt, previous = state["attempt_ns"], state["announced"]
        if attempt is not None and (type(attempt) is not int or attempt <= 0):
            raise ValueError("invalid timestamp")
        if previous is not None:
            version(previous)
        yield path, state
    finally:
        os.close(fd)


def save(path: Path, state: dict) -> None:
    data = json.dumps(state).encode()
    handle, name = tempfile.mkstemp(dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(path)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
    if config._read_file(path, "state") != data:
        raise ValueError("state verification failed")


def announce(path: Path, state: dict, stable: str) -> bool:
    previous = state["announced"]
    if previous is not None and version(previous) >= version(stable):
        return False
    save(path, dict(state, announced=stable))
    return True


def automatic_release(current: tuple[int, ...]) -> str:
    if not config.load_user().get("check_for_updates", True):
        return ""
    with locked_state() as (path, state):
        now = time.time_ns()
        attempt = state["attempt_ns"]
        if now <= 0 or (attempt is not None and now - attempt < WEEK_NS):
            return ""
        # Commit before DNS so a failure or interruption also consumes the week.
        state["attempt_ns"] = now
        save(path, state)
        stable = latest()
        if stable and version(stable) > current and announce(path, state, stable):
            return stable
        return ""


def check(automatic: bool) -> str:
    installed = "unknown"
    try:
        raw = (SCRIPTS.parent / "VERSION").read_text(encoding="ascii").strip()
        if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+-[a-z0-9.]+", raw) and len(raw) <= 64:
            installed = f"v{raw}"
        current = version(raw)
        installed = f"v{raw}"
    except (OSError, ValueError):
        current = None

    prefix = f"Installed {installed} (source revision unverified)"
    try:
        if automatic:
            if current is None:
                return ""
            stable = automatic_release(current)
        else:
            stable = latest()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        return "" if automatic else f"{prefix} · Unable to determine latest stable release."
    if not stable:
        return "" if automatic else f"{prefix} · No published stable release visible (GitHub 404)."

    link = f"[Release notes](https://github.com/{REPO}/releases/tag/v{stable})"
    if automatic:
        return (
            f"🟡 Qwen Handoff v{stable} available · Installed {installed} · {link}\n"
            "Ask your AI coding assistant to review an upgrade when convenient."
        )
    warning = ""
    try:
        with locked_state() as (path, state):
            announce(path, state, stable)
    except (OSError, ValueError, RuntimeError):
        warning = " Notice history unavailable."
    target = version(stable)
    if current is None:
        status = "Unable to determine update availability"
    elif target > current:
        status = "Update available"
    elif target == current:
        status = "Current version"
    else:
        status = "Installed version ahead of stable"
    return f"{prefix} · Latest stable v{stable} · {status} · {link}{warning}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("automatic", "manual"))
    if message := check(parser.parse_args().mode == "automatic"):
        print(message)

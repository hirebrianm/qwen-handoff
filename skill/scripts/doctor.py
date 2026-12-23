"""Read-only preflight for a handoff checkout: python3 -I -B skill/scripts/doctor.py
[--profile NAME] [--model ID] [--launcher PATH] inside a trusted checkout. Exits nonzero
on missing requirements or a bad profile; absent validation commands are warnings only.
"""

import argparse
import subprocess as sp
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checkout
import config
import runtime
import validation

NOTE = (
    "client compatibility is not verified here; manually confirm stream-json output, "
    "partial message deltas, structured results, tool exclusions, workspace trust and "
    "any telemetry or verified output caps"
)


def _head(root):
    """Return (True, "") when HEAD exists, else (False, reason)."""
    try:
        git = checkout.trusted_git(root)
        proc = sp.run(  # noqa: S603 - reviewed argv, no shell
            [git, "rev-parse", "HEAD"],
            cwd=root,
            env=checkout.git_environment(),
            text=True,
            capture_output=True,
            timeout=checkout.TIMEOUT,
            check=False,
        )
    except ValueError as exc:
        return False, str(exc)
    except (sp.TimeoutExpired, OSError) as exc:
        return False, f"git cannot run: {exc}"
    return (True, "") if proc.returncode == 0 else (False, "no commit yet; make an initial commit")


def preflight(profile=None, model=None, launcher=None):
    """Yield (status, message) diagnostics for the checkout under the cwd."""
    try:
        identity = checkout.identify(Path.cwd())
        runtime.check_path(Path(identity["root"]))
    except (ValueError, OSError, RuntimeError) as exc:
        yield "fail", f"not a trusted Git checkout: {exc}"
        return
    root = Path(identity["root"])
    yield "ok", "checkout identity verified"
    ready, reason = _head(root)
    yield ("ok", "git HEAD exists") if ready else ("fail", f"git HEAD missing: {reason}")
    loaded = {}
    if profile is not None:
        if launcher is not None:
            yield "fail", "a profile owns launcher and validation commands; drop --launcher"
            return
        try:
            if checkout.touches_tree(Path.home().resolve() / config.CONFIG_ROOT, root):
                raise ValueError("configuration must be external to the checkout")
            loaded = config.load_profile(profile)
        except (ValueError, OSError, RuntimeError) as exc:
            yield "fail", f"external profile rejected: {exc}"
            return
        if loaded.get("identity") != identity:
            yield "fail", "profile identity does not match this checkout"
            return
        yield "ok", "external profile loaded; identity matches"
    effective = model if model is not None else loaded.get("model")
    yield (
        ("ok", "model supplied")
        if isinstance(effective, str) and effective.strip()
        else ("fail", "specify --model or --profile with a configured model")
    )
    try:
        runtime.executable(launcher if launcher is not None else loaded.get("launcher"), root=root)
        yield "ok", "launcher resolves"
    except (ValueError, OSError, RuntimeError):
        yield "fail", "launcher must be an absolute normalized executable file outside the checkout"
    try:
        runtime.native_settings(loaded.get("client_settings"), root)
        yield "ok", "native settings preflight passed. Review workspace instructions before launch"
    except (ValueError, OSError, RuntimeError) as exc:
        yield "fail", str(exc)
    commands = [*loaded.get("checks", []), *loaded.get("final_checks", [])]
    if "formatter" in loaded:
        try:
            tool = Path(runtime.executable(loaded["formatter"], root=root))
            if tool.name in ("make", "gmake") or any(tool.samefile(cmd[0]) for cmd in commands):
                raise ValueError
            yield "ok", "dedicated formatter resolves, verify explicit file scope at launch"
        except (ValueError, OSError, RuntimeError):
            yield "fail", "formatter requires a dedicated executable outside the checkout"
    if not commands:
        yield "warn", "no validation commands configured"
        return
    for number, command in enumerate(commands, 1):
        try:
            runtime.executable(command[0], root=root)
        except (ValueError, OSError, RuntimeError):
            yield ("fail", f"validation command {number} is not an executable file outside the checkout")
            break
    else:
        yield "ok", "all configured validation executables resolve"
        try:
            if validation.fast_enabled(commands):
                yield "ok", "fixed make_qa_fast available alongside mandatory make_qa"
        except ValueError as exc:
            yield "fail", str(exc)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--profile", help="named external project profile")
    parser.add_argument("--model", help="explicit model identifier")
    parser.add_argument("--launcher", help="absolute path to a trusted launcher")
    args = parser.parse_args(argv)
    results = list(preflight(args.profile, args.model, args.launcher))
    for status, message in results:
        print(f"{status}: {message}")
    print(f"note: {NOTE}")
    return 1 if any(status == "fail" for status, _ in results) else 0


if __name__ == "__main__":
    sys.exit(main())

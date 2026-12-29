"""Read-only preflight for a handoff checkout: python3 -I -B skill/scripts/doctor.py
[--profile NAME] [--model ID] [--launcher PATH] [--reasoning-effort VALUE] inside a trusted checkout. Exits nonzero
on missing requirements or a bad profile. Verification instructions are never executed.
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
    "partial message deltas, --append-system-prompt, structured results, native shell permissions, "
    "workspace trust and headless --max-wall-time support"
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


def preflight(profile=None, model=None, launcher=None, reasoning_effort=None):
    """Yield (status, message) diagnostics for the checkout under the cwd."""
    if issue := runtime.platform_issue():
        yield "fail", issue
        return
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
        for key in ("guidance", "user_guidance"):
            text = loaded.get(key, "").lower()
            if "mcp__scoped__" in text or "no shell" in text or "shell access is disabled" in text:
                yield "warn", f"review {key} for obsolete shell or QA server instructions"
    try:
        runtime.work_directory(identity, loaded.get("artifact_root"), create=False)
    except (ValueError, OSError, RuntimeError):
        yield "fail", "artifact root must be private, outside checkout and Git directories, without symlinks"
    effective = model if model is not None else loaded.get("model")
    yield (
        ("ok", "model supplied")
        if isinstance(effective, str) and effective.strip()
        else ("fail", "specify --model or --profile with a configured model")
    )
    if reasoning_effort is not None or "reasoning_effort_env" in loaded:
        try:
            config.check_reasoning(loaded, effective, reasoning_effort)
        except ValueError as exc:
            yield ("fail" if reasoning_effort is not None else "warn"), f"reasoning unavailable: {exc}"
        else:
            yield "ok", "approved efforts from least to most: " + ", ".join(loaded["reasoning_effort_env"])
            yield (
                "warn",
                "environment delivery only. Native defaults, conflicts and provider support unverified",
            )
    try:
        runtime.executable(launcher if launcher is not None else loaded.get("launcher"), root=root)
        yield "ok", "launcher resolves"
    except (ValueError, OSError, RuntimeError):
        yield "fail", "launcher must be an absolute normalized executable file outside the checkout"
    yield (
        "warn",
        "Qwen resolves native settings from the checkout root. Verify account, endpoint, hooks and access",
    )
    commands = [*loaded.get("checks", []), *loaded.get("final_checks", [])]
    try:
        legacy, text = validation.developer_plan(commands, loaded)
    except ValueError as exc:
        yield "fail", str(exc)
        return
    if legacy:
        yield "ok", "Qwen owns the legacy full Make command on every development attempt"
        if loaded.get("verification_source") == "project":
            yield (
                "warn",
                "project verification is inactive. To use it, remove full Make QA from checks and final_checks and review protect",
            )
    elif text:
        yield "ok", f"Qwen uses {loaded['verification_source']} verification for development"
    elif commands:
        yield "ok", "supervisor-only plan. No inherited worker verification"
    else:
        yield "warn", "no configured verification. Give Qwen an approved plan in the assignment"
    if any(command != legacy for command in commands):
        yield "ok", "the supervisor runs remaining commands after a ready report"
    if not commands:
        return
    for number, command in enumerate(commands, 1):
        try:
            runtime.executable(command[0], root=root)
        except (ValueError, OSError, RuntimeError):
            yield ("fail", f"validation command {number} is not an executable file outside the checkout")
            break
    else:
        yield "ok", "all configured validation executables resolve"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--profile", help="named external project profile")
    parser.add_argument("--model", help="explicit model identifier")
    parser.add_argument("--reasoning-effort", metavar="VALUE", help="require reasoning prerequisites")
    parser.add_argument("--launcher", help="absolute path to a trusted launcher")
    config.retired_options(parser)
    args = parser.parse_args(argv)
    results = list(preflight(args.profile, args.model, args.launcher, args.reasoning_effort))
    for status, message in results:
        print(f"{status}: {message}")
    print(f"note: {NOTE}")
    print(
        "note: Optional Qwen Code 0.32.0 tuning (unverified). Match contextWindowSize to served capacity. "
        "Review streamIdleTimeoutMs and provider support for extra_body.return_progress. "
        "See the project's docs/qwen-code.md before changing stream guards."
    )
    return 1 if any(status == "fail" for status, _ in results) else 0


if __name__ == "__main__":
    sys.exit(main())

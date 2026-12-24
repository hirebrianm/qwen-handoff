"""Passive read-only onboarding assessment for an unfamiliar checkout.

``python3 -I -B assess.py [DIRECTORY]`` prints a version 1 JSON object to
stdout: an identity-only profile proposal, root-level indicators, untrusted
validation hints and compatibility or trust risks. Nothing is executed from
the project, no client is launched, no configuration is written and the
checkout is never altered. The only subprocess is the read-only ``git
rev-parse`` plumbing inside ``checkout.identify``, which runs with a clean
environment, no hooks, and requires a trusted absolute PATH git; empty or
relative PATH values and repository-local git are refused. Indicators are
bounded to root-level names plus one level of CI workflow file names, and
``indicators.manifests`` is a flat inventory of root manifest file names:
entries are never grouped by language and their contents are never read.
Suggested argv vectors are derived only from observed plausible Makefile
targets; targets whose names imply modification (``fmt``, ``format``,
``build``, ``clean``, ``install``) are inventoried under
``indicators.make.modifying`` and never proposed. No language tool is
inferred. A checkout without a
Makefile yields no suggestions at all. A Makefile is parsed only when it is a
regular non-symlink file within the byte limit; symlinks, FIFOs and oversized
files are refused, never followed.
"""

import itertools
import json
import os
import re
import stat
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import checkout

MAX_MAKE_BYTES = 64 * 1024
MAX_WORKFLOWS = 50
PLAUSIBLE_TARGETS = (
    "test",
    "tests",
    "qa",
    "qa-fast",
    "check",
    "checks",
    "lint",
    "fmt-check",
    "vet",
)
# Names implying the target may modify the checkout or its environment:
# inventoried under indicators.make.modifying, never proposed as argv.
MODIFYING_TARGETS = ("fmt", "format", "build", "clean", "install")
TARGET = re.compile(r"(?m)^([A-Za-z0-9][A-Za-z0-9_.-]*):(?!=)")
INCLUDED = re.compile(r"(?m)^[ \t]*(?:-?include|sinclude)\b")
# Flat root-level filename inventory. No entry implies a language, a consumer
# tool or an approved vector, and no manifest is ever opened.
MANIFESTS = (
    "go.mod",
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "requirements.txt",
    "Pipfile",
    "package.json",
    "Cargo.toml",
    "Gemfile",
    "pom.xml",
    "build.gradle",
    "composer.json",
)
GUIDANCE = ("AGENTS.md", "CLAUDE.md", "GEMINI.md", "QWEN.md", "README.md")
FORMATTERS = (".editorconfig", ".golangci.yml", ".golangci.yaml", "rustfmt.toml", ".clang-format")
TEST_DIRS = ("tests", "test", "spec")
CI_FILES = (".gitlab-ci.yml", "Jenkinsfile", ".travis.yml")
WORKSPACE = (".vscode/settings.json", ".qwen/settings.json", ".devcontainer", ".gitmodules")


def _lstat(path):
    try:
        return os.lstat(path)
    except OSError:
        return None


def _read_makefile(path):
    """Return the Makefile text; refuse symlinks, FIFOs and oversized files."""
    info = _lstat(path)
    if info is not None and (stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode)):
        raise ValueError(f"refusing non-regular or symlinked Makefile: {path}")
    if info is None or info.st_size > MAX_MAKE_BYTES:
        raise ValueError(f"Makefile must be a regular file within {MAX_MAKE_BYTES} bytes")
    # O_NOFOLLOW refuses a symlink swapped in after lstat; O_NONBLOCK keeps a
    # swapped FIFO from stalling the open before fstat can reject it.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise ValueError(f"Makefile changed while opening: {path}")
        return handle.read(MAX_MAKE_BYTES + 1).decode("utf-8", "replace")


def _workflows(directory, risks):
    info = _lstat(os.path.join(directory, ".github"))
    if info is None or stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        if info is not None and stat.S_ISLNK(info.st_mode):
            risks.append("refusing symlinked .github directory")
        return []
    path = os.path.join(directory, ".github", "workflows")
    info = _lstat(path)
    if info is None:
        return []
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        risks.append(f"refusing non-directory or symlinked workflows directory: {path}")
        return []
    with os.scandir(path) as entries:
        names = sorted(e.name for e in itertools.islice(entries, MAX_WORKFLOWS + 1))
    if len(names) > MAX_WORKFLOWS:
        risks.append(f"more than {MAX_WORKFLOWS} CI workflow files; listing truncated")
    found = []
    for name in names[:MAX_WORKFLOWS]:
        entry = _lstat(os.path.join(path, name))
        if entry is None:
            continue
        if stat.S_ISREG(entry.st_mode):
            found.append(name)
        else:
            risks.append(f"refusing symlinked or non-regular workflow: {name}")
    return found


def _indicators(root, risks):
    indicators: dict = {
        "ci": {"files": [], "workflows": []},
        "make": {"present": False, "targets": [], "plausible": [], "modifying": []},
    }
    indicators["manifests"] = []
    for name in MANIFESTS:
        info = _lstat(os.path.join(root, name))
        if info is not None and stat.S_ISREG(info.st_mode):
            indicators["manifests"].append(name)
        elif info is not None:
            risks.append(f"refusing symlinked or non-regular manifest: {name}")
    for key, candidates in (("guidance", GUIDANCE), ("formatting", FORMATTERS)):
        indicators[key] = [
            n
            for n in candidates
            if (_i := _lstat(os.path.join(root, n))) is not None and stat.S_ISREG(_i.st_mode)
        ]
    indicators["tests"] = []
    for name in TEST_DIRS:
        info = _lstat(os.path.join(root, name))
        if info is not None and stat.S_ISDIR(info.st_mode):
            indicators["tests"].append(name)
        elif info is not None:
            risks.append(f"refusing symlinked or non-directory test path: {name}")
    indicators["ci"]["files"] = [
        n for n in CI_FILES if (_i := _lstat(os.path.join(root, n))) is not None and stat.S_ISREG(_i.st_mode)
    ]
    indicators["ci"]["workflows"] = _workflows(root, risks)
    makefile = os.path.join(root, "Makefile")
    if _lstat(makefile) is not None:
        indicators["make"]["present"] = True
        try:
            text = _read_makefile(makefile)
        except ValueError as exc:
            risks.append(str(exc))
        else:
            targets = [match.group(1) for match in TARGET.finditer(text)]
            indicators["make"]["targets"] = targets
            indicators["make"]["plausible"] = [t for t in dict.fromkeys(targets) if t in PLAUSIBLE_TARGETS]
            indicators["make"]["modifying"] = [t for t in dict.fromkeys(targets) if t in MODIFYING_TARGETS]
            if INCLUDED.search(text):
                risks.append(
                    "Makefile includes other makefiles; transitive make dependencies were not assessed"
                )
    return indicators


def _suggestions(indicators):
    argv = [["make", target] for target in indicators["make"]["plausible"]]
    return {
        "trusted": False,
        "note": (
            "Untrusted argv hints for supervisor review, derived only from "
            "the observed plausible Makefile targets. Never an executable "
            "approval. Target names do not imply safety, and this inventory "
            "is shallow: it lists root-level target names only and never "
            "inspects recipes or transitive effects. A checkout without a "
            "Makefile yields no vectors. Verify every tool and dependency "
            "before authorizing a command."
        ),
        "argv": argv,
    }


def _risks(root):
    risks = []
    for name in WORKSPACE:
        parent = Path(root) / Path(name).parent
        if parent.is_symlink():
            risks.append(f"refusing symlinked workspace path: {parent.name}")
            continue
        if _lstat(os.path.join(root, name)) is not None:
            risks.append(
                f"workspace configuration present: {name}; repository files cannot opt themselves into trust"
            )
    return risks


def assess(directory):
    """Return the version 1 assessment report for ``directory``."""
    given = os.path.realpath(directory)
    identity = checkout.identify(directory)
    root = identity["root"]
    if given != root and not given.startswith(root + os.sep):
        raise ValueError("reported checkout root does not contain the directory")
    risks = _risks(root)
    indicators = _indicators(root, risks)
    return {
        "version": 1,
        "identity": identity,
        "profile": {"version": 2, "identity": identity},
        "indicators": indicators,
        "suggestions": _suggestions(indicators),
        "risks": risks,
    }


def main(argv):
    if len(argv) > 2:
        print("usage: assess.py [DIRECTORY]", file=sys.stderr)
        return 2
    try:
        report = assess(argv[1] if len(argv) > 1 else os.getcwd())
    except (ValueError, OSError) as exc:
        print(f"assess: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

"""Development-only dispatcher. No implicit installation or persistent QA outputs."""

import ast
import difflib
import os
import re
import runpy
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if sys.version_info < (3, 10):  # noqa: UP036 - enforce runtime floor
    sys.exit("Python 3.10+ required")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import links  # noqa: E402 - isolated interpreter

HELP = {
    "build": "Check Python, payload and version (default)",
    "help": "Show this list",
    "check": "Compile runtime, tests and development tools in memory",
    "install-tools": "Provision pinned external QA environment (requires network)",
    "fmt": "Apply Ruff formatting",
    "fmt-check": "Check Ruff formatting",
    "lint": "Check correctness and style",
    "security": "Check Ruff security diagnostics",
    "typecheck": "Run mypy over all runtime scripts",
    "docs-lint": "Check public Markdown",
    "docs-fix-preview": "Preview Markdown fixes in disposable copies",
    "docs-links": "Check local links, anchors and assets offline",
    "whitespace-check": "Check index, workspace and CI change range",
    "test": "Run all isolated offline regressions",
    "test-profile": "Time tests and count direct subprocesses",
    "test-coverage": "Run isolated shards once and combine branch and CLI coverage",
    "test-gates": "Inject failures into a disposable copy of the QA inputs",
    "qa-fast": "Run all static checks and verify payload",
    "qa": "Run qa-fast then test-coverage once",
    "clean": "Remove bytecode for known Python modules only",
}
FAST = ("build", "whitespace-check", "fmt-check", "lint", "security", "typecheck", "docs-lint", "docs-links")
LOCK = ROOT / "tools" / "requirements.lock"


def run(*argv, capture=False, **kwargs):
    return subprocess.run(argv, check=True, stdout=subprocess.PIPE if capture else None, **kwargs).stdout  # noqa: S603


def sources():
    files = [Path("install.py")]
    for directory in ("skill/scripts", "tests", "tools"):
        files.extend(sorted(Path(directory).rglob("*.py")))
    for path in files:
        if path.resolve() != ROOT / path or not path.is_file() or path.stat().st_nlink != 1:
            sys.exit(f"Unsafe Python source {path}")
    return files


def build(syntax_only):
    for path in sources():
        source = path.read_bytes()
        ast.parse(source, filename=str(path), feature_version=(3, 10))
        compile(source, str(path), "exec")
    if syntax_only:
        return
    contract = runpy.run_path("install.py")
    names = contract["FILES"]
    payload = Path("skill")
    license_file = ROOT / "LICENSE"
    if (
        license_file.is_symlink()
        or not license_file.is_file()
        or license_file.stat().st_nlink != 1
        or contract["digest"](license_file) != contract["LICENSE_SHA256"]
        or (payload / "LICENSE").exists()
    ):
        sys.exit("Invalid Apache License 2.0 payload")
    found = {"LICENSE"}
    for path in payload.rglob("*"):
        if path.is_symlink() or payload.is_symlink():
            sys.exit(f"Unsafe payload path {path}")
        if not path.is_dir() and "__pycache__" not in path.parts:
            if (
                not path.is_file()
                or path.stat().st_nlink != 1
                or not 0 < path.stat().st_size <= contract["MAX_SIZE"]
            ):
                sys.exit(f"Invalid payload file {path}")
            found.add(str(path.relative_to(payload)))
    if len(names) != len(found) or set(names) != found:
        sys.exit(f"Installer payload mismatch: {sorted(set(names) ^ found)}")
    version = (payload / contract["VERSION_FILE"]).read_text().strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[a-z0-9.]+)?", version):
        sys.exit("Invalid skill version")
    for doc in ("README.md", "docs/cli.md"):
        if f"version {version}." not in Path(doc).read_text().lower():
            sys.exit(f"Version mismatch in {doc}, expected {version}")


def environment():
    default = Path.home() / ".cache/qwen-handoff/qa-v1"
    path = Path(os.environ.get("QA_ENV", default))
    if (
        not path.is_absolute()
        or ".." in path.parts
        or path.is_symlink()
        or path.resolve().is_relative_to(ROOT)
        or {".codex", ".git", ".qwen", ".agents"} & set(path.resolve().parts)
    ):
        sys.exit("Set QA_ENV to a private absolute directory outside the checkout and metadata")
    return path.resolve()


def install():
    if sys.version_info < (3, 11):
        sys.exit("Use Python 3.11+ with venv for development tools")
    path = environment()
    if not path.exists():
        path.mkdir(mode=0o700, parents=True)
        run(sys.executable, "-I", "-m", "venv", path)
    if (
        not (path / "pyvenv.cfg").is_file()
        or path.stat().st_uid != os.getuid()
        or path.stat().st_mode & 0o022
    ):
        sys.exit("Expected an owned private QA_ENV virtual environment")
    run(
        path / "bin/python",
        "-I",
        "-m",
        "pip",
        "--isolated",
        "install",
        "--disable-pip-version-check",
        "--no-cache-dir",
        "--only-binary=:all:",
        "--require-virtualenv",
        "-r",
        LOCK,
    )


def tools():
    folder = environment() / "bin"
    program = """from importlib.metadata import version, PackageNotFoundError
import sys
for spec in sys.argv[1:]:
    name, pin = spec.split("==")
    try:
        if version(name) == pin:
            continue
    except PackageNotFoundError:
        pass
    sys.exit("Missing or outdated " + spec)
"""
    try:
        run(folder / "python", "-I", "-B", "-c", program, *LOCK.read_text().splitlines())
    except (OSError, subprocess.CalledProcessError):
        sys.exit("Run make install-tools with Python 3.11+ and check QA_ENV")
    return folder


def whitespace():
    for args in ([], ["--cached"]):
        run("git", "diff", "--check", *args)
    new = run("git", "ls-files", "-zo", "--exclude-standard", capture=True)
    for name in new.split(b"\0"):
        if name:
            path = Path(os.fsdecode(name))
            if path.is_file() and not path.is_symlink() and links.public(path):
                try:
                    run("git", "diff", "--check", "--no-index", os.devnull, path)
                except subprocess.CalledProcessError as exc:
                    if exc.returncode != 1:  # no-index reports ordinary differences as 1
                        raise
    base = (
        os.getenv("QA_BASE")
        or os.getenv("CI_MERGE_REQUEST_DIFF_BASE_SHA")
        or os.getenv("CI_COMMIT_BEFORE_SHA")
    )
    if not base and not os.getenv("CI"):
        return
    if not base or not base.strip("0"):
        # Initial push or manual run without a comparison. Check every committed line.
        base = run("git", "hash-object", "-t", "tree", "--stdin", input=b"", capture=True).decode().strip()
    elif not re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", base):
        sys.exit("QA_BASE must be a full Git object ID")
    try:
        run("git", "diff", "--check", base, "HEAD")
    except subprocess.CalledProcessError:
        sys.exit("Check whitespace and ensure the comparison commit is present (fetch full history)")


def markdown(target, folder, scratch):
    files = links.inventory()
    docs = sorted(path for path in files if path.suffix.lower() in {".md", ".markdown"})
    if target == "docs-links":
        links.check(files, docs)
        return
    preview = target == "docs-fix-preview"
    if preview:
        for path in docs:
            copy = scratch / path
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(path.read_bytes())
    try:
        run(
            folder / "pymarkdown",
            "--strict-config",
            "-c",
            ROOT / ".pymarkdown.json",
            "fix" if preview else "scan",
            *["./" + str(path) for path in docs],
            cwd=scratch if preview else ROOT,
        )
    except subprocess.CalledProcessError as exc:
        # The pinned PyMarkdown reports FIXED_AT_LEAST_ONE_FILE as 3.
        if not preview or exc.returncode != 3:
            raise
    if preview:
        for path in docs:
            sys.stdout.writelines(
                difflib.unified_diff(
                    path.read_text().splitlines(True),
                    (scratch / path).read_text().splitlines(True),
                    str(path),
                    str(path),
                )
            )


def step(target, folder, scratch):
    if target in ("build", "check"):
        build(target == "check")
    elif target == "whitespace-check":
        whitespace()
    elif target in ("fmt", "fmt-check", "lint", "security"):
        args = {
            "fmt": ["format"],
            "fmt-check": ["format", "--check"],
            "lint": ["check", "--no-fix"],
            "security": ["check", "--no-fix", "--select", "S"],
        }[target]
        run(folder / "ruff", *args, "--no-cache", *sources())
    elif target == "typecheck":
        run(folder / "mypy", "--cache-dir", scratch / "mypy", "skill/scripts")
    elif target.startswith("docs-"):
        markdown(target, folder, scratch)
    elif target in ("test", "test-coverage"):
        python = sys.executable if target == "test" else folder / "python"
        run(python, "-I", "-B", "tools/measure.py", scratch, target)
    elif target == "test-gates":
        run(folder / "python", "-I", "-B", "tools/gates.py", scratch)
    elif target == "test-profile":
        run(sys.executable, "-I", "-B", "tests/offline.py", "--profile")
    else:
        raise ValueError(f"unknown target {target}")


def main(target):
    if target == "help":
        for name, description in HELP.items():
            print(f"make {name:22} {description}")
        return
    if target == "install-tools":
        install()
        return
    if target == "clean":
        for path in sources():
            cache = path.parent / "__pycache__"
            if not cache.is_symlink():
                for item in cache.glob(f"{path.stem}.cpython-*.pyc"):
                    if re.fullmatch(r"cpython-\d+t?(?:\.opt-\d+)?\.pyc", item.name[len(path.stem) + 1 :]):
                        item.unlink()
        return
    start = time.monotonic()
    steps = (
        FAST + (("test-coverage",) if target == "qa" else ()) if target in ("qa", "qa-fast") else (target,)
    )
    folder = None
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        scratch = Path(tmp).resolve()
        os.environ.update(TMPDIR=str(scratch), PYTHONDONTWRITEBYTECODE="1", XDG_CACHE_HOME=str(scratch))
        for name in steps:
            before = time.monotonic()
            if (
                name
                not in {
                    "build",
                    "check",
                    "whitespace-check",
                    "docs-links",
                    "test",
                    "test-profile",
                }
                and folder is None
            ):
                folder = tools()
            try:
                step(name, folder, scratch)
            except (subprocess.CalledProcessError, OSError) as exc:
                sys.exit(f"{name} failed, check diagnostics above ({str(exc)[:180]})")
            print(f"{name} passed in {time.monotonic() - before:.3f}s", flush=True)
    if len(steps) > 1:
        print(f"{target} passed in {time.monotonic() - start:.3f}s")


if __name__ == "__main__":
    main(sys.argv[1])

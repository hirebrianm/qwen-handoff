"""Fault injection against the real QA dispatcher in an isolated source copy."""

import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import links

root = Path(sys.argv[1]) / "gate fixtures"
for path in links.inventory():
    dest = root / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, dest)
subprocess.run(["git", "init", "-q"], cwd=root, check=True)  # noqa: S603,S607 - curated PATH


def exercise(target, expected="", *, success=False):
    result = subprocess.run(  # noqa: S603 - fixed isolated test dispatcher
        [sys.executable, "-I", "-B", "tools/qa.py", target],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if (result.returncode == 0) != success or expected not in result.stdout:
        sys.exit(f"Unexpected {target} result: {result.stdout[-1200:]}")
    print(target, expected or "positive control")


def inject(path, text, target, expected):
    file = root / path
    original = file.read_bytes()
    file.write_text(text)
    exercise(target, expected)
    file.write_bytes(original)


inject("install.py", "print(unknown_name)\n", "lint", "F821")
config = root / "pyproject.toml"
original_config = config.read_text()
config.write_text(original_config.replace("[tool.ruff]", "[tool.ruff]\nfix = true"))
probe = root / "tests/probe.py"
probe.write_text("import os\n")
exercise("lint", "F401")
if probe.read_text() != "import os\n":
    sys.exit("lint modified a source")
probe.unlink()
config.write_text(original_config)
inject("skill/scripts/doctor.py", "n: int = 'x'\n", "typecheck", "Incompatible types")
inject("skill/VERSION", "bad", "build", "Invalid skill version")
(root / "skill" / "extra").write_text("extra")
exercise("build", "Installer payload mismatch")
(root / "skill" / "extra").unlink()
doc = root / "space here.md"
doc.write_text("# Sample\n\n## Again\n\n## Again\n")
case = root / "links.md"
case.write_text(r"""# Valid

[one](space%20here.md#again-1) [two](space\ here.md#again)
[three](<space here.md#sample>) [outside](https://invalid.example)
`[code](absent.md)`

~~~md
[bad](missing.md)
~~~
""")
(root / ".local").mkdir()
(root / ".local/private.md").write_text("[broken](absent)")
exercise("docs-links", success=True)
for url in ("unknown.md", "space%20here.md#missing", "../links.md", ".local/private.md"):
    case.write_text(f"[bad]({url})")
    exercise("docs-links", "unresolved local link")
case.write_text("[multi\nline](broken.md)")
exercise("docs-links", "unresolved local link")
case.write_text("# A\n\n" + "word " * 30 + "end\n")
exercise("docs-lint", "MD013")
case.write_text("# A\n\n```text\n" + "word " * 30 + "end\n```\n")
doc.unlink()
exercise("docs-lint", success=True)
case.write_text("# X\n\ntext     \n")
original = case.read_bytes()
exercise("docs-fix-preview", "--- links.md", success=True)
if case.read_bytes() != original:
    sys.exit("preview modified a source")
case.write_text("# X  \n")
exercise("whitespace-check", "trailing whitespace")
for path in (root / "tests").glob("test_*.py"):
    path.unlink()
(root / "tests/test_failure.py").write_text(
    "import unittest\nclass Failure(unittest.TestCase):\n    def test_fail(self): self.fail('intentional')\n"
)
exercise("test", "FAILED (failures=1)")

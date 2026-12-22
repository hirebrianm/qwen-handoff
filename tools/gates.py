"""Fault injection against the real QA dispatcher in an isolated source copy."""

import json
import re
import shutil
import string
import subprocess
import sys
from itertools import product
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import image
import links


def routes(parent):
    """Check first-match ordering with synthetic outcomes for the shared predicates."""
    maintenance = parent["include"][0]["rules"]
    if parent[".planner"]["rules"] != maintenance or parent["test-candidate"]["rules"] != maintenance:
        sys.exit("Inconsistent publication and verification rules")
    bootstrap, refresh, publisher = [rule["if"] for rule in maintenance]
    if publisher != parent["build-qa"]["rules"][-1]["if"]:
        sys.exit("Builder and planner must agree on publisher eligibility")
    changes = maintenance[-1]["changes"]
    if tuple(changes["paths"]) != image.INPUTS:
        sys.exit("Build keys and change rules disagree")
    missing = parent["qa"]["rules"][-2]["if"]

    def selected(rules, facts, differs):
        for rule in rules:
            if "if" in rule and not facts[rule["if"]]:
                continue
            if "changes" in rule and (rule["changes"] != changes or not differs):
                continue
            return rule.get("when") != "never"
        return False

    for trusted, changed, absent, action in product(
        (True, False), (True, False), (True, False), ("auto", "bootstrap", "refresh")
    ):
        outcomes = {
            bootstrap: action == "bootstrap",
            refresh: trusted and action == "refresh",
            publisher: trusted,
            missing: absent,
        }

        if action == "bootstrap":
            expected = "bootstrap-qa"
        elif trusted and (changed or action == "refresh"):
            expected = "maintenance"
        else:
            expected = "bootstrap-qa" if changed or absent else "qa"
        jobs = {job: parent[job]["rules"] for job in ("qa", "bootstrap-qa")}
        jobs["maintenance"] = maintenance
        if [job for job, rules in jobs.items() if selected(rules, outcomes, changed)] != [expected]:
            sys.exit(f"Unexpected pipeline route for {action}, expected {expected}")


def pipeline():
    """Exercise the real parent, local include and both generated child shapes offline."""
    parent = yaml.safe_load(Path(".gitlab-ci.yml").read_text())
    include = parent["include"][0]["local"].removeprefix("/")
    if include not in image.INPUTS:
        sys.exit("Builder job missing from image key")
    parent.update(yaml.safe_load(Path(include).read_text()))
    routes(parent)
    stages = [parent[name]["stage"] for name in ("resolve-qa", "build-qa", "select-qa", "test-candidate")]
    trigger = parent["test-candidate"]["trigger"]
    if stages != parent["stages"] or trigger["strategy"] != "mirror":
        sys.exit("Unexpected QA dependency order or status propagation")
    if trigger["include"] != [{"job": "select-qa", "artifact": "qa-child.yml"}]:
        sys.exit("QA must consume the selected child")
    base = Path("Dockerfile.qa").read_text().splitlines()[0].removeprefix("FROM ")
    if base != parent[".planner"]["image"]:
        sys.exit("Review the planner base alongside the QA image")
    registry = "registry.example.invalid:5050/group/project"
    direct = parent["qa"]
    pulled = string.Template(direct["image"]["name"]).substitute(CI_REGISTRY_IMAGE=registry)
    if not re.fullmatch(re.escape(registry) + "/qa@" + image.DIGEST.pattern, pulled):
        sys.exit("Direct QA requires a literal digest")
    if direct["script"][-1] != "make qa" or parent["bootstrap-qa"]["image"] != base:
        sys.exit("Unexpected direct or bootstrap job")
    for digest in (None, "sha256:" + "a" * 64):
        child = yaml.safe_load(json.dumps(image.child({}, base, digest)))["qa"]
        expanded = string.Template(child["image"]).substitute(CI_REGISTRY_IMAGE=registry)
        expected = registry + "/qa@" + digest if digest else base
        if expanded != expected or child["script"][-1] != "make qa":
            sys.exit("Unexpected child image or QA command")
    print("QA routes, job ordering, child selection and simulated image expansion passed")


pipeline()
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
inject("LICENSE", "truncated", "build", "Invalid Apache License 2.0 payload")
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
exercise("test-coverage", "FAILED (failures=1)")

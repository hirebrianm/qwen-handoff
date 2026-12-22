"""Run discovery with a disposable home, Git environment and tool path."""

import argparse
import os
import shlex
import shutil
import sys
import tempfile
import unittest
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--integration-go", action="store_true")
    args = parser.parse_args()
    # Name the active test in CI even if the runner stops before the summary.
    verbosity = 2 if os.environ.get("CI") else 1
    tests = Path(__file__).resolve().parent
    sys.path.insert(0, str(tests.parent / "skill" / "scripts"))
    # A launcher can put TMPDIR inside protected client metadata. Keep
    # synthetic checkouts outside those paths without relaxing search rules.
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        base = Path(tmp).resolve()
        tools = base / "bin"
        tools.mkdir()
        names = ["git", "rg", "make"]
        if args.integration_go:
            names.append("gofmt")
        else:
            formatter = tools / "gofmt"
            script = """import sys
from pathlib import Path
if sys.argv[1:] != ["-s", "-w", "one.go"]:
    sys.exit("unexpected format arguments")
target = Path("one.go")
if target.read_text() != "package  demo\\n":
    sys.exit("invalid fixture input")
target.write_text("package demo\\n")
"""
            formatter.write_text(
                "#!/bin/sh\nexec " + shlex.join([sys.executable, "-I", "-B", "-c", script]) + ' "$@"\n'
            )
            formatter.chmod(0o700)
        for name in names:
            binary = shutil.which(name)
            if not binary:
                sys.exit(f"Offline tests require {name} on PATH")
            (tools / name).symlink_to(Path(binary).absolute())
        os.environ.clear()
        os.environ.update(
            HOME=str(base), PATH=str(tools), TMPDIR=str(base), GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL=""
        )
        tempfile.tempdir = str(base)
        if args.integration_go:
            sys.path.insert(0, str(tests))
            suite = unittest.defaultTestLoader.loadTestsFromName(
                "test_scoped_search.DeveloperQATest.test_stdio_formats_only_declared_files_before_qa"
            )
        else:
            suite = unittest.defaultTestLoader.discover(str(tests))
        if not suite.countTestCases():
            sys.exit("No offline tests found")
        return not unittest.TextTestRunner(verbosity=verbosity).run(suite).wasSuccessful()


if __name__ == "__main__":
    sys.exit(main())

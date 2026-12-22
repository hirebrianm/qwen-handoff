"""Run discovery with a disposable home, Git environment and tool path."""
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest


def main():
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
        for name in ("git", "rg", "make", "gofmt"):
            binary = shutil.which(name)
            if not binary:
                sys.exit(f"Offline tests require {name} on PATH")
            (tools / name).symlink_to(Path(binary).absolute())
        os.environ.clear()
        os.environ.update(HOME=str(base), PATH=str(tools), TMPDIR=str(base),
                          GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="")
        tempfile.tempdir = str(base)
        suite = unittest.defaultTestLoader.discover(str(tests))
        if not suite.countTestCases():
            sys.exit("No offline tests found")
        return not unittest.TextTestRunner(verbosity=verbosity).run(suite).wasSuccessful()


if __name__ == "__main__":
    sys.exit(main())

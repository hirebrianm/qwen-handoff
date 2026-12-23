"""Copy a pristine committed Git fixture per test. Never share an index, inode or object store."""

import shutil
import subprocess
import tempfile
import unittest
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=2)
def _template(with_file):
    # The offline driver's TemporaryDirectory owns the template until this interpreter exits.
    path = Path(tempfile.mkdtemp(prefix="git-template-"))

    def git(*argv):
        subprocess.run(["git", *argv], cwd=path, check=True)

    git("init", "-q", "-b", "main")
    if with_file:
        (path / "example.py").write_text("value = 1\n")
        git("add", "example.py")
    # Keep a detached maintenance job from changing the template during copytree.
    git(
        "-c",
        "maintenance.auto=false",
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "--allow-empty",
        "-qm",
        "fixture",
    )
    return path


def initialize(path, *, with_file=False):
    shutil.copytree(_template(with_file), path, dirs_exist_ok=True)


class FixtureTest(unittest.TestCase):
    def test_copies_have_independent_files_and_object_stores(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp) / "one", Path(tmp) / "two"
            initialize(first, with_file=True)
            initialize(second, with_file=True)
            for source in first.rglob("*"):
                if source.is_file():
                    other = second / source.relative_to(first)
                    self.assertFalse(source.samefile(other))
                    self.assertEqual(source.read_bytes(), other.read_bytes())
            (first / ".git/index").write_bytes(b"interrupted")
            (first / "example.py").write_text("modified")
            self.assertEqual((second / "example.py").read_text(), "value = 1\n")
            self.assertEqual(subprocess.check_output(["git", "status", "--porcelain"], cwd=second), b"")

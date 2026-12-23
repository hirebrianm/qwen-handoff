"""Real working files and a separate operator journal in every test."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import checkout
import edits
import scoped_search as scope
import test_repos
import workspace


class Safety(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.repo = self.base / "tree"
        test_repos.initialize(self.repo, with_file=True)
        self.batch = self.base / "batch"
        self.batch.mkdir(mode=0o700)
        self.journal = self.batch / "recovery"
        self.file = self.repo / "example.py"
        self.log = self.batch / "attempt.jsonl"
        self.bind, self.revision = checkout.observe(self.repo)

    def begin(self, *names):
        names = list(names or ("example.py",))
        self.policy = dict(reads=names, edits=names, protect=[], recovery=str(self.journal))
        edits.prepare(self.repo, self.journal, names, self.bind, self.revision, workspace.snapshot(self.repo))

    def write(self, text, **kw):
        name = kw.pop("name", "example.py")
        return scope.file_tool(self.repo, self.policy, dict(path=name, text=text, **kw), write=True)

    def recover(self, apply=False, name="example.py"):
        return edits.restore(self.repo, self.batch, name, apply)

    def test_incident_and_private_recovery(self):
        line = b"preserve invariant and ordering\n"
        data = line * 1023
        original = data + b"x" * (36792 - len(data)) + b"\n"
        self.assertEqual((len(original), original.count(b"\n")), (36793, 1024))
        self.file.write_bytes(original)
        self.begin()
        for args in (
            {},
            {"operation": "replace"},
            {"old": original.decode()},
            {"old": original.decode().rstrip()},
        ):
            with self.assertRaises(edits.Refusal):
                self.write("wrong\n", **args)
            self.assertEqual(self.file.read_bytes(), original)
        self.write("addition\n", operation="append")
        self.assertEqual(self.file.read_bytes(), original + b"addition\n")
        self.assertFalse(edits.review(self.repo, self.journal, [self.file.name]))
        self.policy["replace"] = [self.file.name]
        self.write("approved\n", operation="replace")
        self.assertTrue(edits.review(self.repo, self.journal, [self.file.name]))
        self.assertIn("Would restore", self.recover())
        self.assertEqual(self.file.read_bytes(), b"approved\n")
        self.recover(True)
        self.assertEqual(self.file.read_bytes(), original)
        self.assertIn("Already", self.recover(True))
        for path in self.journal.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_staged_unstaged_and_untracked_cli(self):
        self.file.write_bytes(b"staged\n")
        subprocess.run(["git", "add", "example.py"], cwd=self.repo, check=True)
        index = (self.repo / ".git/index").read_bytes()
        self.file.write_bytes("local\r\nπ invariant\r\n".encode())
        self.file.chmod(0o750)
        other = self.repo / "extra"
        other.write_bytes(b"preserve")
        self.begin("example.py", "extra", "new")
        self.write("new\nline", old="local")
        self.assertEqual(self.file.read_bytes(), "new\r\nline\r\nπ invariant\r\n".encode())
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o750)
        self.write(" this", name="extra", operation="append")
        self.write("fresh", name="new")
        self.assertIn("Would remove", self.recover(name="new"))
        self.recover(True, "new")
        self.assertFalse((self.repo / "new").exists())
        self.recover(True, "extra")
        self.assertEqual(other.read_bytes(), b"preserve")
        cmd = [sys.executable, "-IB", edits.__file__, self.batch, "example.py"]
        self.assertIn(b"Would restore", subprocess.check_output(cmd, cwd=self.repo))
        subprocess.run([*cmd, "--apply"], cwd=self.repo, check=True, capture_output=True)
        self.assertEqual(self.file.read_bytes(), "local\r\nπ invariant\r\n".encode())
        self.assertEqual((self.repo / ".git/index").read_bytes(), index)
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o750)

    def test_concurrent_changes_at_publication(self):
        self.begin()
        check = edits.recheck

        def race(*args):
            self.file.write_text("concurrent\n")
            check(*args)

        with patch.object(edits, "recheck", race), self.assertRaises(edits.Refusal):
            self.write("2", old="1")
        self.assertEqual(self.file.read_text(), "concurrent\n")
        with self.assertRaises(edits.Refusal):
            self.recover(True)
        self.assertFalse(list(self.repo.glob(".handoff-*")))

    def test_same_bytes_new_inode_and_intervening_edit(self):
        self.begin()
        self.write("2", old="1")
        other = self.repo / "newer"
        other.write_bytes(self.file.read_bytes())
        other.replace(self.file)
        with self.assertRaises(edits.Refusal):
            self.write("3", old="2")
        with self.assertRaises(edits.Refusal):
            self.recover(True)
        self.file.write_text("unrelated\n")
        cmd = [sys.executable, "-IB", edits.__file__, self.batch, "example.py", "--apply"]
        r = subprocess.run(cmd, cwd=self.repo, capture_output=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn(b"unrelated", r.stderr)
        self.assertEqual(self.file.read_text(), "unrelated\n")

    def test_create_collision_without_overwrite(self):
        self.begin("new")
        link = os.link

        def race(*args, **kwargs):
            (self.repo / "new").write_text("foreign")
            link(*args, **kwargs)

        with patch.object(edits.os, "link", race), self.assertRaises(FileExistsError):
            self.write("proposed", name="new")
        self.assertEqual((self.repo / "new").read_text(), "foreign")
        with self.assertRaises(edits.Refusal):
            self.recover(True, "new")

    def test_recovery_failure_and_limits(self):
        original = self.file.read_bytes()
        with self.assertRaises(ValueError):
            self.begin(*map(str, range(129)))
        with patch.object(edits, "MAX_BATCH", 2), self.assertRaises(ValueError):
            self.begin()
        self.journal.rmdir()
        with patch.object(edits.os, "fsync", side_effect=OSError), self.assertRaises(OSError):
            self.begin()
        self.assertEqual(self.file.read_bytes(), original)

    def test_tampered_or_missing_image(self):
        self.begin()
        image = next(self.journal.glob("*.before"))
        image.chmod(0o644)
        with self.assertRaises(ValueError):
            self.write("2", old="1")
        image.chmod(0o600)
        image.write_bytes(b"other")
        with self.assertRaises(ValueError):
            self.write("2", old="1")
        image.unlink()
        with self.assertRaises(FileNotFoundError):
            self.write("2", old="1")
        self.assertEqual(self.file.read_bytes(), b"value = 1\n")

    def test_interruption_before_and_after_rename(self):
        self.begin()
        original = self.file.read_bytes()
        with patch.object(edits, "record", side_effect=OSError), self.assertRaises(OSError):
            self.write("2", old="1")
        self.assertEqual(self.file.read_bytes(), original)
        save = edits.record

        def stop(path, entry):
            if "pending" not in entry:
                raise KeyboardInterrupt
            save(path, entry)

        with patch.object(edits, "record", stop), self.assertRaises(KeyboardInterrupt):
            self.write("2", old="1")
        self.assertEqual(self.file.read_text(), "value = 2\n")
        with self.assertRaises(edits.Refusal):
            self.write("3", old="2")
        self.recover(True)
        self.assertEqual(self.file.read_bytes(), original)

    def test_deletions_accumulate_and_additions_do_not(self):
        chunks = [str(n) * 32 for n in range(6)]
        self.file.write_text("".join(chunks))
        self.begin()
        self.write(chunks[0] + "more" * 100, old=chunks[0])
        for i in range(1, 5):
            self.write("", old=chunks[i])
            self.assertEqual(edits.review(self.repo, self.journal, ["example.py"]), i >= 3)
        self.recover(True)
        self.assertEqual(self.file.read_text(), "".join(chunks))

    def test_small_file_rewritten_in_chunks(self):
        self.file.write_text("abcdefgh")
        self.begin()
        self.write("ABC", old="abc")
        self.write("more", operation="append")
        self.assertFalse(edits.review(self.repo, self.journal, ["example.py"]))
        self.write("DEF", old="def")
        self.assertTrue(edits.review(self.repo, self.journal, ["example.py"]))
        self.recover(True)
        self.assertEqual(self.file.read_text(), "abcdefgh")

    def format_once(self, data):
        inputs = edits.format_inputs(self.repo, self.journal, [self.file.name], workspace.snapshot(self.repo))
        self.file.write_bytes(data)
        outputs = edits.format_outputs(self.repo, inputs)
        edits.formatted(self.repo, self.journal, inputs, outputs, workspace.snapshot(self.repo))
        return edits.state(self.journal, self.file.name)[1]

    def test_formatter_counts_each_loss_once_and_keeps_review_sticky(self):
        self.file.write_bytes(b"abcdefgh")
        self.begin()
        first = self.format_once(b"ABCdefgh")
        self.assertFalse(first["review"])
        self.assertEqual(first["removed"], 3)
        same = self.format_once(b"ABCdefgh")
        self.assertEqual((same["removed"], same["loss_events"]), (3, 1))
        self.assertFalse(same["review"])
        second = self.format_once(b"ABCDEFgh")
        self.assertEqual((second["removed"], second["loss_events"]), (6, 2))
        self.assertTrue(second["review"])
        self.assertTrue(self.format_once(b"abcdefgh")["review"])
        self.assertTrue(edits.review(self.repo, self.journal, [self.file.name]))

    def test_formatter_accumulates_with_scoped_write(self):
        self.file.write_bytes(b"abcdefgh")
        self.begin()
        self.write("ABC", old="abc")
        self.assertTrue(self.format_once(b"ABCDEFgh")["review"])
        self.recover(True)
        self.assertEqual(self.file.read_bytes(), b"abcdefgh")

    def test_formatter_below_quarter_of_small_file_needs_review(self):
        self.file.write_bytes(b"abcdefgh")
        self.begin()
        self.assertTrue(self.format_once(b"a")["review"])
        self.assertIn("Would restore", self.recover())

    def test_formatter_refuses_unexplained_pre_launch_change(self):
        self.begin()
        before = workspace.snapshot(self.repo)
        self.file.write_text("other writer")
        for snapshot in (before, workspace.snapshot(self.repo)):
            with self.assertRaises(edits.Refusal):
                edits.format_inputs(self.repo, self.journal, [self.file.name], snapshot)
        with self.assertRaises(edits.Refusal):
            self.recover(True)

    def test_formatter_output_race_refuses_all_targets(self):
        other = self.repo / "second"
        other.write_text("keep")
        names = [self.file.name, other.name]
        self.begin(*names)
        inputs = edits.format_inputs(self.repo, self.journal, names, workspace.snapshot(self.repo))
        self.file.write_text("first formatted")
        other.write_text("second formatted")
        outputs = edits.format_outputs(self.repo, inputs)
        checked = workspace.snapshot(self.repo)
        other.write_text("later external edit")
        for snapshot in (checked, workspace.snapshot(self.repo)):
            with self.assertRaises(edits.Refusal):
                edits.formatted(self.repo, self.journal, inputs, outputs, snapshot)
        for name in names:
            with self.assertRaises(edits.Refusal):
                self.recover(True, name)
        self.assertEqual(other.read_text(), "later external edit")

    def test_hardlink_and_symlink_refused_after_grant(self):
        self.begin()
        other = self.repo / "other"
        os.link(self.file, other)
        with self.assertRaises(ValueError):
            self.write("new", old="1")
        self.file.unlink()
        self.file.symlink_to(other)
        with self.assertRaises(ValueError):
            self.recover(True)
        self.assertEqual(other.read_text(), "value = 1\n")

    def test_unsupported_permissions_and_content(self):
        for data in (b"\xff", b"x\0y", b"a\rb", b"a\r\nb\n", b"x" * (edits.LIMIT + 1)):
            with self.assertRaises(edits.Refusal):
                edits.decode(data)
        self.file.chmod(0o400)
        with self.assertRaises(edits.Refusal):
            self.begin()

    def test_bounded_private_metrics(self):
        self.begin()

        def request(tool, **args):
            params = dict(name=tool, arguments=args)
            return scope.respond(
                dict(method="tools/call", params=params), self.repo, [], self.log, access=self.policy
            )

        for _ in range(2):
            request("read", path=self.file.name)
        for name in ("wrong", "credential-canary"):
            request("read", path=name)
        for kw in ({"old": "token=canary"}, {"old": ""}, {"operation": "replace"}, {}):
            self.assertTrue(request("write", path=self.file.name, text="secret-canary", **kw)["isError"])
        request("write", path=self.file.name, text="2", old="1")
        stats = scope.tool_stats(self.log)
        self.assertEqual(stats["distinct_ranges"], 1)
        self.assertEqual(stats["succeeded"], 3)
        self.assertEqual(stats["failures"], dict(permission=3, missing=1, arguments=1, exists=1))
        self.assertNotIn("canary", self.log.with_suffix(".tools").read_text())
        self.assertNotIn(self.file.name, json.dumps(stats))
        with patch.object(scope, "TOOL_LIMIT", 2):
            self.assertTrue(scope.tool_stats(self.log)["truncated"])
        for err, label in [
            (TimeoutError(), "timeout"),
            (PermissionError(), "permission"),
            (FileExistsError(), "exists"),
            (UnicodeError(), "unsupported"),
            (OSError(), "storage"),
            (RuntimeError(), "internal"),
        ]:
            self.assertEqual(scope.failure_category(err, "read"), label)
        self.assertEqual(scope.failure_category(ValueError(), "make_qa"), "validation")

"""Offline regressions for the minimal validation environment and bounded commands."""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import validation


class EnvironmentTest(unittest.TestCase):
    def test_allowlist_and_stripping(self):
        ambient = {
            "HOME": "/h",
            "PATH": "/p",
            "LANG": "en_US.UTF-8",
            "LC_ALL": "C",
            "TMPDIR": "/t",
            "TMP": "/t",
            "TEMP": "/t",
            "MAKEFLAGS": "--make",
            "MAKEFILES": "mf",
            "PYTHONPATH": "/py",
            "AWS_SECRET_ACCESS_KEY": "secret",
            "SSH_AUTH_SOCK": "/s",
            "GIT_ALLOW_PROTOCOL": "file",
            "NODE_OPTIONS": "--require x",
        }
        with mock.patch.dict(os.environ, ambient, clear=True):
            result = validation.environment()
            self.assertEqual(
                set(result),
                (
                    set(ambient)
                    - {
                        "MAKEFLAGS",
                        "MAKEFILES",
                        "PYTHONPATH",
                        "AWS_SECRET_ACCESS_KEY",
                        "SSH_AUTH_SOCK",
                        "GIT_ALLOW_PROTOCOL",
                        "NODE_OPTIONS",
                    }
                )
                | {"GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL", "GIT_TERMINAL_PROMPT"},
            )
            self.assertEqual(result["GIT_CONFIG_NOSYSTEM"], "1")
            self.assertEqual(result["GIT_CONFIG_GLOBAL"], os.devnull)
            self.assertEqual(result["GIT_TERMINAL_PROMPT"], "0")
            self.assertEqual(result["TMPDIR"], "/t")
            self.assertEqual(os.environ["MAKEFLAGS"], "--make", "original environment must survive")

    def test_missing_and_copy_semantics(self):
        with mock.patch.dict(os.environ, {"HOME": "/h"}, clear=True):
            result = validation.environment()
            self.assertEqual(
                set(result), {"HOME", "GIT_CONFIG_NOSYSTEM", "GIT_CONFIG_GLOBAL", "GIT_TERMINAL_PROMPT"}
            )
            result["HOME"] = "mutated"
            self.assertEqual(validation.environment()["HOME"], "/h")


class FormatPathsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.base = base
        self.repo = base / "repo"
        (self.repo / "src").mkdir(parents=True)
        (base / "outside").mkdir()
        (self.repo / "main.src").write_text("package main")
        (self.repo / "src" / "a.src").write_text("package src")
        (self.repo / "notes.txt").write_text("plain text")
        (self.repo / "dir.src").mkdir()
        (self.repo / "link.src").symlink_to(base / "outside" / "o.src")
        (base / "outside" / "o.src").write_text("package out")
        (self.repo / "dirlink").symlink_to(self.repo / "src")
        (self.repo / "inner.src").symlink_to(self.repo / "main.src")
        (self.repo / "hl1.src").write_text("package linked")
        os.link(self.repo / "hl1.src", self.repo / "hl2.src")

    def test_accepts_regular_files(self):
        self.assertIsNone(validation.format_paths(self.repo, []))
        self.assertIsNone(validation.format_paths(str(self.repo), ["main.src", "src/a.src"]))

    def test_project_formatter_rejects_unobservable_and_aliased_files(self):
        validation.format_paths(self.repo, ["notes.txt"])
        (self.repo / "__pycache__").mkdir()
        for name in ("__pycache__/a.src", "@args", "-option"):
            (self.repo / name).write_text("fixture")
        for name in ("__pycache__/a.src", "@args", "-option", "link.src", "hl1.src", "NOTES.TXT"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                validation.format_paths(self.repo, [name])
        with self.assertRaises(ValueError):
            validation.format_paths(self.repo, ["__pycache__/a.src"])

    def test_rejects_unsafe_names(self):
        bad = [
            "/etc/passwd.src",
            "-x.src",
            "",
            None,
            42,
            ".hidden.src",
            "src/.a.src",
            "../outside/o.src",
            "src/../main.src",
            "src//a.src",
            "src\\a.src",
            "src/./a.src",
            "main.src/",
            "missing.src",
            "dir.src",
            "@flags",
            "link.src",
            "dirlink/a.src",
            "inner.src",
            "hl1.src",
            "hl2.src",
        ]
        for name in bad:
            with self.subTest(name=name), self.assertRaises(ValueError):
                validation.format_paths(self.repo, [name])
        with self.assertRaises(ValueError):
            validation.format_paths(self.repo, ["main.src", "main.src"])


class DeveloperCommandTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve() / "repo"
        self.repo.mkdir()

    def execute(self, source, *args, timeout=10):
        return validation.developer_command([sys.executable, "-c", source, *args], self.repo, timeout)

    def test_success_env_cwd_and_stdin(self):
        for key, value in {"MAKEFLAGS": "--make", "PYTHONPATH": "/py", "API_KEY": "secret"}.items():
            os.environ[key] = value
            self.addCleanup(os.environ.pop, key, None)
        out = self.repo / "out.json"
        source = (
            "import json,os,sys\n"
            "json.dump({'env': sorted(os.environ), 'stdin': sys.stdin.read(),"
            " 'cwd': os.getcwd()}, open(sys.argv[1], 'w'))\n"
        )
        self.assertIsNone(self.execute(source, str(out)))
        result = json.loads(out.read_text())
        self.assertNotIn("MAKEFLAGS", result["env"])
        self.assertNotIn("PYTHONPATH", result["env"])
        self.assertNotIn("API_KEY", result["env"])
        self.assertIn("GIT_CONFIG_NOSYSTEM", result["env"])
        self.assertEqual(result["stdin"], "")
        self.assertEqual(result["cwd"], str(self.repo))

    def test_failure_diagnostics_are_bounded_and_marked(self):
        source = "import sys\nsys.stdout.buffer.write(b'A'*3000 + b'C'*2000 + b'B'*3000)\nsys.exit(7)\n"
        with self.assertRaises(ValueError) as caught:
            self.execute(source)
        message = str(caught.exception)
        self.assertIn("exited 7", message)
        self.assertIn("untrusted", message)
        self.assertIn("A" * 3000, message)
        self.assertIn("B" * 3000, message)
        self.assertIn("... truncated ...", message)
        self.assertNotIn("C" * 2000, message)
        source = "import sys; print('boom'); sys.exit(2)\n"
        with self.assertRaises(ValueError) as caught:
            self.execute(source)
        self.assertIn("boom", str(caught.exception))
        self.assertNotIn("truncated", str(caught.exception))

    def test_output_cap_boundary(self):
        block = "b'x' * 65536"
        exact = f"import sys\nfor _ in range(16):\n sys.stdout.buffer.write({block})\n"
        self.assertIsNone(self.execute(exact))
        over = f"import sys\nfor _ in range(17):\n sys.stdout.buffer.write({block})\n"
        with self.assertRaisesRegex(ValueError, "exceeded"):
            self.execute(over)

    def test_absolute_deadline_despite_noise(self):
        source = (
            "import sys, time\n"
            "end = time.monotonic() + 10\n"
            "tick = 0\n"
            "while time.monotonic() < end:\n"
            "    tick += 1\n"
            "    if tick % 500 == 0:\n"
            "        sys.stdout.write('tick\\n'); sys.stdout.flush()\n"
        )
        started = time.monotonic()
        with self.assertRaisesRegex(ValueError, "timed out"):
            self.execute(source, timeout=0.3)
        self.assertLess(time.monotonic() - started, 5)

    def test_silent_hang_and_closed_stdout(self):
        started = time.monotonic()
        with self.assertRaisesRegex(ValueError, "timed out"):
            self.execute("import time; time.sleep(30)\n", timeout=0.2)
        self.assertLess(time.monotonic() - started, 5)
        # EOF on the merged pipe must not be mistaken for completion.
        with self.assertRaisesRegex(ValueError, "timed out"):
            self.execute("import os,time; os.close(1); os.close(2); time.sleep(30)\n", timeout=0.2)
        self.assertIsNone(self.execute("import os; os.close(1); os.close(2)\n"))

    def test_rejects_bad_arguments_before_spawning(self):
        with mock.patch.object(subprocess, "Popen") as spawn:
            for argv in ([], "echo", [""], [None], ["a\0b"]):
                with self.subTest(argv=argv), self.assertRaises(ValueError):
                    validation.developer_command(argv, self.repo, 5)
            for timeout in (0, -1, "x", True, float("nan"), float("inf")):
                with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                    validation.developer_command(["true"], self.repo, timeout)
            spawn.assert_not_called()

    def test_no_new_session_and_merged_pipes(self):
        read_fd, write_fd = os.pipe()
        os.close(write_fd)
        proc = mock.MagicMock()
        proc.__enter__.return_value = proc
        proc.stdout = os.fdopen(read_fd, "rb")
        proc.poll.return_value = 0
        proc.wait.return_value = 0
        try:
            with mock.patch.object(subprocess, "Popen", return_value=proc) as spawn:
                self.assertIsNone(validation.developer_command(["true"], self.repo, 5))
            kwargs = spawn.call_args.kwargs
            self.assertNotIn("start_new_session", kwargs)
            self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
            self.assertEqual(kwargs["stderr"], subprocess.STDOUT)
            self.assertEqual(kwargs["env"], validation.environment())
        finally:
            proc.stdout.close()


if __name__ == "__main__":
    unittest.main()

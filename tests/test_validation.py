"""Offline regressions for the minimal validation environment and bounded commands."""

import os
import unittest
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

    def test_known_make_flags_and_safe_assignments(self):
        for key in ("MAKEFLAGS", "GNUMAKEFLAGS"):
            for value in (
                "-n",
                "-sn",
                "-nj2",
                "-i",
                "ki",
                "-q",
                "-t",
                "--touch",
                "--ignore-errors",
                "--just-print",
                "--recon",
                "--dry-run",
                "--question",
                "-j2 -n",
            ):
                with (
                    mock.patch.dict(os.environ, {key: value}, clear=True),
                    self.assertRaisesRegex(ValueError, key),
                ):
                    validation.check_make_flags()
            for value in ("-j2", "-k", "--no-print-directory", "MODE=nitq", "-- NAME=-n"):
                with mock.patch.dict(os.environ, {key: value}, clear=True):
                    validation.check_make_flags()

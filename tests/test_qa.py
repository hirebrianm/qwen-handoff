"""Developer instruction selection is independent of native tool output."""

import unittest

import validation


class DeveloperPlanTest(unittest.TestCase):
    def test_legacy_command_owns_both_lists_and_wins_over_text(self):
        for name in ("make", "gmake"):
            cmd = [f"/trusted tools/{name}", "qa"]
            profile = {"verification": "other", "verification_source": "project"}
            legacy, text = validation.developer_plan([cmd, ["other"], cmd], profile)
            self.assertEqual(legacy, cmd)
            self.assertEqual(
                text, f"Use run_shell_command to run '/trusted tools/{name}' qa from the checkout root."
            )

    def test_conflicting_legacy_entries_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "choose one"):
            validation.developer_plan([["make", "qa"], ["gmake", "qa"]], {})

    def test_only_exact_make_qa_changes_ownership(self):
        for cmd in (["make", "qa-fast"], ["make", "qa", "VAR=1"], ["other", "qa"], ["make"]):
            user = {"verification": "common", "verification_source": "user"}
            self.assertEqual(validation.developer_plan([cmd], user), (None, None))
            self.assertEqual(validation.developer_plan([], user), (None, "common"))
            project = {"verification": "local", "verification_source": "project"}
            self.assertEqual(validation.developer_plan([cmd], project), (None, "local"))

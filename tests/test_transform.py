import unittest

import edits


class TransformTests(unittest.TestCase):
    def assert_refusal(self, kind, fn):
        with self.assertRaises(edits.Refusal) as ctx:
            fn()
        self.assertEqual(ctx.exception.category, kind)

    def test_unique_substitution(self):
        raw, removed = edits.transform(
            b"hello world\n",
            {"operation": "edit", "old": "world", "text": "there"},
            readable=True,
            replace=False,
        )
        self.assertEqual(raw, b"hello there\n")
        self.assertEqual(removed, 5)

    def test_insertion_via_anchor(self):
        raw, removed = edits.transform(
            b"alpha\nomega\n",
            {"operation": "edit", "old": "omega", "text": "beta\nomega"},
            readable=True,
            replace=False,
        )
        self.assertEqual(raw, b"alpha\nbeta\nomega\n")
        self.assertEqual(removed, 0)

    def test_crlf_line_endings_preserved(self):
        raw, removed = edits.transform(
            b"a\r\nb\r\n", {"operation": "edit", "old": "b", "text": "c\nd"}, readable=True, replace=False
        )
        self.assertEqual(raw, b"a\r\nc\r\nd\r\n")
        self.assertEqual(removed, 1)

    def test_unicode_bytes_preserved(self):
        raw, removed = edits.transform(
            "café\n".encode(), {"operation": "edit", "old": "é", "text": "e"}, readable=True, replace=False
        )
        self.assertEqual(raw, b"cafe\n")
        self.assertEqual(removed, 2)

    def test_missing_selector_and_absent_match(self):
        self.assert_refusal(
            "missing",
            lambda: edits.transform(
                None, {"operation": "edit", "old": "a", "text": "b"}, readable=True, replace=False
            ),
        )
        self.assert_refusal(
            "missing",
            lambda: edits.transform(
                b"abc\n", {"operation": "edit", "old": "xyz", "text": "q"}, readable=True, replace=False
            ),
        )

    def test_overlapping_ambiguity(self):
        self.assert_refusal(
            "ambiguous",
            lambda: edits.transform(
                b"aaa\n", {"operation": "edit", "old": "aa", "text": "b"}, readable=True, replace=False
            ),
        )

    def test_whole_file_selector_refused(self):
        self.assert_refusal(
            "whole",
            lambda: edits.transform(
                b"abc\n", {"operation": "edit", "old": "abc", "text": "xyz"}, readable=True, replace=False
            ),
        )

    def test_newline_bypass_refused(self):
        self.assert_refusal(
            "unsupported",
            lambda: edits.transform(
                b"keep\nmore\n",
                {"operation": "edit", "old": "more\n", "text": "more"},
                readable=True,
                replace=False,
            ),
        )
        self.assert_refusal(
            "unsupported",
            lambda: edits.transform(
                b"keep\nmore",
                {"operation": "edit", "old": "more", "text": "more\n"},
                readable=True,
                replace=False,
            ),
        )

    def test_lone_carriage_return_refused(self):
        self.assert_refusal(
            "unsupported",
            lambda: edits.transform(
                b"x\n", {"operation": "append", "text": "a\rb"}, readable=False, replace=False
            ),
        )

    def test_append_to_empty_file(self):
        raw, removed = edits.transform(
            b"", {"operation": "append", "text": "first\n"}, readable=False, replace=False
        )
        self.assertEqual(raw, b"first\n")
        self.assertEqual(removed, 0)
        self.assert_refusal(
            "arguments",
            lambda: edits.transform(b"", {"operation": "append", "text": ""}, readable=False, replace=False),
        )

    def test_create_and_exists(self):
        raw, removed = edits.transform(
            None, {"operation": "create", "text": "abc", "final_newline": True}, readable=False, replace=False
        )
        self.assertEqual(raw, b"abc\n")
        self.assertEqual(removed, 0)
        self.assert_refusal(
            "exists",
            lambda: edits.transform(
                b"x", {"operation": "create", "text": "abc"}, readable=False, replace=False
            ),
        )

    def test_replace_authorized_vs_denied(self):
        raw, removed = edits.transform(
            b"old content\n", {"operation": "replace", "text": "new\n"}, readable=False, replace=True
        )
        self.assertEqual(raw, b"new\n")
        self.assertEqual(removed, 11)
        self.assert_refusal(
            "permission",
            lambda: edits.transform(
                b"old content\n", {"operation": "replace", "text": "new\n"}, readable=False, replace=False
            ),
        )

    def test_edit_requires_read_access(self):
        self.assert_refusal(
            "permission",
            lambda: edits.transform(
                b"abc\n", {"operation": "edit", "old": "a", "text": "z"}, readable=False, replace=False
            ),
        )

    def test_malformed_options(self):
        for args in (
            {"operation": "append", "text": 5},
            {"operation": "append", "text": "x", "final_newline": 1},
            {"operation": "bogus", "text": "x"},
            {"operation": "edit", "text": "x"},
            {"operation": "append", "old": "a", "text": "x"},
        ):
            with self.subTest(args=args):
                self.assert_refusal(
                    "arguments", lambda a=args: edits.transform(b"base\n", a, readable=True, replace=False)
                )
        self.assert_refusal(
            "arguments",
            lambda: edits.transform(
                b"a\n", {"operation": "edit", "old": "", "text": "b"}, readable=True, replace=False
            ),
        )


if __name__ == "__main__":
    unittest.main()

"""Unit tests for env_guard.parser."""

import unittest

from env_guard.parser import parse_env_text


class TestParser(unittest.TestCase):
    def test_parses_basic_comments_quotes_and_exports(self) -> None:
        text = """
        # Database settings
        DB_HOST=localhost # inline comment
        DB_PASS="s3cr#t\\nval"
        SINGLE_QUOTED='hello # not a comment'
        export API_PORT=8080
        EMPTY_VAL=
        """
        parsed = parse_env_text(text)
        self.assertEqual(parsed.issues, [])
        self.assertEqual(parsed.entries["DB_HOST"].value, "localhost")
        self.assertEqual(parsed.entries["DB_PASS"].value, "s3cr#t\nval")
        self.assertEqual(parsed.entries["SINGLE_QUOTED"].value, "hello # not a comment")
        self.assertEqual(parsed.entries["API_PORT"].value, "8080")
        self.assertTrue(parsed.entries["API_PORT"].exported)
        self.assertEqual(parsed.entries["EMPTY_VAL"].value, "")

    def test_detects_syntax_invalid_key_and_duplicates(self) -> None:
        text = "VALID=1\nBAD_LINE_NO_EQUALS\n123INVALID=foo\nVALID=2\n"
        parsed = parse_env_text(text)
        codes = [issue.code for issue in parsed.issues]
        self.assertEqual(codes, ["syntax_error", "invalid_key", "duplicate_key"])


if __name__ == "__main__":
    unittest.main()

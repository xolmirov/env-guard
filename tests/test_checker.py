"""Unit tests for env_guard.checker."""

import tempfile
import unittest
from pathlib import Path

from env_guard.checker import check_env_files, is_placeholder


class TestChecker(unittest.TestCase):
    def test_placeholder_detection(self) -> None:
        self.assertTrue(is_placeholder("your_api_key_here"))
        self.assertTrue(is_placeholder("CHANGEME"))
        self.assertTrue(is_placeholder("<secret>"))
        self.assertTrue(is_placeholder("{{DB_PASSWORD}}"))
        self.assertFalse(is_placeholder("postgresql://localhost:5432/app"))
        self.assertFalse(is_placeholder(""))

    def test_check_missing_extra_empty_and_placeholder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            example = root / ".env.example"
            env = root / ".env"

            example.write_text("DB_URL=\nAPI_KEY=\nPORT=8000\n", encoding="utf-8")
            env.write_text(
                "DB_URL=\nPORT=your_port_here\nEXTRA_VAR=hello\n",
                encoding="utf-8",
            )

            report = check_env_files(env, example)
            codes = {f.code for f in report.findings}
            self.assertIn("missing_key", codes)
            self.assertIn("extra_key", codes)
            self.assertIn("empty_value", codes)
            self.assertIn("placeholder_value", codes)
            self.assertFalse(report.passed())

    def test_check_passes_when_valid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            example = root / ".env.example"
            env = root / ".env"

            example.write_text("APP_ENV=\nPORT=\n", encoding="utf-8")
            env.write_text("APP_ENV=production\nPORT=8080\n", encoding="utf-8")

            report = check_env_files(env, example)
            self.assertTrue(report.passed(strict=True))
            self.assertEqual(report.findings, [])


if __name__ == "__main__":
    unittest.main()

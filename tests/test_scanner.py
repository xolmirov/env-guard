"""Unit tests for env_guard.scanner."""

import tempfile
import unittest
from pathlib import Path

from env_guard.scanner import check_gitignore, mask_secret, run_scan


class TestScanner(unittest.TestCase):
    def test_mask_secret(self) -> None:
        self.assertEqual(mask_secret("short"), "****")
        self.assertEqual(mask_secret("AKIAIOSFODNN7EXAMPLE"), "AKIA****MPLE")

    def test_detects_leaked_secrets_and_missing_gitignore_entry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            example = root / ".env.example"
            gitignore = root / ".gitignore"

            example.write_text(
                "AWS_KEY=AKIAIOSFODNN7EXAMPLE\n"
                "STRIPE_KEY=sk_live_51H7abcDEF1234567890xyz\n"
                "SAFE_PLACEHOLDER=your_secret_here\n"
                "APP_SECRET=9xK2mP7qR4vW8zL1nB5cT3yH6jD0fG\n",
                encoding="utf-8",
            )
            gitignore.write_text("__pycache__/\n*.pyc\n", encoding="utf-8")

            report = run_scan([example], check_git=True, project_dir=root)
            rules = {f.rule for f in report.findings}
            self.assertFalse(report.passed)
            self.assertIn("AWS Access Key ID", rules)
            self.assertIn("Stripe Live Secret Key", rules)
            self.assertIn("high_entropy_secret", rules)
            self.assertIn("env_not_gitignored", rules)

    def test_gitignore_check_passes_when_env_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".gitignore").write_text("# env\n.env\n", encoding="utf-8")
            self.assertEqual(check_gitignore(root), [])


if __name__ == "__main__":
    unittest.main()

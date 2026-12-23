"""Unit tests for env_guard.syncer and env_guard.cli."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from env_guard.cli import main
from env_guard.syncer import generate_example_content, init_env_from_example, sync_env_to_example


class TestSyncerAndCLI(unittest.TestCase):
    def test_generate_example_strips_secrets_and_preserves_comments(self) -> None:
        env_text = (
            "# App config\n"
            "PORT=8000\n"
            "DATABASE_URL=postgres://user:pass@localhost/db\n"
            "export API_SECRET=supersecret123\n"
        )
        content, count = generate_example_content(env_text, keep_safe_values=True)
        self.assertEqual(count, 3)
        self.assertIn("# App config\n", content)
        self.assertIn("PORT=8000\n", content)
        self.assertIn("DATABASE_URL=\n", content)
        self.assertIn("export API_SECRET=\n", content)

    def test_sync_and_init_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = root / ".env"
            example = root / ".env.example"
            new_env = root / ".env.local"

            env.write_text("API_KEY=real_secret_value\nPORT=3000\n", encoding="utf-8")
            result = sync_env_to_example(env, example)
            self.assertTrue(result.written)
            self.assertEqual(example.read_text(encoding="utf-8"), "API_KEY=\nPORT=\n")

            init_env_from_example(example, new_env)
            self.assertEqual(new_env.read_text(encoding="utf-8"), "API_KEY=\nPORT=\n")

            with self.assertRaises(FileExistsError):
                init_env_from_example(example, new_env, force=False)

    def test_cli_check_json_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = root / ".env"
            example = root / ".env.example"
            example.write_text("REQUIRED_KEY=\n", encoding="utf-8")
            env.write_text("OTHER_KEY=1\n", encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main(["--no-color", "check", "--env", str(env), "--example", str(example), "--json"])

            self.assertEqual(code, 1)
            payload = json.loads(buf.getvalue())
            self.assertFalse(payload["passed"])
            self.assertEqual(payload["error_count"], 1)
            self.assertEqual(payload["warning_count"], 1)


if __name__ == "__main__":
    unittest.main()

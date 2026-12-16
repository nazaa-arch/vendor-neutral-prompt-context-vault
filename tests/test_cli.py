import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from context_vault.cli import main


class CLITests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.vault_dir = Path(self.tmp.name) / "cli-vault"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run_cli(self, *args: str) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(["--vault", str(self.vault_dir), *args])
        return code, stdout.getvalue(), stderr.getvalue()

    def test_end_to_end_cli_workflow(self) -> None:
        code, out, _ = self._run_cli("--json", "init", "--name", "cli-demo", "--seed")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["name"], "cli-demo")

        code, out, _ = self._run_cli(
            "--json",
            "add",
            "prompt",
            "release-notes",
            "--title",
            "Release Notes",
            "--content",
            "Group changes by Added, Changed, Fixed.",
            "--tags",
            "docs,release",
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["id"], "release-notes")

        code, out, _ = self._run_cli("--json", "search", "Release")
        self.assertEqual(code, 0)
        hits = json.loads(out)
        self.assertEqual(hits[0]["id"], "release-notes")

        export_file = Path(self.tmp.name) / "AGENTS.md"
        code, _, _ = self._run_cli("export", "--target", "agents-md", "--output", str(export_file))
        self.assertEqual(code, 0)
        self.assertIn("Release Notes", export_file.read_text(encoding="utf-8"))

        code, out, _ = self._run_cli("--json", "history")
        self.assertEqual(code, 0)
        self.assertGreaterEqual(len(json.loads(out)), 2)

    def test_missing_entry_returns_nonzero(self) -> None:
        self._run_cli("init", "--name", "empty-vault")
        code, _, err = self._run_cli("get", "prompt/does-not-exist")
        self.assertEqual(code, 1)
        self.assertIn("Error:", err)


if __name__ == "__main__":
    unittest.main()

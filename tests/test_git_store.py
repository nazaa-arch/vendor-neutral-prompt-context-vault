from pathlib import Path
import tempfile
import unittest

from context_vault.vault import ContextVault


class GitStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "git-vault"
        self.vault = ContextVault(self.root)
        self.vault.init(name="git-test-vault")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_history_and_restore(self) -> None:
        self.vault.put(
            "memory",
            "db-choice",
            "Database Decision",
            "Version 1: Use SQLite for local mode.",
        )
        commits_v1 = self.vault.history("memory", "db-choice")
        self.assertEqual(len(commits_v1), 1)
        v1_sha = commits_v1[0].sha

        self.vault.put(
            "memory",
            "db-choice",
            "Database Decision",
            "Version 2: Use Postgres in production.",
        )
        commits_v2 = self.vault.history("memory", "db-choice")
        self.assertEqual(len(commits_v2), 2)

        diff_text = self.vault.git.diff("memory/db-choice.md")
        self.assertIn("Postgres", diff_text)

        restored = self.vault.restore("memory", "db-choice", v1_sha)
        self.assertIn("Version 1: Use SQLite", restored.content)
        commits_v3 = self.vault.history("memory", "db-choice")
        self.assertEqual(len(commits_v3), 3)


if __name__ == "__main__":
    unittest.main()

from pathlib import Path
import tempfile
import unittest

from context_vault.models import EntryKind
from context_vault.vault import ContextVault, EntryNotFoundError, VaultError


class VaultTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "vault"
        self.vault = ContextVault(self.root)
        self.vault.init(name="test-vault", seed_examples=True)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_init_and_seed_entries(self) -> None:
        self.assertTrue(self.vault.is_initialized())
        entries = self.vault.list_entries()
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[0].priority, 90)

    def test_put_get_resolve_and_delete(self) -> None:
        created = self.vault.put(
            kind=EntryKind.PROMPT,
            entry_id="pr-summary",
            title="PR Summary Generator",
            content="Summarize diff by impact and test coverage.",
            tags=["git", "pr"],
            scope=["repo"],
            agents=["claude", "cursor"],
            priority=75,
        )
        self.assertEqual(created.uri, "vault://prompt/pr-summary")

        fetched = self.vault.get("prompt", "pr-summary")
        self.assertEqual(fetched.title, "PR Summary Generator")
        self.assertEqual(fetched.tags, ["git", "pr"])

        resolved = self.vault.resolve("pr-summary")
        self.assertEqual(resolved.id, "pr-summary")

        resolved_uri = self.vault.resolve("vault://prompt/pr-summary")
        self.assertEqual(resolved_uri.id, "pr-summary")

        self.vault.delete("prompt", "pr-summary")
        with self.assertRaises(EntryNotFoundError):
            self.vault.get("prompt", "pr-summary")

    def test_rejects_path_traversal_ids(self) -> None:
        with self.assertRaises(ValueError):
            self.vault.put("prompt", "../escape", "Bad", "Nope")

    def test_ambiguous_bare_id_raises(self) -> None:
        self.vault.put("prompt", "shared", "Prompt", "Body 1")
        self.vault.put("memory", "shared", "Memory", "Body 2")
        with self.assertRaises(VaultError):
            self.vault.resolve("shared")

    def test_search_and_agent_filter(self) -> None:
        self.vault.put(
            "style-guide",
            "rust-safety",
            "Rust Safety Rules",
            "Avoid unwrap() in production libraries.",
            tags=["rust"],
            agents=["cursor"],
            priority=88,
        )
        hits = self.vault.search("unwrap", agent="cursor")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].entry.id, "rust-safety")

        claude_hits = self.vault.search("unwrap", agent="claude")
        self.assertEqual(claude_hits, [])


if __name__ == "__main__":
    unittest.main()

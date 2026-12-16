import json
from pathlib import Path
import tempfile
import unittest

from context_vault.exporters import export_entries, sync_targets
from context_vault.vault import ContextVault


class ExportersTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "vault"
        self.vault = ContextVault(self.root)
        self.vault.init(name="portable-vault")
        self.vault.put(
            "style-guide",
            "general-style",
            "General Style",
            "Keep functions cohesive.",
            agents=["*"],
            priority=90,
        )
        self.vault.put(
            "memory",
            "claude-only-note",
            "Claude Specific Note",
            "Use concise XML-free explanations.",
            agents=["claude"],
            priority=60,
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_agent_filtering_in_exports(self) -> None:
        claude_md = export_entries(self.vault, "claude-md")
        cursor_rules = export_entries(self.vault, "cursor-rules")

        self.assertIn("General Style", claude_md)
        self.assertIn("Claude Specific Note", claude_md)
        self.assertIn("General Style", cursor_rules)
        self.assertNotIn("Claude Specific Note", cursor_rules)

    def test_json_bundle_export(self) -> None:
        raw = export_entries(self.vault, "json-bundle")
        data = json.loads(raw)
        self.assertEqual(data["target"], "json-bundle")
        self.assertEqual(data["entry_count"], 2)

    def test_sync_targets_creates_files(self) -> None:
        out_dir = Path(self.tmp.name) / "synced"
        written = sync_targets(self.vault, out_dir)
        self.assertTrue((out_dir / "AGENTS.md").exists())
        self.assertTrue((out_dir / "CLAUDE.md").exists())
        self.assertTrue((out_dir / ".cursorrules").exists())
        self.assertTrue((out_dir / ".github/copilot-instructions.md").exists())
        self.assertEqual(len(written), 4)


if __name__ == "__main__":
    unittest.main()

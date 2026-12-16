import unittest

from context_vault.frontmatter import parse_frontmatter, serialize_frontmatter


class FrontmatterTests(unittest.TestCase):
    def test_roundtrip_scalars_and_lists(self) -> None:
        meta = {
            "id": "code-review",
            "kind": "prompt",
            "title": "Code Review: Security & Style",
            "tags": ["review", "security"],
            "priority": 85,
            "enabled": True,
        }
        body = "# Checklist\n\n- Check inputs\n- Check tests"
        rendered = serialize_frontmatter(meta, body)
        parsed_meta, parsed_body = parse_frontmatter(rendered)

        self.assertEqual(parsed_meta["id"], "code-review")
        self.assertEqual(parsed_meta["title"], "Code Review: Security & Style")
        self.assertEqual(parsed_meta["tags"], ["review", "security"])
        self.assertEqual(parsed_meta["priority"], 85)
        self.assertIs(parsed_meta["enabled"], True)
        self.assertEqual(parsed_body.strip(), body)

    def test_multiline_yaml_list_and_crlf(self) -> None:
        raw = (
            "---\r\n"
            "id: sample\r\n"
            "tags:\r\n"
            "  - python\r\n"
            "  - \"mcp server\"\r\n"
            "---\r\n\r\n"
            "Body line\r\n"
        )
        meta, body = parse_frontmatter(raw)
        self.assertEqual(meta["id"], "sample")
        self.assertEqual(meta["tags"], ["python", "mcp server"])
        self.assertEqual(body.strip(), "Body line")

    def test_missing_or_unclosed_frontmatter(self) -> None:
        meta, body = parse_frontmatter("Just markdown content")
        self.assertEqual(meta, {})
        self.assertEqual(body, "Just markdown content")

        meta2, body2 = parse_frontmatter("---\nid: broken\nno closing fence")
        self.assertEqual(meta2, {})
        self.assertIn("no closing fence", body2)


if __name__ == "__main__":
    unittest.main()

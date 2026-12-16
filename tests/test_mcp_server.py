import io
import json
from pathlib import Path
import tempfile
import unittest

from context_vault.mcp_server import MCPServer
from context_vault.vault import ContextVault


class MCPServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "mcp-vault"
        self.vault = ContextVault(self.root)
        self.vault.init(name="mcp-test-vault", seed_examples=True)
        self.server = MCPServer(self.vault)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_initialize_tools_resources_and_prompts(self) -> None:
        init_res = self.server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertIsNotNone(init_res)
        assert init_res is not None
        self.assertEqual(init_res["result"]["serverInfo"]["name"], "vendor-neutral-prompt-context-vault")

        # Notification returns None
        self.assertIsNone(
            self.server.handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"})
        )

        tools_res = self.server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        assert tools_res is not None
        tool_names = {t["name"] for t in tools_res["result"]["tools"]}
        self.assertIn("vault_search", tool_names)
        self.assertIn("vault_upsert", tool_names)
        self.assertIn("vault_export", tool_names)

        # Upsert via tool call
        upsert_res = self.server.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "vault_upsert",
                    "arguments": {
                        "kind": "memory",
                        "id": "api-auth",
                        "title": "API Auth Policy",
                        "content": "Always verify JWT signatures.",
                        "tags": ["auth", "security"],
                    },
                },
            }
        )
        assert upsert_res is not None
        self.assertFalse(upsert_res["result"]["isError"])

        # Resource read
        read_res = self.server.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "resources/read",
                "params": {"uri": "vault://memory/api-auth"},
            }
        )
        assert read_res is not None
        self.assertIn("Always verify JWT signatures.", read_res["result"]["contents"][0]["text"])

        # Prompts get with context interpolation
        prompt_res = self.server.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "prompts/get",
                "params": {"name": "code-review", "arguments": {"context": "def foo(): pass"}},
            }
        )
        assert prompt_res is not None
        msg_text = prompt_res["result"]["messages"][0]["content"]["text"]
        self.assertIn("def foo(): pass", msg_text)

    def test_stdio_ndjson_and_content_length_framing(self) -> None:
        # NDJSON roundtrip
        ndjson_in = io.BytesIO((json.dumps({"jsonrpc": "2.0", "id": 10, "method": "ping"}) + "\n").encode())
        ndjson_out = io.BytesIO()
        self.server.serve_stdio(ndjson_in, ndjson_out)
        parsed = json.loads(ndjson_out.getvalue().decode().strip())
        self.assertEqual(parsed, {"jsonrpc": "2.0", "id": 10, "result": {}})

        # Content-Length framing roundtrip
        payload = json.dumps({"jsonrpc": "2.0", "id": 11, "method": "ping"}).encode()
        framed_in = io.BytesIO(f"Content-Length: {len(payload)}\r\n\r\n".encode("ascii") + payload)
        framed_out = io.BytesIO()
        self.server.serve_stdio(framed_in, framed_out)
        out_text = framed_out.getvalue().decode("utf-8")
        self.assertTrue(out_text.startswith("Content-Length:"))
        self.assertIn('"id":11', out_text)


if __name__ == "__main__":
    unittest.main()

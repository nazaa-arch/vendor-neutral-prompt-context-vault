"""Zero-dependency Model Context Protocol (MCP) JSON-RPC 2.0 stdio server."""

from __future__ import annotations

import json
import sys
from typing import Any, BinaryIO

from .exporters import EXPORT_TARGETS, export_entries
from .models import EntryKind
from .vault import ContextVault, EntryNotFoundError

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "vendor-neutral-prompt-context-vault"
SERVER_VERSION = "0.1.0"


class MCPServer:
    """Handles MCP JSON-RPC 2.0 messages for tools, resources, and prompts."""

    def __init__(self, vault: ContextVault) -> None:
        self.vault = vault

    def handle_message(self, message: dict[str, Any]) -> dict[str, Any] | None:
        """Process a single JSON-RPC 2.0 request or notification."""
        method = message.get("method")
        msg_id = message.get("id")
        params = message.get("params") or {}

        # Notifications have no id and expect no response.
        if msg_id is None:
            return None

        try:
            result = self._dispatch(method, params)
            return {"jsonrpc": "2.0", "id": msg_id, "result": result}
        except KeyError as exc:
            return self._error_response(msg_id, -32602, f"Missing required parameter: {exc}")
        except EntryNotFoundError as exc:
            return self._error_response(msg_id, -32004, str(exc))
        except ValueError as exc:
            return self._error_response(msg_id, -32602, str(exc))
        except NotImplementedError as exc:
            return self._error_response(msg_id, -32601, str(exc))
        except Exception as exc:  # pragma: no cover - defensive boundary
            return self._error_response(msg_id, -32603, f"Internal server error: {exc}")

    def _error_response(self, msg_id: Any, code: int, message: str) -> dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {"code": code, "message": message},
        }

    def _dispatch(self, method: str | None, params: dict[str, Any]) -> dict[str, Any]:
        if method == "initialize":
            return {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                    "prompts": {"listChanged": False},
                },
                "serverInfo": {
                    "name": SERVER_NAME,
                    "version": SERVER_VERSION,
                },
            }

        if method == "ping":
            return {}

        if method == "tools/list":
            return {"tools": self._tool_definitions()}

        if method == "tools/call":
            return self._call_tool(
                name=str(params.get("name", "")),
                arguments=params.get("arguments") or {},
            )

        if method == "resources/list":
            entries = self.vault.list_entries()
            return {
                "resources": [
                    {
                        "uri": entry.uri,
                        "name": entry.title,
                        "description": f"[{entry.kind.value}] tags={','.join(entry.tags) or 'none'} priority={entry.priority}",
                        "mimeType": "text/markdown",
                    }
                    for entry in entries
                ]
            }

        if method == "resources/read":
            uri = str(params["uri"])
            entry = self.vault.resolve(uri)
            return {
                "contents": [
                    {
                        "uri": entry.uri,
                        "mimeType": "text/markdown",
                        "text": entry.content,
                    }
                ]
            }

        if method == "prompts/list":
            prompts = self.vault.list_entries(kind=EntryKind.PROMPT)
            return {
                "prompts": [
                    {
                        "name": p.id,
                        "description": p.title,
                        "arguments": [
                            {
                                "name": "context",
                                "description": "Optional additional context or code snippet to append.",
                                "required": False,
                            }
                        ],
                    }
                    for p in prompts
                ]
            }

        if method == "prompts/get":
            prompt_name = str(params["name"])
            entry = self.vault.get(EntryKind.PROMPT, prompt_name)
            args = params.get("arguments") or {}
            extra_context = str(args.get("context", "")).strip()
            text = entry.content
            if extra_context:
                text = f"{text}\n\n## Provided Context\n\n{extra_context}"
            return {
                "description": entry.title,
                "messages": [
                    {
                        "role": "user",
                        "content": {"type": "text", "text": text},
                    }
                ],
            }

        raise NotImplementedError(f"Method not found: {method}")

    def _tool_definitions(self) -> list[dict[str, Any]]:
        kinds_enum = [k.value for k in EntryKind]
        targets_enum = sorted(EXPORT_TARGETS.keys())
        return [
            {
                "name": "vault_list",
                "description": "List prompts, style guides, and project memory entries stored in the Git vault.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "kind": {"type": "string", "enum": kinds_enum},
                        "tag": {"type": "string"},
                        "agent": {"type": "string"},
                    },
                },
            },
            {
                "name": "vault_search",
                "description": "Search the vault by keyword across titles, tags, scopes, and Markdown bodies.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "kind": {"type": "string", "enum": kinds_enum},
                        "tag": {"type": "string"},
                        "agent": {"type": "string"},
                        "limit": {"type": "integer", "minimum": 1, "maximum": 50},
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "vault_get",
                "description": "Fetch the full content and metadata of a single vault entry.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "kind": {"type": "string", "enum": kinds_enum},
                        "id": {"type": "string"},
                    },
                    "required": ["kind", "id"],
                },
            },
            {
                "name": "vault_upsert",
                "description": "Create or update a prompt, style guide, or memory entry and commit it to Git.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "kind": {"type": "string", "enum": kinds_enum},
                        "id": {"type": "string"},
                        "title": {"type": "string"},
                        "content": {"type": "string"},
                        "tags": {"type": "array", "items": {"type": "string"}},
                        "scope": {"type": "array", "items": {"type": "string"}},
                        "agents": {"type": "array", "items": {"type": "string"}},
                        "priority": {"type": "integer", "minimum": 0, "maximum": 100},
                    },
                    "required": ["kind", "id", "title", "content"],
                },
            },
            {
                "name": "vault_history",
                "description": "Inspect Git commit history for the whole vault or a specific entry.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "kind": {"type": "string", "enum": kinds_enum},
                        "id": {"type": "string"},
                        "limit": {"type": "integer", "minimum": 1, "maximum": 100},
                    },
                },
            },
            {
                "name": "vault_export",
                "description": "Render portable agent instructions (AGENTS.md, CLAUDE.md, .cursorrules, Copilot, Windsurf, or JSON).",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "target": {"type": "string", "enum": targets_enum},
                        "tag": {"type": "string"},
                    },
                },
            },
        ]

    def _call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name == "vault_list":
            entries = self.vault.list_entries(
                kind=arguments.get("kind"),
                tag=arguments.get("tag"),
                agent=arguments.get("agent"),
            )
            payload = [
                {
                    "id": e.id,
                    "kind": e.kind.value,
                    "uri": e.uri,
                    "title": e.title,
                    "tags": e.tags,
                    "priority": e.priority,
                    "updated_at": e.updated_at,
                }
                for e in entries
            ]
            return _tool_json_result(payload)

        if name == "vault_search":
            hits = self.vault.search(
                query=str(arguments["query"]),
                kind=arguments.get("kind"),
                tag=arguments.get("tag"),
                agent=arguments.get("agent"),
                limit=int(arguments.get("limit", 20)),
            )
            return _tool_json_result([h.to_dict() for h in hits])

        if name == "vault_get":
            entry = self.vault.get(arguments["kind"], str(arguments["id"]))
            return _tool_json_result(entry.to_dict())

        if name == "vault_upsert":
            entry = self.vault.put(
                kind=arguments["kind"],
                entry_id=str(arguments["id"]),
                title=str(arguments["title"]),
                content=str(arguments["content"]),
                tags=arguments.get("tags"),
                scope=arguments.get("scope"),
                agents=arguments.get("agents"),
                priority=int(arguments.get("priority", 50)),
            )
            return _tool_json_result(entry.to_dict())

        if name == "vault_history":
            records = self.vault.history(
                kind=arguments.get("kind"),
                entry_id=arguments.get("id"),
                limit=int(arguments.get("limit", 20)),
            )
            return _tool_json_result([r.to_dict() for r in records])

        if name == "vault_export":
            target = str(arguments.get("target") or "agents-md")
            rendered = export_entries(self.vault, target=target, tag=arguments.get("tag"))
            return {"content": [{"type": "text", "text": rendered}], "isError": False}

        raise ValueError(f"Unknown tool: {name}")

    def serve_stdio(
        self,
        in_stream: BinaryIO | None = None,
        out_stream: BinaryIO | None = None,
    ) -> None:
        """Serve MCP requests over stdio, supporting both NDJSON and Content-Length framing."""
        reader = in_stream or sys.stdin.buffer
        writer = out_stream or sys.stdout.buffer

        while True:
            raw_payload, framed = _read_stdio_message(reader)
            if raw_payload is None:
                break
            if not raw_payload.strip():
                continue

            try:
                message = json.loads(raw_payload.decode("utf-8"))
            except json.JSONDecodeError as exc:
                response = self._error_response(None, -32700, f"Parse error: {exc}")
                _write_stdio_message(writer, response, framed=framed)
                continue

            response = self.handle_message(message)
            if response is not None:
                _write_stdio_message(writer, response, framed=framed)


def _tool_json_result(data: object) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(data, indent=2)}],
        "isError": False,
    }


def _read_stdio_message(reader: BinaryIO) -> tuple[bytes | None, bool]:
    """Read either a Content-Length framed message or a single JSON line."""
    while True:
        line = reader.readline()
        if not line:
            return None, False
        stripped = line.strip()
        if not stripped:
            continue

        lower = stripped.lower()
        if lower.startswith(b"content-length:"):
            length = int(stripped.split(b":", 1)[1].strip())
            while True:
                header_line = reader.readline()
                if not header_line or header_line in (b"\r\n", b"\n"):
                    break
            body = reader.read(length)
            return body, True

        return stripped, False


def _write_stdio_message(writer: BinaryIO, payload: dict[str, Any], *, framed: bool) -> None:
    encoded = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    if framed:
        header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii")
        writer.write(header + encoded)
    else:
        writer.write(encoded + b"\n")
    writer.flush()

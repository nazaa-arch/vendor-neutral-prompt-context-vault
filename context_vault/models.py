"""Core data models for the Vendor-Neutral Prompt & Context Vault."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import re


class EntryKind(str, Enum):
    """Supported categories of portable AI context stored in the vault."""

    PROMPT = "prompt"
    STYLE_GUIDE = "style-guide"
    MEMORY = "memory"

    @property
    def folder_name(self) -> str:
        return {
            EntryKind.PROMPT: "prompts",
            EntryKind.STYLE_GUIDE: "style-guides",
            EntryKind.MEMORY: "memory",
        }[self]

    @classmethod
    def parse(cls, raw: str) -> "EntryKind":
        normalized = raw.strip().lower().replace("_", "-")
        aliases = {
            "prompt": cls.PROMPT,
            "prompts": cls.PROMPT,
            "style-guide": cls.STYLE_GUIDE,
            "style-guides": cls.STYLE_GUIDE,
            "style": cls.STYLE_GUIDE,
            "guide": cls.STYLE_GUIDE,
            "memory": cls.MEMORY,
            "memories": cls.MEMORY,
        }
        if normalized not in aliases:
            valid = ", ".join(k.value for k in cls)
            raise ValueError(f"Unsupported entry kind '{raw}'. Expected one of: {valid}")
        return aliases[normalized]


VALID_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")


def validate_entry_id(entry_id: str) -> str:
    """Validate and return a safe slug identifier for a vault entry."""
    cleaned = entry_id.strip().lower()
    if not VALID_ID_PATTERN.match(cleaned):
        raise ValueError(
            f"Invalid entry id '{entry_id}'. Use 1-80 lowercase letters, digits, '-' or '_' starting with a letter/digit."
        )
    return cleaned


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp with second precision."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


@dataclass
class VaultManifest:
    """Top-level metadata stored in vault.json."""

    name: str
    description: str = "Vendor-neutral Git + MCP prompt, style-guide, and project memory vault."
    schema_version: str = "1.0"
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, str]:
        return {
            "schema_version": self.schema_version,
            "name": self.name,
            "description": self.description,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "VaultManifest":
        return cls(
            name=str(data.get("name", "context-vault")),
            description=str(
                data.get(
                    "description",
                    "Vendor-neutral Git + MCP prompt, style-guide, and project memory vault.",
                )
            ),
            schema_version=str(data.get("schema_version", "1.0")),
            created_at=str(data.get("created_at") or utc_now_iso()),
        )


@dataclass
class VaultEntry:
    """A single portable context artifact stored as Markdown + frontmatter."""

    id: str
    kind: EntryKind
    title: str
    content: str
    tags: list[str] = field(default_factory=list)
    scope: list[str] = field(default_factory=lambda: ["*"])
    agents: list[str] = field(default_factory=lambda: ["*"])
    priority: int = 50
    version: str = "1.0.0"
    updated_at: str = field(default_factory=utc_now_iso)
    path: str | None = None

    @property
    def uri(self) -> str:
        return f"vault://{self.kind.value}/{self.id}"

    def matches_agent(self, agent: str | None) -> bool:
        if not agent or agent == "*":
            return True
        normalized = agent.strip().lower()
        targets = {a.strip().lower() for a in self.agents}
        return "*" in targets or "all" in targets or normalized in targets

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "kind": self.kind.value,
            "uri": self.uri,
            "title": self.title,
            "tags": list(self.tags),
            "scope": list(self.scope),
            "agents": list(self.agents),
            "priority": self.priority,
            "version": self.version,
            "updated_at": self.updated_at,
            "path": self.path,
            "content": self.content,
        }


@dataclass
class SearchResult:
    """Search hit for a vault entry with relevance score and excerpt."""

    entry: VaultEntry
    score: int
    snippet: str

    def to_dict(self) -> dict[str, object]:
        data = self.entry.to_dict()
        data["score"] = self.score
        data["snippet"] = self.snippet
        return data


@dataclass
class CommitRecord:
    """Git commit metadata for vault history tracking."""

    sha: str
    short_sha: str
    author: str
    date: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "sha": self.sha,
            "short_sha": self.short_sha,
            "author": self.author,
            "date": self.date,
            "message": self.message,
        }

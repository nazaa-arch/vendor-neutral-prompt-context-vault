"""Core ContextVault implementation for storing, querying, and versioning context."""

from __future__ import annotations

import json
from pathlib import Path
import re

from .frontmatter import parse_frontmatter, serialize_frontmatter
from .git_store import GitStore
from .models import (
    CommitRecord,
    EntryKind,
    SearchResult,
    VaultEntry,
    VaultManifest,
    utc_now_iso,
    validate_entry_id,
)


class VaultError(Exception):
    """Base error for vault operations."""


class EntryNotFoundError(VaultError):
    """Raised when a requested vault entry does not exist."""


DEFAULT_GITIGNORE = """# Local OS & editor noise
.DS_Store
Thumbs.db
.env
"""

SEED_ENTRIES: list[tuple[EntryKind, str, str, list[str], list[str], int, str]] = [
    (
        EntryKind.STYLE_GUIDE,
        "clean-architecture",
        "Clean Architecture & Error Handling",
        """Always keep domain logic independent of transport layers (CLI, HTTP, MCP).

- Validate external inputs at system boundaries and return explicit, actionable errors.
- Avoid hidden global state; pass repository or vault paths explicitly.
- Keep functions small, cohesive, and covered by unit tests.""",
        ["architecture", "quality", "general"],
        ["*"],
        90,
    ),
    (
        EntryKind.MEMORY,
        "project-conventions",
        "Project Memory & Stack Conventions",
        """Record stable architectural facts here so every AI coding agent shares the same baseline.

- Single source of truth: all prompts, style guides, and memory live in Git-tracked Markdown.
- Generated agent files (`AGENTS.md`, `CLAUDE.md`, `.cursorrules`) are build artifacts derived from the vault.
- Prefer zero-dependency standard library tooling for core CLI/MCP workflows.""",
        ["memory", "conventions"],
        ["*"],
        80,
    ),
    (
        EntryKind.PROMPT,
        "code-review",
        "Portable Security & Quality Code Review",
        """Review the target diff or module with the following checklist:

1. **Correctness & Edge Cases**: Identify off-by-one errors, unhandled nulls, or race conditions.
2. **Security**: Check path traversal, injection risks, and secret exposure.
3. **Maintainability**: Flag duplicated logic and unclear naming.
4. **Tests**: Verify critical paths and failure modes have deterministic assertions.

Output concise, file-and-line actionable findings ordered by severity.""",
        ["review", "security", "checklist"],
        ["*"],
        70,
    ),
]


class ContextVault:
    """Git-backed, vendor-neutral store for prompts, style guides, and project memory."""

    MANIFEST_FILE = "vault.json"

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).resolve()
        self.git = GitStore(self.root)

    @property
    def manifest_path(self) -> Path:
        return self.root / self.MANIFEST_FILE

    def is_initialized(self) -> bool:
        return self.manifest_path.exists()

    def init(
        self,
        name: str = "context-vault",
        description: str = "Vendor-neutral Git + MCP prompt, style-guide, and project memory vault.",
        *,
        git_init: bool = True,
        seed_examples: bool = False,
    ) -> VaultManifest:
        """Initialize the vault directory structure, manifest, and optional Git repository."""
        self.root.mkdir(parents=True, exist_ok=True)
        for kind in EntryKind:
            (self.root / kind.folder_name).mkdir(parents=True, exist_ok=True)

        if self.manifest_path.exists():
            manifest = self.load_manifest()
        else:
            manifest = VaultManifest(name=name, description=description)
            self.manifest_path.write_text(
                json.dumps(manifest.to_dict(), indent=2) + "\n",
                encoding="utf-8",
            )

        gitignore_path = self.root / ".gitignore"
        if not gitignore_path.exists():
            gitignore_path.write_text(DEFAULT_GITIGNORE, encoding="utf-8")

        if git_init:
            self.git.init()

        if seed_examples:
            for kind, entry_id, title, body, tags, scope, priority in SEED_ENTRIES:
                target = self._entry_path(kind, entry_id)
                if not target.exists():
                    self.put(
                        kind=kind,
                        entry_id=entry_id,
                        title=title,
                        content=body,
                        tags=tags,
                        scope=scope,
                        priority=priority,
                        auto_commit=False,
                    )

        if git_init:
            self.git.commit_paths(None, f"Initialize context vault '{manifest.name}'")

        return manifest

    def load_manifest(self) -> VaultManifest:
        if not self.manifest_path.exists():
            return VaultManifest(name=self.root.name or "context-vault")
        raw = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        return VaultManifest.from_dict(raw)

    def _entry_path(self, kind: EntryKind, entry_id: str) -> Path:
        safe_id = validate_entry_id(entry_id)
        return self.root / kind.folder_name / f"{safe_id}.md"

    def _rel_path(self, kind: EntryKind, entry_id: str) -> str:
        safe_id = validate_entry_id(entry_id)
        return f"{kind.folder_name}/{safe_id}.md"

    def _ensure_dirs(self) -> None:
        if not self.is_initialized():
            self.init(git_init=False)
        else:
            for kind in EntryKind:
                (self.root / kind.folder_name).mkdir(parents=True, exist_ok=True)

    def put(
        self,
        kind: EntryKind | str,
        entry_id: str,
        title: str,
        content: str,
        *,
        tags: list[str] | None = None,
        scope: list[str] | None = None,
        agents: list[str] | None = None,
        priority: int = 50,
        version: str = "1.0.0",
        auto_commit: bool = True,
        commit_message: str | None = None,
    ) -> VaultEntry:
        """Create or update a vault entry and optionally commit it to Git."""
        parsed_kind = kind if isinstance(kind, EntryKind) else EntryKind.parse(kind)
        safe_id = validate_entry_id(entry_id)
        self._ensure_dirs()

        cleaned_title = title.strip() or safe_id
        normalized_tags = _normalize_list(tags, default=[])
        normalized_scope = _normalize_list(scope, default=["*"])
        normalized_agents = _normalize_list(agents, default=["*"])
        clamped_priority = max(0, min(100, int(priority)))
        timestamp = utc_now_iso()

        rel_path = self._rel_path(parsed_kind, safe_id)
        file_path = self._entry_path(parsed_kind, safe_id)
        is_update = file_path.exists()

        metadata = {
            "id": safe_id,
            "kind": parsed_kind.value,
            "title": cleaned_title,
            "tags": normalized_tags,
            "scope": normalized_scope,
            "agents": normalized_agents,
            "priority": clamped_priority,
            "version": version.strip() or "1.0.0",
            "updated_at": timestamp,
        }
        serialized = serialize_frontmatter(metadata, content)
        file_path.write_text(serialized, encoding="utf-8")

        if auto_commit and self.git.is_repo():
            action = "Update" if is_update else "Add"
            msg = commit_message or f"{action} {parsed_kind.value}: {safe_id}"
            self.git.commit_paths([rel_path], msg)

        return VaultEntry(
            id=safe_id,
            kind=parsed_kind,
            title=cleaned_title,
            content=content.replace("\r\n", "\n").strip("\n"),
            tags=normalized_tags,
            scope=normalized_scope,
            agents=normalized_agents,
            priority=clamped_priority,
            version=metadata["version"],
            updated_at=timestamp,
            path=rel_path,
        )

    def get(self, kind: EntryKind | str, entry_id: str) -> VaultEntry:
        """Load a specific entry by kind and id."""
        parsed_kind = kind if isinstance(kind, EntryKind) else EntryKind.parse(kind)
        safe_id = validate_entry_id(entry_id)
        file_path = self._entry_path(parsed_kind, safe_id)
        if not file_path.exists():
            raise EntryNotFoundError(f"Entry not found: {parsed_kind.value}/{safe_id}")
        return self._read_file(file_path, parsed_kind)

    def resolve(self, reference: str) -> VaultEntry:
        """Resolve an entry by ``kind/id``, ``kind:id``, ``vault://kind/id``, or bare ``id``."""
        ref = reference.strip()
        if ref.startswith("vault://"):
            ref = ref[len("vault://") :]
        if "/" in ref or ":" in ref:
            sep = "/" if "/" in ref else ":"
            raw_kind, raw_id = ref.split(sep, 1)
            return self.get(EntryKind.parse(raw_kind), raw_id)

        safe_id = validate_entry_id(ref)
        matches: list[VaultEntry] = []
        for kind in EntryKind:
            candidate = self._entry_path(kind, safe_id)
            if candidate.exists():
                matches.append(self._read_file(candidate, kind))
        if not matches:
            raise EntryNotFoundError(f"No entry found with id '{safe_id}'")
        if len(matches) > 1:
            kinds = ", ".join(m.kind.value for m in matches)
            raise VaultError(
                f"Ambiguous entry id '{safe_id}' exists in multiple kinds ({kinds}). Specify kind/{safe_id}."
            )
        return matches[0]

    def _read_file(self, file_path: Path, kind: EntryKind) -> VaultEntry:
        raw = file_path.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(raw)
        entry_id = str(meta.get("id") or file_path.stem)
        title = str(meta.get("title") or entry_id)
        tags = _coerce_str_list(meta.get("tags"), default=[])
        scope = _coerce_str_list(meta.get("scope"), default=["*"])
        agents = _coerce_str_list(meta.get("agents"), default=["*"])
        priority_raw = meta.get("priority", 50)
        try:
            priority = int(priority_raw)
        except (TypeError, ValueError):
            priority = 50
        version = str(meta.get("version") or "1.0.0")
        updated_at = str(meta.get("updated_at") or "")
        rel_path = f"{kind.folder_name}/{file_path.name}"

        return VaultEntry(
            id=entry_id,
            kind=kind,
            title=title,
            content=body.strip("\n"),
            tags=tags,
            scope=scope,
            agents=agents,
            priority=priority,
            version=version,
            updated_at=updated_at,
            path=rel_path,
        )

    def list_entries(
        self,
        kind: EntryKind | str | None = None,
        *,
        tag: str | None = None,
        agent: str | None = None,
    ) -> list[VaultEntry]:
        """List vault entries filtered optionally by kind, tag, or target agent."""
        kinds = (
            [kind if isinstance(kind, EntryKind) else EntryKind.parse(kind)]
            if kind is not None
            else list(EntryKind)
        )
        normalized_tag = tag.strip().lower() if tag else None

        entries: list[VaultEntry] = []
        for current_kind in kinds:
            folder = self.root / current_kind.folder_name
            if not folder.exists():
                continue
            for md_file in sorted(folder.glob("*.md")):
                entry = self._read_file(md_file, current_kind)
                if normalized_tag and normalized_tag not in {t.lower() for t in entry.tags}:
                    continue
                if not entry.matches_agent(agent):
                    continue
                entries.append(entry)

        entries.sort(key=lambda e: (-e.priority, e.kind.value, e.id))
        return entries

    def search(
        self,
        query: str,
        *,
        kind: EntryKind | str | None = None,
        tag: str | None = None,
        agent: str | None = None,
        limit: int = 20,
    ) -> list[SearchResult]:
        """Search entries across id, title, tags, scope, and content."""
        terms = [t for t in re.split(r"\s+", query.strip().lower()) if t]
        candidates = self.list_entries(kind=kind, tag=tag, agent=agent)
        if not terms:
            return [
                SearchResult(entry=e, score=e.priority, snippet=_excerpt(e.content))
                for e in candidates[:limit]
            ]

        hits: list[SearchResult] = []
        for entry in candidates:
            score = 0
            id_low = entry.id.lower()
            title_low = entry.title.lower()
            tags_low = " ".join(entry.tags).lower()
            scope_low = " ".join(entry.scope).lower()
            body_low = entry.content.lower()

            for term in terms:
                if term in id_low:
                    score += 40
                if term in title_low:
                    score += 30
                if term in tags_low:
                    score += 25
                if term in scope_low:
                    score += 15
                if term in body_low:
                    score += 10 + min(10, body_low.count(term) * 2)

            if score > 0:
                hits.append(
                    SearchResult(
                        entry=entry,
                        score=score,
                        snippet=_excerpt(entry.content, terms=terms),
                    )
                )

        hits.sort(key=lambda h: (-h.score, -h.entry.priority, h.entry.id))
        return hits[: max(1, limit)]

    def delete(
        self,
        kind: EntryKind | str,
        entry_id: str,
        *,
        auto_commit: bool = True,
        commit_message: str | None = None,
    ) -> str:
        """Delete an entry from the vault and commit the removal to Git."""
        parsed_kind = kind if isinstance(kind, EntryKind) else EntryKind.parse(kind)
        safe_id = validate_entry_id(entry_id)
        file_path = self._entry_path(parsed_kind, safe_id)
        if not file_path.exists():
            raise EntryNotFoundError(f"Entry not found: {parsed_kind.value}/{safe_id}")

        rel_path = self._rel_path(parsed_kind, safe_id)
        file_path.unlink()

        if auto_commit and self.git.is_repo():
            msg = commit_message or f"Delete {parsed_kind.value}: {safe_id}"
            self.git.commit_paths([rel_path], msg)

        return rel_path

    def history(
        self,
        kind: EntryKind | str | None = None,
        entry_id: str | None = None,
        *,
        limit: int = 20,
    ) -> list[CommitRecord]:
        """Return Git commit history for the whole vault or a single entry."""
        rel_path: str | None = None
        if kind is not None and entry_id is not None:
            parsed_kind = kind if isinstance(kind, EntryKind) else EntryKind.parse(kind)
            rel_path = self._rel_path(parsed_kind, entry_id)
        return self.git.log(rel_path=rel_path, limit=limit)

    def restore(
        self,
        kind: EntryKind | str,
        entry_id: str,
        sha: str,
        *,
        auto_commit: bool = True,
    ) -> VaultEntry:
        """Restore an entry's contents from a historical Git commit."""
        parsed_kind = kind if isinstance(kind, EntryKind) else EntryKind.parse(kind)
        safe_id = validate_entry_id(entry_id)
        rel_path = self._rel_path(parsed_kind, safe_id)
        historical_raw = self.git.show_file(sha, rel_path)
        meta, body = parse_frontmatter(historical_raw)
        return self.put(
            kind=parsed_kind,
            entry_id=safe_id,
            title=str(meta.get("title") or safe_id),
            content=body,
            tags=_coerce_str_list(meta.get("tags"), default=[]),
            scope=_coerce_str_list(meta.get("scope"), default=["*"]),
            agents=_coerce_str_list(meta.get("agents"), default=["*"]),
            priority=int(meta.get("priority", 50)),
            version=str(meta.get("version") or "1.0.0"),
            auto_commit=auto_commit,
            commit_message=f"Restore {parsed_kind.value}: {safe_id} from {sha[:8]}",
        )


def _normalize_list(items: list[str] | None, *, default: list[str]) -> list[str]:
    if not items:
        return list(default)
    seen: list[str] = []
    for item in items:
        cleaned = item.strip()
        if cleaned and cleaned not in seen:
            seen.append(cleaned)
    return seen or list(default)


def _coerce_str_list(value: object, *, default: list[str]) -> list[str]:
    if isinstance(value, list):
        return _normalize_list([str(v) for v in value], default=default)
    if isinstance(value, str) and value.strip():
        return _normalize_list([value], default=default)
    return list(default)


def _excerpt(content: str, *, terms: list[str] | None = None, max_len: int = 160) -> str:
    compact = " ".join(line.strip() for line in content.splitlines() if line.strip())
    if len(compact) <= max_len:
        return compact
    if terms:
        low = compact.lower()
        for term in terms:
            idx = low.find(term)
            if idx != -1:
                start = max(0, idx - 45)
                end = min(len(compact), start + max_len)
                prefix = "..." if start > 0 else ""
                suffix = "..." if end < len(compact) else ""
                return f"{prefix}{compact[start:end].strip()}{suffix}"
    return compact[: max_len - 3].rstrip() + "..."

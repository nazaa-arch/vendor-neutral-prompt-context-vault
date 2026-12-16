"""Vendor-neutral Git + MCP prompt, style-guide, and project memory vault."""

from .exporters import EXPORT_TARGETS, export_entries, sync_targets
from .mcp_server import MCPServer
from .models import CommitRecord, EntryKind, SearchResult, VaultEntry, VaultManifest
from .vault import ContextVault, EntryNotFoundError, VaultError

__all__ = [
    "CommitRecord",
    "ContextVault",
    "EXPORT_TARGETS",
    "EntryKind",
    "EntryNotFoundError",
    "MCPServer",
    "SearchResult",
    "VaultEntry",
    "VaultError",
    "VaultManifest",
    "export_entries",
    "sync_targets",
]

__version__ = "0.1.0"

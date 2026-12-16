"""Command-line interface for the Vendor-Neutral Prompt & Context Vault."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .exporters import EXPORT_TARGETS, export_entries, sync_targets
from .mcp_server import MCPServer
from .models import EntryKind
from .vault import ContextVault, VaultError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="context-vault",
        description="Vendor-neutral Git + MCP vault for prompts, style guides, and project memory.",
    )
    parser.add_argument(
        "--vault",
        default=".",
        help="Path to the context vault root directory (default: current directory).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON where applicable.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # init
    init_p = subparsers.add_parser("init", help="Initialize a new Git-backed context vault.")
    init_p.add_argument("--name", default="context-vault", help="Vault name.")
    init_p.add_argument(
        "--description",
        default="Vendor-neutral Git + MCP prompt, style-guide, and project memory vault.",
        help="Vault description.",
    )
    init_p.add_argument("--seed", action="store_true", help="Include starter prompt/style/memory files.")
    init_p.add_argument("--no-git", action="store_true", help="Skip Git initialization.")

    # add / upsert
    add_p = subparsers.add_parser("add", help="Add or update a prompt, style guide, or memory entry.")
    add_p.add_argument("kind", choices=[k.value for k in EntryKind], help="Entry category.")
    add_p.add_argument("id", help="Entry slug identifier (e.g., code-review).")
    add_p.add_argument("--title", required=True, help="Human-readable entry title.")
    add_p.add_argument("--content", help="Markdown body text (omit when using --file or stdin).")
    add_p.add_argument("--file", dest="content_file", help="Read Markdown body from file.")
    add_p.add_argument("--tags", default="", help="Comma-separated tags.")
    add_p.add_argument("--scope", default="*", help="Comma-separated scopes (e.g., python,api).")
    add_p.add_argument("--agents", default="*", help="Comma-separated target agents (default: *).")
    add_p.add_argument("--priority", type=int, default=50, help="Priority 0..100 (default: 50).")
    add_p.add_argument("--no-commit", action="store_true", help="Do not create a Git commit.")

    # get
    get_p = subparsers.add_parser("get", help="Read a vault entry.")
    get_p.add_argument("ref", help="Entry reference (kind/id or bare id).")

    # list
    list_p = subparsers.add_parser("list", help="List vault entries.")
    list_p.add_argument("--kind", choices=[k.value for k in EntryKind], help="Filter by kind.")
    list_p.add_argument("--tag", help="Filter by tag.")
    list_p.add_argument("--agent", help="Filter by target agent.")

    # search
    search_p = subparsers.add_parser("search", help="Search entries by keyword.")
    search_p.add_argument("query", help="Search query string.")
    search_p.add_argument("--kind", choices=[k.value for k in EntryKind], help="Filter by kind.")
    search_p.add_argument("--tag", help="Filter by tag.")
    search_p.add_argument("--agent", help="Filter by target agent.")
    search_p.add_argument("--limit", type=int, default=20, help="Maximum hits to return.")

    # delete
    del_p = subparsers.add_parser("delete", help="Delete an entry and commit removal to Git.")
    del_p.add_argument("kind", choices=[k.value for k in EntryKind], help="Entry category.")
    del_p.add_argument("id", help="Entry identifier.")
    del_p.add_argument("--no-commit", action="store_true", help="Do not create a Git commit.")

    # history
    hist_p = subparsers.add_parser("history", help="Show Git commit history.")
    hist_p.add_argument("--kind", choices=[k.value for k in EntryKind], help="Optional kind filter.")
    hist_p.add_argument("--id", help="Optional entry id filter (requires --kind).")
    hist_p.add_argument("--limit", type=int, default=20, help="Maximum commits.")

    # restore
    rest_p = subparsers.add_parser("restore", help="Restore an entry from a Git commit SHA.")
    rest_p.add_argument("kind", choices=[k.value for k in EntryKind], help="Entry category.")
    rest_p.add_argument("id", help="Entry identifier.")
    rest_p.add_argument("sha", help="Git commit SHA.")

    # export
    exp_p = subparsers.add_parser(
        "export",
        help="Render or sync portable instruction files (AGENTS.md, CLAUDE.md, .cursorrules, etc.).",
    )
    exp_p.add_argument(
        "--target",
        default="agents-md",
        choices=sorted(EXPORT_TARGETS.keys()),
        help="Single export target format (default: agents-md).",
    )
    exp_p.add_argument("--tag", help="Only export entries matching this tag.")
    exp_p.add_argument("--output", help="Write rendered output to this file path instead of stdout.")
    exp_p.add_argument(
        "--sync-dir",
        help="Write all default agent files (AGENTS.md, CLAUDE.md, .cursorrules, Copilot) into this directory.",
    )

    # mcp
    subparsers.add_parser("mcp", help="Start the stdio Model Context Protocol (MCP) server.")

    return parser


def _split_csv(raw: str) -> list[str]:
    return [part.strip() for part in raw.split(",") if part.strip()]


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    vault = ContextVault(args.vault)

    try:
        if args.command == "init":
            manifest = vault.init(
                name=args.name,
                description=args.description,
                git_init=not args.no_git,
                seed_examples=args.seed,
            )
            if args.json:
                print(json.dumps(manifest.to_dict(), indent=2))
            else:
                print(f"Initialized vault '{manifest.name}' at {vault.root}")
            return 0

        if args.command == "add":
            if args.content is not None:
                body = args.content
            elif args.content_file:
                body = Path(args.content_file).read_text(encoding="utf-8")
            elif not sys.stdin.isatty():
                body = sys.stdin.read()
            else:
                raise VaultError("Provide --content, --file, or pipe Markdown content via stdin.")

            entry = vault.put(
                kind=args.kind,
                entry_id=args.id,
                title=args.title,
                content=body,
                tags=_split_csv(args.tags),
                scope=_split_csv(args.scope),
                agents=_split_csv(args.agents),
                priority=args.priority,
                auto_commit=not args.no_commit,
            )
            if args.json:
                print(json.dumps(entry.to_dict(), indent=2))
            else:
                print(f"Saved {entry.uri} -> {entry.path}")
            return 0

        if args.command == "get":
            entry = vault.resolve(args.ref)
            if args.json:
                print(json.dumps(entry.to_dict(), indent=2))
            else:
                print(f"# {entry.title} ({entry.uri})\n")
                print(entry.content)
            return 0

        if args.command == "list":
            entries = vault.list_entries(kind=args.kind, tag=args.tag, agent=args.agent)
            if args.json:
                print(json.dumps([e.to_dict() for e in entries], indent=2))
            else:
                if not entries:
                    print("No entries found.")
                for e in entries:
                    tags_str = f" [{', '.join(e.tags)}]" if e.tags else ""
                    print(f"- {e.uri} (p={e.priority}) — {e.title}{tags_str}")
            return 0

        if args.command == "search":
            hits = vault.search(
                args.query,
                kind=args.kind,
                tag=args.tag,
                agent=args.agent,
                limit=args.limit,
            )
            if args.json:
                print(json.dumps([h.to_dict() for h in hits], indent=2))
            else:
                if not hits:
                    print("No matching entries found.")
                for h in hits:
                    print(f"- [{h.score}] {h.entry.uri} — {h.entry.title}")
                    if h.snippet:
                        print(f"  {h.snippet}")
            return 0

        if args.command == "delete":
            rel = vault.delete(args.kind, args.id, auto_commit=not args.no_commit)
            if args.json:
                print(json.dumps({"deleted": rel}, indent=2))
            else:
                print(f"Deleted {rel}")
            return 0

        if args.command == "history":
            records = vault.history(kind=args.kind, entry_id=args.id, limit=args.limit)
            if args.json:
                print(json.dumps([r.to_dict() for r in records], indent=2))
            else:
                if not records:
                    print("No commits recorded.")
                for r in records:
                    print(f"{r.short_sha} {r.date} {r.author}: {r.message}")
            return 0

        if args.command == "restore":
            entry = vault.restore(args.kind, args.id, args.sha)
            if args.json:
                print(json.dumps(entry.to_dict(), indent=2))
            else:
                print(f"Restored {entry.uri} from {args.sha}")
            return 0

        if args.command == "export":
            if args.sync_dir:
                written = sync_targets(vault, args.sync_dir, tag=args.tag)
                if args.json:
                    print(json.dumps({k: str(v) for k, v in written.items()}, indent=2))
                else:
                    for target_id, path in written.items():
                        print(f"Synced {target_id} -> {path}")
                return 0

            rendered = export_entries(vault, target=args.target, tag=args.tag)
            if args.output:
                out_path = Path(args.output)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(rendered, encoding="utf-8")
                if args.json:
                    print(json.dumps({"target": args.target, "output": str(out_path)}, indent=2))
                else:
                    print(f"Exported {args.target} -> {out_path}")
            else:
                print(rendered, end="")
            return 0

        if args.command == "mcp":
            MCPServer(vault).serve_stdio()
            return 0

    except (VaultError, ValueError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

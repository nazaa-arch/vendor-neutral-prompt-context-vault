# Vendor-Neutral Prompt & Context Vault (`Git + MCP`)

[![CI](https://github.com/nazaa-arch/vendor-neutral-prompt-context-vault/actions/workflows/ci.yml/badge.svg)](https://github.com/nazaa-arch/vendor-neutral-prompt-context-vault/actions/workflows/ci.yml) ![Update](https://img.shields.io/badge/label-update%20%7C%202026--12--19-2ea44f) ![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

An open, Git-backed **Prompt, Style-Guide, and Project Memory Vault** exposed over the **Model Context Protocol (MCP)** and portable format exporters (`AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `.github/copilot-instructions.md`, `.windsurfrules`, and JSON bundles).

Built to solve context fragmentation across AI coding agents: keep one human-readable, Git-versioned Markdown vault as your single source of truth, and let any coding agent consume it live via MCP or generated instruction files.

## Key Features

- **Zero-dependency Python Core (`stdlib` only)**: Runs out of the box on Python 3.10+ with zero `pip install` requirements.
- **Portable Markdown + Frontmatter Storage**: Organizes context into `prompts/`, `style-guides/`, and `memory/` with a custom stdlib frontmatter parser.
- **Git-Native Versioning**: Automatic or explicit commits for every add/update/delete, plus commit log inspection (`history`) and point-in-time recovery (`restore`).
- **Full MCP Stdio Server (`python -m context_vault mcp`)**: Implements JSON-RPC 2.0 (`initialize`, `tools/list`, `tools/call`, `resources/list`, `resources/read`, `prompts/list`, `prompts/get`) with both NDJSON and `Content-Length` stdio framing.
- **Vendor-Neutral Exporters**: Render or sync `AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `.github/copilot-instructions.md`, `.windsurfrules`, or `context-bundle.json` from the same vault.
- **TypeScript & Next.js Dashboard Starter**: Includes `src/lib/` TypeScript mirrors and a Next.js App Router explorer (`src/app/page.tsx`) + API route (`/api/vault`) for browsing, filtering, and previewing exported bundles.

## Architecture

```text
vendor-neutral-prompt-context-vault/
├── context_vault/            # Zero-dependency Python package
│   ├── models.py             # EntryKind, VaultEntry, VaultManifest, CommitRecord
│   ├── frontmatter.py        # Pure-stdlib YAML-subset frontmatter parser/serializer
│   ├── git_store.py          # Git CLI wrapper (init, commit, log, diff, show)
│   ├── vault.py              # ContextVault CRUD, search, history, restore
│   ├── exporters.py          # AGENTS.md, CLAUDE.md, .cursorrules, Copilot, Windsurf, JSON
│   ├── mcp_server.py         # JSON-RPC 2.0 MCP stdio server (tools, resources, prompts)
│   └── cli.py                # CLI entrypoint (`python -m context_vault`)
├── src/                      # TypeScript + Next.js App Router dashboard
│   ├── lib/                  # TS frontmatter parser, vault loader, search, exporters
│   ├── components/           # Accessible interactive VaultExplorer client UI
│   └── app/                  # Page & `/api/vault` route handler
├── vault-example/            # Starter sample vault (prompts, style-guides, memory)
└── tests/                    # Comprehensive Python unittest suite
```

## Installation & Quickstart

### 1. Python CLI & MCP Server (Zero external dependencies)

```bash
# Optional editable install for the `context-vault` console script
pip install -e .

# Or run directly with Python
python -m context_vault --help
```

### 2. Initialize a Vault and Store Context

```bash
# Initialize a new Git-backed vault with starter entries
python -m context_vault --vault ./my-vault init --name "acme-backend" --seed

# Add a reusable style guide
python -m context_vault --vault ./my-vault add style-guide python-typing \
  --title "Strict Python Typing" \
  --tags "python,typing" \
  --priority 95 \
  --content "Use explicit type annotations on all public functions and dataclasses."

# Search across titles, tags, scopes, and bodies
python -m context_vault --vault ./my-vault search "typing"

# Export to AGENTS.md, CLAUDE.md, .cursorrules, and GitHub Copilot at once
python -m context_vault --vault ./my-vault export --sync-dir ./target-repo

# View Git commit history for an entry
python -m context_vault --vault ./my-vault history --kind style-guide --id python-typing
```

### 3. Connect Any MCP-Compatible AI Coding Agent

Point your MCP client (Claude Desktop, Cursor, Antigravity, VS Code, etc.) at the stdio server:

```json
{
  "mcpServers": {
    "context-vault": {
      "command": "python",
      "args": ["-m", "context_vault", "--vault", "./vault-example", "mcp"]
    }
  }
}
```

Exposed MCP capabilities:
- **Tools**: `vault_list`, `vault_search`, `vault_get`, `vault_upsert`, `vault_history`, `vault_export`
- **Resources**: `vault://prompt/<id>`, `vault://style-guide/<id>`, `vault://memory/<id>`
- **Prompts**: All `prompt` entries exposed as MCP prompts with optional `context` argument interpolation

### 4. Next.js Dashboard Starter (Optional)

```bash
npm install
CONTEXT_VAULT_PATH=./vault-example npm run dev
```

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT — Copyright (c) 2026 Muhammad Naza Firmansyah. See [LICENSE](LICENSE).

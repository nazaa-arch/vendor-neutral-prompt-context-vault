---
id: architecture-decisions
kind: memory
title: Architecture Decision Record — Git + MCP Single Source of Truth
tags: [adr, mcp, portability]
scope: [*]
agents: [*]
priority: 95
version: 1.0.0
updated_at: 2026-12-17T00:00:00Z
---

- **Decision**: Store all prompts, style guides, and project memory as plain Markdown with YAML frontmatter in Git.
- **Why**: Avoid vendor lock-in amid fragmented agent instruction formats (`AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `.github/copilot-instructions.md`).
- **Consumption**: Agents query live context via the `context-vault` MCP server or receive generated sync files from `context-vault export --sync-dir`.

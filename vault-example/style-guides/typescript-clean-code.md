---
id: typescript-clean-code
kind: style-guide
title: TypeScript & Next.js Clean Code Standards
tags: [typescript, nextjs, style]
scope: [frontend, src]
agents: [*]
priority: 90
version: 1.0.0
updated_at: 2026-12-17T00:00:00Z
---

Follow these conventions across all TypeScript and Next.js modules:

- Enable `strict: true` and avoid `any` in public interfaces or domain models.
- Keep domain logic (frontmatter parsing, vault resolution, exporters) inside `src/lib/` independent of React components.
- Prefer Server Components for filesystem reads and explicit Route Handlers for mutations or exports.
- Use semantic HTML landmarks (`main`, `nav`, `section`) and accessible labels on interactive controls.

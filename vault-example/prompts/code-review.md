---
id: code-review
kind: prompt
title: Portable Security & Quality Code Review
tags: [review, security, checklist]
scope: [*]
agents: [*]
priority: 80
version: 1.0.0
updated_at: 2026-12-17T00:00:00Z
---

Review the target diff or module with the following checklist:

1. **Correctness & Edge Cases**: Identify off-by-one errors, unhandled nulls, or race conditions.
2. **Security**: Validate inputs at boundaries, prevent path traversal, and check for leaked credentials.
3. **Maintainability**: Flag duplicated logic, deep nesting, and unclear naming.
4. **Tests**: Verify critical paths and failure modes have deterministic assertions.

Return concise, file-and-line actionable findings ordered by severity.

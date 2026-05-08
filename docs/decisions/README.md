# Architecture Decision Records

This directory holds Mealie's architecture decisions in **MADR v4** form — see [ADR-0000](0000-record-architecture-decisions.md) for the meta-decision that established the practice.

## How to read

Newcomers: read the latest 3–5 ADRs end-to-end, in order, before proposing a structural change. Each ADR records *what* was decided, *why* (Context + Drivers), *what alternatives* were considered, *what the trade-offs are* (Consequences), and *how compliance is confirmed*.

## How to write

Use the [`document-decision` skill](../../.claude/skills/document-decision/SKILL.md). Don't deviate from the canonical MADR v4 headings — CI parses on them.

## Index

| # | Title | Status | Date |
|---|---|---|---|
| [0000](0000-record-architecture-decisions.md) | Record architecture decisions | accepted | 2026-05-08 |
| [0001](0001-adopt-layered-architecture.md) | Adopt a classical layered architecture, enforced by import-linter | accepted | 2026-05-08 |
| [0002](0002-introduce-litellm-sidecar.md) | Route LLM calls through a LiteLLM sidecar | accepted | 2026-05-08 |
| [0003](0003-llm-wrapper-validate-and-retry.md) | Add an in-house validate-and-retry boundary to the LLM wrapper | accepted | 2026-05-08 |

## Conventions

- **Filename:** `NNNN-short-slug.md`, monotonic; pad to 4 digits.
- **Number:** the next available integer. Reserve numbers in PR descriptions if multiple ADRs land in the same window.
- **Status:** `proposed` → `accepted` → optionally `deprecated` or `superseded by ADR-NNNN`. Once `accepted`, the body is immutable; updates land as a new ADR that supersedes.
- **Cross-references:** when an arc42 chapter (especially 4 or 5) leans on an ADR, link to the ADR rather than restating its content. See [`docs/arc42/09-architecture-decisions.md`](../arc42/09-architecture-decisions.md).

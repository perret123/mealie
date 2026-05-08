# AGENTS.md

> Single source of truth for cross-tool dev guardrails (Claude Code, Cursor, Codex, etc.).
> `CLAUDE.md` is a symlink to this file. Never duplicate.

## Architecture docs

- arc42 chapters live in [`docs/arc42/`](docs/arc42/). Use the [`arc42` skill](.claude/skills/arc42/SKILL.md) for authoring rules.
- The first-pass orientation document is [`SYSTEM_OVERVIEW.md`](SYSTEM_OVERVIEW.md). Use the [`system-overview` skill](.claude/skills/system-overview/SKILL.md) only to *replace* it on a major restructure — small updates go into the relevant arc42 chapter.
- The internal import graph is [`docs/architecture/grimp.dot`](docs/architecture/grimp.dot); regenerate with `uv run --with grimp python - <<'PY' …` (recipe in [`mealie-two-parts.md`](mealie-two-parts.md) Step 1.2b) after structural changes.

## Architecture decisions

- All architectural decisions live in [`docs/decisions/`](docs/decisions/README.md). Read the latest 3–5 before proposing structural changes.
- Use the [`document-decision` skill](.claude/skills/document-decision/SKILL.md) when authoring a new ADR. ADRs are MADR v4 — heading names and frontmatter fields are exact.
- Once `status: accepted`, an ADR is immutable. Updates land as a new ADR with `status: "superseded by ADR-NNNN"`.

## Architecture model

- LikeC4 sources in [`docs/architecture/*.c4`](docs/architecture/). Four C4 levels: SystemContext, Container, Component, Code (one Code view per top-level package, modules grouped by sub-package).
- Query via the `likec4` MCP server (configured in [`.mcp.json`](.mcp.json)) before proposing structural changes — do not re-derive from source.
- Use the [`likec4-dsl` skill](.claude/skills/likec4-dsl/SKILL.md) for authoring; structural code changes must update the matching `.c4` view in the same commit.
- The Component and Code views' nodes/edges are **derived from `docs/architecture/grimp.dot`** by [`docs/architecture/_derive.py`](docs/architecture/_derive.py). Regenerate after any structural change: `uv run --no-project python docs/architecture/_derive.py && npx -y likec4 validate --ignore-layout docs/architecture`.

## Layered architecture

- Layers (top → bottom): `routes`, `services`, `repos`, `db`. See [ADR-0001](docs/decisions/0001-adopt-layered-architecture.md).
- Cross-cutting (no layer): `schema`, `core`, `pkgs`. Cross-cutting packages must not import any application layer; `pkgs` additionally must not import `schema` or `core`.
- Enforced by `import-linter`; `uv run lint-imports` must stay green.
- Close a violation by **removing** its `ignore_imports` line via a refactor — never by relaxing the contract. See ADR-0001 §Decision Outcome and [`docs/architecture/layering-analysis.md`](docs/architecture/layering-analysis.md) for the ranked cure list.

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

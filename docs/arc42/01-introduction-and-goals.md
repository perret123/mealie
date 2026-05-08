# 1. Introduction and Goals

> Audience: anyone joining Mealie development. Read this first; the rest of arc42 builds on these goals.

## What Mealie is

Mealie is a self-hosted recipe manager — a single FastAPI/Nuxt application a household runs themselves to store, organise, scrape, and plan meals from their own recipe collection. Source: `README.md` (project framing) and `mealie/app.py:14,100` (FastAPI entry).

UNVERIFIED: there is no formal stated business-goal document in the repo. The framing below is reconstructed from `README.md` and the feature surface visible in `mealie/routes/__init__.py:3-18`. Reviewers should ratify or correct before this chapter is treated as canonical.

## Top 3 quality attributes (testable scenarios)

| # | Attribute | Scenario |
|---|---|---|
| 1 | **API stability** | When a non-breaking release is published, every byte of `/openapi.json` is unchanged. Mechanism: syrupy snapshot test in `tests/unit_tests/test_openapi_snapshot.py` (added in step 1.6a), gated by CI. |
| 2 | **Self-hostability with sane defaults** | When a fresh user runs `task setup && task py` (or `docker compose up`) on commodity hardware, Mealie is reachable on the configured port within 60 seconds with SQLite, no human config required beyond optional secrets. Mechanism: smoke test in `tests/` plus the `Taskfile.yml` `setup` / `py` recipes. |
| 3 | **Multi-tenant isolation** | When user A in household H1 issues `GET /api/recipes/{id}` for a recipe owned by household H2, the response is 404 (not 200, not 403 with leaked metadata). Mechanism: integration tests under `tests/`, enforced at the repository layer (e.g. `mealie/repos/repository_recipes.py`). |

The pattern is "when X, system responds with Y within Z" — non-testable adjectives like "fast" or "secure" are explicitly excluded (see [skill rules](../../.claude/skills/arc42/SKILL.md), chapter-10 discipline).

## Top 3 stakeholder groups

| Stakeholder | What they need from Mealie | What they don't tolerate |
|---|---|---|
| **End users** (home cooks) | Ad-free, paywall-free recipe collection with mobile-friendly UI, search, scraping, meal planning, shopping lists. | UI regressions, lost recipes after upgrade. |
| **Self-hosters** | Single-container deployment with a documented backup/restore path; small image, low memory, predictable migrations via alembic. | Required external SaaS deps; breaking schema changes without an alembic forward path. |
| **Open-source contributors** | Layered architecture, ADRs, tests, AGENTS.md as a single source of dev guardrails; low onboarding cost. | Hidden coupling between layers; undocumented "magic". |

## Reading order for newcomers

1. This chapter (Why does Mealie exist? Who is it for?).
2. [Chapter 3 — Context and Scope](03-context-and-scope.md) (What's in / out, who do we talk to?).
3. [Chapter 5 — Building Block View](05-building-block-view.md) (Which package owns what?).
4. [Chapter 9 → `docs/decisions/`](09-architecture-decisions.md) (Why is anything the way it is?).

The remaining chapters (2, 4, 6–8, 10–12) grow as decisions accrue — see [skill guidance](../../.claude/skills/arc42/SKILL.md): "Chapters are optional if empty. Better to have 8 substantive chapters than 12 skeleton-filled ones."

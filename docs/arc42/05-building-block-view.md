# 5. Building Block View

> The static structure: which package owns which concern, and how they connect. Sourced from the import graph in [`docs/architecture/grimp.dot`](../architecture/grimp.dot) (306 modules, 1573 internal `mealie.*` edges) and the per-folder reads in [`SYSTEM_OVERVIEW.md`](../../SYSTEM_OVERVIEW.md).

## Top-level package map

```mermaid
flowchart TB
  subgraph layers["Application layers (top → bottom)"]
    direction TB
    routes["mealie.routes\nFastAPI controllers"]
    services["mealie.services\nbusiness logic + integrations"]
    repos["mealie.repos\ndata access"]
    db["mealie.db\nSQLAlchemy 2.0 + alembic"]
    routes --> services --> repos --> db
  end

  subgraph cross["Cross-cutting (importable by any layer; no layer)"]
    direction TB
    schema["mealie.schema\nPydantic 2 DTOs"]
    core["mealie.core\nsettings, security, deps, logging"]
    pkgs["mealie.pkgs\ncache, i18n, img, safehttp, stats"]
  end

  routes -.uses.-> schema
  services -.uses.-> schema
  repos -.uses.-> schema
  routes -.uses.-> core
  services -.uses.-> core
  repos -.uses.-> core
  db -.uses.-> core
  services -.uses.-> pkgs

  middleware["mealie.middleware\nLocale, GZip, Session"] --> routes
  scheduler["mealie.services.scheduler\ndaily / hourly / minutely jobs"] --> services
```

Layer order and the "cross-cutting" set are encoded in [ADR-0001](../decisions/0001-adopt-layered-architecture.md); the import-linter contracts in `pyproject.toml` translate it verbatim and `lint-imports` gates every PR. As of HEAD, **72 grandfathered edges remain** in `ignore_imports`; the highest-damage edge (`mealie.schema/_mealie/mealie_model.py:11-15` importing SQLAlchemy types and `mealie.db.models._model_base.SqlAlchemyBase`) is unchanged and is tracked as a follow-up cure in [`docs/architecture/layering-analysis.md`](../architecture/layering-analysis.md). The first cure (step 1.7 of the AAC-foundation exercise) closed the lone services↛routes entry by moving `publish_list_item_events` from `mealie/routes/households/controller_shopping_lists.py` to `mealie/services/household_services/shopping_lists.py`.

## Per-package responsibilities

### `mealie.routes` — controllers
14 sub-routers, each mounted under `/api/*` in `mealie/routes/__init__.py:20-35`: `app`, `auth`, `users`, `households`, `groups`, `recipe`, `organizers`, `shared`, `comments`, `parser`, `unit_and_foods`, `admin`, `validators`, `explore`. Plus `mealie/routes/media/` (image streaming, mounted at `/media/*` via `mealie/app.py:151`) and `mealie/routes/utility_routes.py` (health/utility, mounted at `mealie/app.py:152`). FastAPI dependency injection threads the request through `mealie.core.dependencies`. Routes orchestrate; they do not contain SQLAlchemy queries (verifying this by `grep` is part of the step 1.4 enforcement).

### `mealie.services` — business logic + integrations
18 sub-packages, the biggest ones being:
- `recipe/` — recipe domain (CRUD orchestration, exports, timeline events).
- `scraper/` — fetches remote HTML and turns it into a Mealie recipe via `recipe-scrapers` and `httpx-curl-cffi`. Notable seam: tolerant of third-party failure (e.g. AllRecipes 460 observed in step 1.1 testing).
- `parser_services/` — local NLP ingredient parsing via `ingredient-parser-nlp` (`pyproject.toml:49`).
- `openai/` — **single boundary** for the OpenAI SDK. `mealie/services/openai/openai.py:10-12` is the only file in the codebase that imports `openai`, `AsyncOpenAI`, or `ChatCompletion`. Step 2.2c re-points this module at the LiteLLM gateway.
- `scheduler/` — `SchedulerRegistry` + cadence-specific job lists. Bootstrapped from `mealie/app.py:127-144`.
- `event_bus_service/` — application events; UNVERIFIED: integrates with MQTT (`paho-mqtt`, `pyproject.toml:41`) and/or Apprise notifiers (`pyproject.toml:17`).
- `seeder/`, `migrations/`, `backups_v2/`, `exporter/`, `urls/`, `analytics/`, `query_filter/`, `email/`, `_base_service/`, `group_services/`, `household_services/`, `user_services/` — supporting services.

### `mealie.repos` — data access
Repository pattern. `mealie/repos/repository_generic.py:11-15` defines a typed generic CRUD repository on top of SQLAlchemy 2.0; `mealie/repos/repository_factory.py` builds the concrete set bound to a session. Concrete repos: `repository_recipes`, `repository_users`, `repository_household`, `repository_meals`, `repository_meal_plan_rules`, `repository_foods`, `repository_units`, `repository_cookbooks`, `repository_group`. All SQLAlchemy ORM access flows through here — routes and services should not import `sqlalchemy` directly.

### `mealie.db` — persistence
`mealie/db/db_setup.py` provides the `Session` factory and FastAPI-friendly `Depends`. `mealie/db/init_db.py:main()` runs at startup (called from `mealie/app.py:64-66`) and applies alembic migrations + initial seed data. Models live under `mealie/db/models/`; the migration directory under `mealie/alembic/`.

### Cross-cutting

- **`mealie.schema`** — Pydantic 2 DTOs, organised mirroring the domain split (`recipe/`, `cookbook/`, `household/`, `group/`, `user/`, `admin/`, `analytics/`, `labels/`, `openai/`). **Layer-rule violation already present:** `mealie/schema/_mealie/mealie_model.py:11-15` imports `sqlalchemy.Select`, `sqlalchemy.orm.Session`, `sqlalchemy.orm.InstrumentedAttribute`, *and* `mealie.db.models._model_base.SqlAlchemyBase`. The same pattern recurs across `mealie/schema/recipe/{recipe.py:12-14, recipe_ingredient.py:11-12, recipe_timeline_events.py:7-8, recipe_tool.py:2-3, recipe_category.py:2-3, recipe_share_token.py:4-5, recipe_comments.py:4-5}`, `mealie/schema/cookbook/cookbook.py:3`, `mealie/schema/user/{user.py:7-8, user_passwords.py:2-3}`. See [`docs/architecture/grimp.dot`](../architecture/grimp.dot) for the full set.
- **`mealie.core`** — settings (`mealie/core/settings/`), security (`mealie/core/security/{security,providers/}`), exceptions, logger, DI deps, `release_checker.py`. UNVERIFIED-as-smell: `release_checker.py:19,43` makes outbound HTTP from a cross-cutting package — likely a service-layer concern misplaced.
- **`mealie.pkgs`** — generic utilities reusable across services. `cache/`, `i18n/`, `img/`, `safehttp/`, `stats/`. Should not import any application layer.

### `mealie.middleware` and bootstrap glue

- `mealie/middleware/locale_context.py` — request-scoped locale.
- `mealie/app.py` — wires it all together: middleware (`:108-121`), feature routers (`:149-155`), lifespan (`:54-95`).

## Open questions

- Where does `mealie/services/event_bus_service/` actually publish? In-process listeners only, MQTT broker, both? Confirming reshapes chapter 6.
- How are `core/release_checker.py`'s outbound calls scheduled? If lazy / startup-only, the smell weakens; if request-scoped, it strengthens.
- The split between `mealie.services.scraper` and `mealie.services.recipe` has overlap on the orchestration of "create recipe from URL". A walkthrough (step 1.3d) is the place to settle who owns what.

> Cross-references: import graph at [`docs/architecture/grimp.dot`](../architecture/grimp.dot); LikeC4 Component / Code views land in `docs/architecture/*.c4` after step 1.3c. Decisions live in [`docs/decisions/`](../decisions/README.md) (see chapter [9](09-architecture-decisions.md)).

# System Overview

> Audience: a senior engineer new to this system. Drafted by an LLM, requires human review.
>
> Conventions in use:
> - Every concrete claim cites a `path/to/file:line` reference.
> - Inferences not directly grounded in a file are prefixed `UNVERIFIED:`.
> - Sections marked *(extension)* are local additions beyond the canonical Sumner/Chesser CORE / SYSTEM / LEGACY shape.

## CORE ANALYSIS (Required)

### Tools, frameworks, and design patterns

Mealie is a Python 3.12 (`pyproject.toml:7`) self-hosted recipe manager: a **FastAPI** backend (`mealie/app.py:14,100`, `pyproject.toml:20`) plus a separate **Nuxt** frontend (`frontend/nuxt.config.ts`, `Taskfile.yml` task `ui`). Persistence is **SQLAlchemy 2.0** (`pyproject.toml:12`) over **SQLite by default**, with optional **PostgreSQL** through the `pgsql` extra (`pyproject.toml:57-60`, `psycopg2-binary`). Schema migrations are managed by **Alembic 1.18** (`pyproject.toml:14`, `mealie/alembic/`).

The backend's package layout follows a classical **layered architecture**:

| Layer | Folder | Responsibility | Anchor |
|---|---|---|---|
| routes | `mealie/routes/` | FastAPI controllers grouped per domain | `mealie/routes/__init__.py:3-18` |
| services | `mealie/services/` | Business logic, scheduling, integrations | `mealie/services/` (18 sub-packages) |
| repos | `mealie/repos/` | Data access on top of SQLAlchemy | `mealie/repos/repository_generic.py:11-15` |
| db | `mealie/db/` | SQLAlchemy models, sessions, alembic glue | `mealie/db/{db_setup,init_db}.py`, `mealie/db/models/` |

…plus three packages that look intended as **cross-cutting**:

| Package | Purpose | Anchor |
|---|---|---|
| `mealie/schema/` | Pydantic 2.13 DTOs for HTTP request/response | `pyproject.toml:24`, `mealie/schema/_mealie/mealie_model.py:10` |
| `mealie/core/` | Settings, security, deps, logger, exceptions | `mealie/core/{config,settings,security,dependencies,exceptions}.py`/dirs |
| `mealie/pkgs/` | Generic utilities (cache, i18n, img, safehttp, stats) | `mealie/pkgs/` |

UNVERIFIED: I am calling these "cross-cutting" because their names and contents fit the role; the project has no formal layering rule yet — Step 1.4 of the exercise will make this explicit.

Notable design patterns visible in code:

- **Repository pattern** — `mealie/repos/repository_generic.py` defines a typed generic CRUD repository; concrete repos (`repository_recipes.py`, `repository_users.py`, …) extend it.
- **Lifespan-managed app** — startup/shutdown via `@asynccontextmanager` (`mealie/app.py:54-95`), running DB init and scheduler bootstrap.
- **Pluggable auth providers** — `mealie/core/security/providers/{credentials_provider,ldap_provider,openid_provider}.py` behind a common `auth_provider.AuthProvider`.
- **Scheduler with three cadences** — `mealie/app.py:127-144` registers daily / hourly / minutely tasks via `SchedulerRegistry`; backed by `mealie/services/scheduler/`.
- **Single LLM boundary** — only `mealie/services/openai/openai.py:10-12` imports the OpenAI SDK; the rest of the codebase calls a service abstraction. Important for Part 2.

### Data models and API design

The HTTP surface mounts every per-domain `APIRouter` under the `/api` prefix in `mealie/routes/__init__.py:20-35`:

```
/api/{app, auth, users, households, groups, recipe, organizers, shared,
      comments, parser, unit-and-foods, admin, validators, explore}
```

Plus two further mounts in `mealie/app.py:149-155`: `media_router` (image streaming) and `utility_routes.router` (health/utility); the SPA is served from inside the same FastAPI process in production (`mealie/app.py:154-155`).

Pydantic schemas (`mealie/schema/`) are organised mirroring the domain split: `recipe/`, `cookbook/`, `household/`, `group/`, `user/`, `admin/`, `analytics/`, `labels/`, `openai/`. The OpenAPI spec is exposed at `settings.DOCS_URL` (`mealie/app.py:104`) — `/docs` by default — and is the contract Step 1.6a will pin with a snapshot test.

Auth is multi-modal: local credentials, LDAP, and OpenID Connect, all selectable via feature flags logged at startup (`mealie/app.py:84-93`: SMTP, LDAP, OIDC, OPENAI). Sessions are signed with `SessionMiddleware` (`mealie/app.py:109`).

### Architecture diagram

```mermaid
flowchart LR
  Browser[Browser / Nuxt SPA]
  subgraph Mealie["Mealie backend (FastAPI, mealie/app.py)"]
    Routes[mealie.routes\nFastAPI controllers]
    Services[mealie.services\nbusiness logic]
    Repos[mealie.repos\ndata access]
    DB[(mealie.db\nSQLAlchemy + Alembic)]
    Scheduler[mealie.services.scheduler]
    Routes --> Services --> Repos --> DB
    Scheduler --> Services
  end
  subgraph CrossCutting["Cross-cutting (mealie.{schema, core, pkgs})"]
    direction TB
    Schema[schema\nPydantic DTOs]
    Core[core\nsettings, security, deps]
    Pkgs[pkgs\ncache, i18n, img, safehttp, stats]
  end
  SQLite[(SQLite / Postgres)]
  OpenAI[(OpenAI API)]
  SMTP[(SMTP server)]
  LDAP[(LDAP)]
  OIDC[(OIDC IdP)]
  Web[(Recipe websites\nHTTP/HTML)]
  MQTT[(MQTT broker)]

  Browser -- /api/* JSON --> Routes
  DB --- SQLite
  Services -- recipe scraping --> Web
  Services -- LLM calls --> OpenAI
  Services -- transactional mail --> SMTP
  Services -- bind/search --> LDAP
  Routes -- OIDC redirect --> OIDC
  Services -- publish events --> MQTT
  Routes -.uses.- Schema
  Services -.uses.- Schema
  Routes -.uses.- Core
  Services -.uses.- Core
  Repos -.uses.- Core
```

## SYSTEM DESIGN (Required)

### Central modules

- **`mealie/app.py`** — application entry point. Builds the `FastAPI` instance (`:100`), registers GZip / Session / LocaleContext / (dev-only) CORS middleware (`:108-121`), mounts feature routers (`:149-155`), and runs `uvicorn` from `__main__` (`:167-181`). The `lifespan_fn` (`:54-95`) initialises the database and the scheduler at startup.
- **`mealie/main.py`** — alternate entry point referenced by the `mealie` console script (`pyproject.toml:54-55`). Drives uvicorn from `mealie.app:app` with prod-style settings (TLS keyfiles, `WORKERS`).
- **`mealie/core/config.py` + `mealie/core/settings/`** — Pydantic-Settings-based configuration object. The `OPENAI_FEATURE`, `SMTP_FEATURE`, `LDAP_FEATURE`, `OIDC_FEATURE` flags surfaced at `mealie/app.py:84-93` live here. UNVERIFIED: exact env-var names; the exercise's Step 2.0 instructs reading `settings.py` directly because conventions vary.
- **`mealie/db/init_db.py`** — invoked at startup (`mealie/app.py:64-66`) to apply Alembic migrations and seed initial data.
- **`mealie/db/db_setup.py`** — session factory and FastAPI `Depends`-friendly DB session getter.
- **`mealie/repos/repository_factory.py` + `repository_generic.py`** — generic typed repositories; `repository_factory` builds the concrete set (recipes, users, households, …) bound to a session.
- **`mealie/services/recipe/`** — recipe domain logic: CRUD, exports, timeline events, share tokens.
- **`mealie/services/scraper/`** — pulls remote HTML and converts it to a Mealie recipe via `recipe-scrapers` (`pyproject.toml:31`) plus `extruct` / `beautifulsoup4`. UNVERIFIED: split between `scraper/` and `services/recipe/` for the orchestration layer; reading both will clarify the seam.
- **`mealie/services/parser_services/`** — wraps `ingredient-parser-nlp` 2.6.0 (`pyproject.toml:49`) for local (no-network) ingredient parsing.
- **`mealie/services/openai/openai.py`** — sole call-site of the OpenAI SDK (`:10-12`); used for AI-assisted ingredient parsing and recipe-from-image. **This module is the gateway boundary Part 2 rewires.**
- **`mealie/services/scheduler/`** — registry-based async scheduler driven by `SchedulerRegistry` (`mealie/app.py:127`).
- **`mealie/services/event_bus_service/`** — application-event distribution; UNVERIFIED: integrates with MQTT (`paho-mqtt`, `pyproject.toml:41`) and/or Apprise notifiers (`pyproject.toml:17`).
- **`mealie/middleware/locale_context.py`** — request-scoped locale context (referenced from `mealie/app.py:23,110`).

### Primary data flow — create recipe from URL

The flow that exercises the most components, and the one Step 1.6b is likely to pin (top violation in Step 1.4 plausibly sits along this path).

```mermaid
sequenceDiagram
  autonumber
  participant U as Browser (Nuxt)
  participant R as routes.recipe.recipe_crud_routes
  participant S as services.scraper
  participant N as services.recipe (CRUD)
  participant Repo as repos.repository_recipes
  participant DB as db (SQLAlchemy session)
  participant Web as External recipe site

  U->>R: POST /api/recipes/create/url/stream {url}
  R->>S: scrape(url)
  S->>Web: GET url (httpx + curl-cffi browser impersonation)
  Web-->>S: HTML
  S->>S: parse via recipe-scrapers / extruct / bs4
  S-->>R: Recipe (Pydantic schema)
  R->>N: create_from_html(recipe)
  N->>Repo: create(recipe)
  Repo->>DB: session.add / flush
  DB-->>Repo: persisted Recipe row
  Repo-->>N: domain object
  N-->>R: Recipe (Pydantic)
  R-->>U: 200 stream events / final recipe id
```

UNVERIFIED: the exact route is `POST /api/recipes/create/url/stream`, observed in the running backend's log (browser test in this session); the request-handler module is `mealie/routes/recipe/recipe_crud_routes.py` (file present in tree). Confirming by reading the handler is a 5-minute task before relying on this diagram.

### Secondary flow — ingredient parsing

Two paths share the `/api/parser/ingredients` route — local NLP (always available) and OpenAI (gated by `enable_openai`). The branch is the `use_openai: bool` flag in the request, defined as a Pydantic field at `mealie/schema/recipe/recipe_scraper.py:8`. UNVERIFIED: the exact route filename in `mealie/routes/parser/`; reading `mealie/routes/parser/__init__.py` will confirm.

```mermaid
flowchart TB
  Req[POST /api/parser/ingredients\nuse_openai?]
  Req -- false --> Local[services.parser_services\ningredient-parser-nlp]
  Req -- true  --> OAI[services.openai.openai\nAsyncOpenAI chat.completions]
  Local --> Resp[Parsed ingredients]
  OAI   --> Resp
```

## LEGACY ASSESSMENT

### Inconsistencies in architectural patterns

- **Schema layer reaches into the DB layer.** `mealie/schema/_mealie/mealie_model.py:11-15` imports `sqlalchemy.Select`, `sqlalchemy.orm.Session`, `sqlalchemy.orm.InstrumentedAttribute`, and — most strikingly — `mealie.db.models._model_base.SqlAlchemyBase`. The same pattern recurs across `mealie/schema/recipe/{recipe.py:12-14, recipe_ingredient.py:11-12, recipe_timeline_events.py:7-8, recipe_tool.py:2-3, recipe_category.py:2-3, recipe_share_token.py:4-5, recipe_comments.py:4-5}`, `mealie/schema/cookbook/cookbook.py:3`, and `mealie/schema/user/{user.py:7-8, user_passwords.py:2-3}`. If `mealie/schema` is supposed to be cross-cutting (Pydantic DTOs, importable by routes/services/repos), these imports invert that role: schema becomes a layer below db, or db ends up imported by everything that imports schema. Step 1.4 makes this rule explicit; this is a strong candidate for the top violation in Step 1.4c.
- **`mealie/core` makes outbound HTTP.** `mealie/core/release_checker.py:19,43` calls `requests.get` and handles `requests.RequestException`. Networking is service-shaped behaviour; placing it in `core` (the cross-cutting deps/settings/security package) couples startup-critical wiring to an external dependency.
- **`mealie/core/security/providers/*`** all import `sqlalchemy.orm.session.Session` (e.g. `mealie/core/security/providers/auth_provider.py:5`). Security primitives in a cross-cutting package import the DB layer's session type — same shape as the schema-→-db smell, just less verbose.

### Deviations from language / framework conventions

- **Two entry points.** `mealie/app.py:184-185` (used by `task py`) and `mealie/main.py` (used by the `mealie` console script). Both invoke `uvicorn.run` with overlapping but not identical args (`mealie/app.py:167-181` vs `mealie/main.py:7-19`). Easy to drift in production-relevant flags (TLS, workers).
- **CORS is dev-only.** `mealie/app.py:112-121` adds CORS only when `not settings.PRODUCTION`. Production assumes the SPA is served from the same origin (`mealie/app.py:154-155`, `spa.mount_spa`). UNVERIFIED: behaviour when an external Nuxt is desired in production.
- **Tag deduplication post-init.** `mealie/app.py:162-164` walks `app.routes` and de-duplicates tags after route registration to work around `@controller`-style tag duplication. Comment at `:160-161` explains; signals a bandaid over a routing-decoration interaction worth investigating.

### Old vs new architectural approaches

UNVERIFIED: with 306 modules and 1573 internal edges (`docs/architecture/grimp.dot`), there is almost certainly a generation-difference between older domains and newer ones, but I cannot point to a specific cluster from a static read alone. Reviewers familiar with the project history should annotate which sub-packages predate the current layering intent. The schema-→-db imports look like the kind of debt that accumulates when DTOs grow query helpers over time.

## Cross-cutting concerns *(extension)*

- **Config** — Pydantic-Settings via `mealie/core/settings/` and `mealie/core/config.py`. Exposed via `get_app_settings()` (used at `mealie/app.py:20,29`). Feature flags: `SMTP_FEATURE`, `LDAP_FEATURE`, `OIDC_FEATURE`, `OPENAI_FEATURE` (`mealie/app.py:84-93`).
- **Logging** — `mealie/core/root_logger.py` (`mealie/app.py:21`). The `mealie/core/logger/config.py:log_config()` function configures uvicorn (`mealie/main.py:4,13`).
- **Auth + sessions** — `mealie/core/security/` plus `SessionMiddleware` with a `SESSION_SECRET` from settings (`mealie/app.py:109`). Pluggable providers under `mealie/core/security/providers/`.
- **Error handling** — `mealie/core/exceptions.py` (referenced from `mealie/services/openai/openai.py:15`); a debug handler is registered in production-off mode at `mealie/app.py:25,123`.
- **i18n / locale** — `LocaleContextMiddleware` (`mealie/middleware/locale_context.py`, mounted at `mealie/app.py:110`); translations under `mealie/lang/` plus `mealie/pkgs/i18n/`.
- **Caching / images / safe HTTP / stats** — `mealie/pkgs/{cache, img, safehttp, stats}` — generic utilities reused across services.

## Technical-concern hotspots *(extension)*

- `mealie/repos/repository_recipes.py` — broad SQLAlchemy surface (`:8-14`), likely high-traffic and high-cardinality of features.
- `mealie/services/scraper/` — fragile boundary against ever-changing third-party HTML; observed empirically in this session (AllRecipes returned HTTP 460 against `chrome` impersonation).
- `mealie/services/openai/openai.py` — provider-locked LLM integration; the exact module Part 2 rewires through LiteLLM and (in 2.4) Instructor.
- `mealie/schema/_mealie/mealie_model.py` — base class for many DTOs; the layering smell here radiates across the whole `schema/` tree.

## Open questions for human architects *(extension)*

- Which of the schema-→-db imports are necessary domain coupling vs incidental imports that could move into the repository layer? Step 1.4c will need this judgement to score the cure.
- Is `mealie/core/release_checker.py` actually called at startup, or is it lazy? UNVERIFIED — the check would change how aggressive its placement-in-core feels.
- Where does outbound mail actually go through? `apprise` (`pyproject.toml:17`) covers many backends; `python-multipart` is form-parsing, not SMTP. UNVERIFIED — locating the SMTP send path matters for the deployment view (arc42 chapter 7).
- Does the event bus publish to MQTT in addition to in-process listeners? Confirming would shape how Step 2.3's experiments think about side effects of LLM-backed routes.
- How is the SPA served in production? `spa.mount_spa(app)` (`mealie/app.py:155`) — UNVERIFIED whether the build artefact is bundled in the package or served from a separate path.

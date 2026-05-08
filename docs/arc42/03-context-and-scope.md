# 3. Context and Scope

> The boundary between "Mealie" and "everything else". Drift here means the rest of arc42 has the wrong shape.

## Business context

```mermaid
flowchart LR
  user[End user\nbrowser]
  hoster[Self-hoster\nadmin / shell]

  subgraph Mealie["Mealie instance (single deployment)"]
    api[FastAPI backend\nmealie/app.py:100]
    spa[Nuxt SPA\nfrontend/]
    db[(Datastore\nSQLite or Postgres)]
    api --> db
    spa -- /api/* JSON --> api
  end

  smtp[(SMTP server)]
  ldap[(LDAP directory)]
  oidc[(OIDC IdP)]
  openai[(OpenAI API)]
  mqtt[(MQTT broker)]
  web[(Recipe websites)]

  user -- HTTP/JSON --> api
  user -- HTML/JS --> spa
  hoster -- volume / env / logs --> Mealie

  api -- "bind/search\n(LDAP_FEATURE)" --> ldap
  api -- "OIDC code\n(OIDC_FEATURE)" --> oidc
  api -- "transactional mail\n(SMTP_FEATURE)" --> smtp
  api -- "AI parse / image\n(OPENAI_FEATURE)" --> openai
  api -- "publish events" --> mqtt
  api -- "scrape recipe HTML" --> web
```

Sources for the actors and edges: `mealie/app.py:84-93` (feature flags logged at startup), `mealie/routes/__init__.py:3-18` (HTTP surface), `mealie/services/openai/openai.py:10-12` (OpenAI boundary), `mealie/services/scraper/` (scraper boundary), `pyproject.toml:17,41` (Apprise + paho-mqtt).

## In scope

- **Recipes** — CRUD, scraping (`mealie/services/scraper/`), import/export, comments, sharing via tokens (`mealie/schema/recipe/recipe_share_token.py`).
- **Organisation** — cookbooks, categories, tags, tools, units, foods (`mealie/routes/{organizers,unit_and_foods}/`).
- **Meal planning** — meal plans, meal-plan rules, timeline events (`mealie/repos/repository_meals.py`, `mealie/repos/repository_meal_plan_rules.py`).
- **Shopping lists** — list items, household-scoped (UI exercise from step 1.1; route surface in `mealie/routes/households/`).
- **Multi-tenancy** — users, groups, households (`mealie/routes/{users,groups,households}/`).
- **Auth** — local credentials, LDAP, OIDC (`mealie/core/security/providers/`); session cookies via `SessionMiddleware` (`mealie/app.py:109`).
- **Local NLP ingredient parsing** — `ingredient-parser-nlp` 2.6.0 (`pyproject.toml:49`, `mealie/services/parser_services/`).
- **Optional AI assistance** — gated by `OPENAI_FEATURE` (`mealie/app.py:91-92`). Parses ingredients and creates recipes from images, see `mealie/services/openai/openai.py`. **Single boundary** — only one module imports the OpenAI SDK.
- **Notifications** — Apprise (`pyproject.toml:17`), MQTT events (`mealie/services/event_bus_service/`).
- **Background jobs** — daily/hourly/minutely scheduler (`mealie/app.py:127-144`).

## Out of scope

- **Cross-instance recipe federation / sharing.** Each Mealie deployment is its own world. Sharing a recipe with a friend means handing them a share-token URL or exporting a file — not a federated query.
- **E-commerce / delivery integration.** Shopping lists are reminders, not orders.
- **Recipe authorship marketplace.** Mealie does not sell or distribute recipes; it is a personal/household manager.
- **Mobile-native client.** The UI is Nuxt-served HTML; no React Native / Swift / Kotlin app in this repo.
- **Inference of nutritional values from arbitrary text.** UNVERIFIED: there are nutrition fields on recipes, but I did not verify whether Mealie computes them or only stores user-entered values. Reviewers should clarify.

## Boundary contracts

- **HTTP** — FastAPI mounts every per-domain router under `/api` (`mealie/routes/__init__.py:20-35`); media under `/media/*` (`mealie/routes/media/`); SPA at `/` in production (`mealie/app.py:154-155`). The OpenAPI spec at `/openapi.json` is the canonical contract — pinned by snapshot test in step 1.6a.
- **Auth** — session cookies in browser, bearer JWT for API clients (UNVERIFIED: confirmed presence of `pyjwt` in `pyproject.toml:44` and Swagger's bearer support; reviewers should ratify the exact issuance flow).
- **OpenAI** — OpenAI-SDK calls go *out* through `mealie/services/openai/openai.py`; no other module talks to the SDK. Part 2 narrows this further to a LiteLLM gateway.
- **Recipe websites** — outbound HTTP via `recipe-scrapers` (`pyproject.toml:31`) and `httpx-curl-cffi` browser impersonation (`pyproject.toml:51`). Behaviour is best-effort: third-party HTML and bot-mitigation evolve, and breakage is treated as data quality, not a 5xx.

> Cross-references: see [chapter 5](05-building-block-view.md) for the internal package map; see [`docs/decisions/`](../decisions/README.md) for decisions affecting any of the boundaries above.

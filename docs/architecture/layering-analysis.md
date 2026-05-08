# Layering analysis — damage ranking

> Source of truth: the union of `ignore_imports` lists across `[[tool.importlinter.contracts]]` in [`pyproject.toml`](../../pyproject.toml). Generated against the state at HEAD (`040f14cf`).
>
> ## Status — step 1.7
>
> **Cured edge (closed in step 1.7):** `mealie.services.scheduler.tasks.delete_old_checked_shopping_list_items → mealie.routes.households.controller_shopping_lists` (contract: *Layering: services may not import routes*). The function `publish_list_item_events` was relocated from `mealie/routes/households/controller_shopping_lists.py` to `mealie/services/household_services/shopping_lists.py` (its natural home — schema + event-bus only, no route concerns). Two callers updated; `ignore_imports` line removed; `lint-imports` green; 574 unit tests pass; both syrupy snapshots stable.
>
> **Why not the highest-damage edge?** The damage formula correctly ranks `mealie.repos.repository_generic → mealie.services.query_filter.builder` (1197) and the sibling `→ repository_recipes` (1147) at the top, but their *cure* is non-mechanical: `query_filter/builder.py` imports `mealie.db.models._model_base.SqlAlchemyBase`, `mealie.db.models._model_utils.{datetime,guid}`, and `mealie.schema._mealie.mealie_model.MealieModel`. Moving `query_filter` to `pkgs` (the obvious target) would create four *new* violations in the same step (`pkgs ↛ db`, `pkgs ↛ schema`). Closing these top entries requires inverting the dependency (e.g. accept a compiled-filter callable in `repository_generic.apply_query_filter`); that's a follow-up ADR's worth of design work, not a one-commit refactor. The team picked the smallest mechanical cure to demonstrate the workflow; the higher-damage entries stay grandfathered and tracked here.
>
> Open after this commit: 72 entries (was 73). The current.view.c4 / target.view.c4 in `docs/architecture/layering/` were drawn against the *unexecuted* query_filter cure and now describe history, not state. Step 1.8 cleans them up.

## 1. Layer order

Copied verbatim from [ADR-0001](../decisions/0001-adopt-layered-architecture.md):

Layers (top → bottom):

1. `mealie.routes` — FastAPI controllers
2. `mealie.services` — business logic + integrations
3. `mealie.repos` — data access (Repository pattern over SQLAlchemy)
4. `mealie.db` — SQLAlchemy 2.0 models, sessions, alembic

Cross-cutting (importable by any layer; **must not** import any layer):

- `mealie.schema` — Pydantic 2 DTOs
- `mealie.core` — settings, security, deps, logging, exceptions
- `mealie.pkgs` — generic utilities

`mealie.pkgs` is additionally forbidden from importing `mealie.schema` and `mealie.core` (foundation cross-cutting).

## 2. Violations table

72 grandfathered edges across 5 non-empty contracts (was 73 across 6 — the lone services↛routes entry was closed in step 1.7). Type taxonomy: **upward** = bottom-toward-top across the four layers; **cross-cutting** = `schema|core` reaching into application layers; **pkgs-leak** = `pkgs` reaching into `schema|core`.

| # | contract | source | target | type |
|---|---|---|---|---|
| 1 | Layering: repos may not import services | `mealie.repos.repository_generic` | `mealie.services.query_filter.builder` | upward |
| 2 | Layering: repos may not import services | `mealie.repos.repository_recipes` | `mealie.services.query_filter.builder` | upward |
| 3 | Cross-cutting: schema may not import application layers | `mealie.schema.recipe.recipe` | `mealie.db.models.users.users` | cross-cutting |
| 4 | Cross-cutting: schema may not import application layers | `mealie.schema.user.user` | `mealie.db.models.recipe.recipe` | cross-cutting |
| 5 | Cross-cutting: schema may not import application layers | `mealie.schema.cookbook.cookbook` | `mealie.services.query_filter.builder` | cross-cutting |
| 6 | Cross-cutting: schema may not import application layers | `mealie.schema.meal_plan.plan_rules` | `mealie.services.query_filter.builder` | cross-cutting |
| 7 | Cross-cutting: schema may not import application layers | `mealie.schema.user.user` | `mealie.db.models.users.users` | cross-cutting |
| 8 | Layering: repos may not import services | `mealie.repos.repository_recipes` | `mealie.schema.cookbook.cookbook` | upward |
| 9 | Layering: repos may not import services | `mealie.repos.repository_factory` | `mealie.schema.cookbook.cookbook` | upward |
| 10 | Layering: repos may not import services | `mealie.repos.repository_factory` | `mealie.schema.meal_plan.plan_rules` | upward |
| 11 | Cross-cutting: core may not import application layers | `mealie.core.dependencies.dependencies` | `mealie.schema.user.user` | cross-cutting |
| 12 | Cross-cutting: schema may not import application layers | `mealie.schema.household.group_shopping_list` | `mealie.db.models.users.users` | cross-cutting |
| 13 | Cross-cutting: schema may not import application layers | `mealie.schema.recipe.recipe` | `mealie.db.models.recipe` | cross-cutting |
| 14 | Layering: db may not import services | `mealie.db.init_db` | `mealie.repos.repository_factory` | upward |
| 15 | Layering: db may not import repos | `mealie.db.init_db` | `mealie.repos.repository_factory` | upward |
| 16 | Cross-cutting: schema may not import application layers | `mealie.schema.recipe.recipe_ingredient` | `mealie.db.models.recipe` | cross-cutting |
| 17 | Cross-cutting: core may not import application layers | `mealie.core.security.providers.ldap_provider` | `mealie.schema.user.user` | cross-cutting |
| 18 | Cross-cutting: schema may not import application layers | `mealie.schema.user.user` | `mealie.db.models.users.user_to_recipe` | cross-cutting |
| 19 | Cross-cutting: schema may not import application layers | `mealie.schema.user.user` | `mealie.db.models.group` | cross-cutting |
| 20 | Cross-cutting: schema may not import application layers | `mealie.schema.user.user` | `mealie.db.models.users` | cross-cutting |
| 21 | Cross-cutting: core may not import application layers | `mealie.core.security.providers.ldap_provider` | `mealie.db.models.users.users` | cross-cutting |
| 22 | Cross-cutting: core may not import application layers | `mealie.core.security.providers.auth_provider` | `mealie.schema.user.user` | cross-cutting |
| 23 | Cross-cutting: schema may not import application layers | `mealie.schema.household.household` | `mealie.db.models.users.users` | cross-cutting |
| 24 | Cross-cutting: schema may not import application layers | `mealie.schema.recipe.recipe_comments` | `mealie.db.models.recipe.recipe` | cross-cutting |
| 25 | Cross-cutting: core may not import application layers | `mealie.core.security.providers.openid_provider` | `mealie.db.models.users.users` | cross-cutting |
| 26 | Cross-cutting: schema may not import application layers | `mealie.schema.household.group_shopping_list` | `mealie.db.models.household` | cross-cutting |
| 27 | Layering: services may not import routes | `mealie.services.scheduler.tasks.delete_old_checked_shopping_list_items` | `mealie.routes.households.controller_shopping_lists` | upward |
| 28 | Cross-cutting: schema may not import application layers | `mealie.schema.recipe.recipe_timeline_events` | `mealie.db.models.users.users` | cross-cutting |
| 29 | Cross-cutting: schema may not import application layers | `mealie.schema.household.group_shopping_list` | `mealie.db.models.recipe` | cross-cutting |
| 30 | Cross-cutting: schema may not import application layers | `mealie.schema.meal_plan.new_meal` | `mealie.db.models.users.users` | cross-cutting |
| 31 | Cross-cutting: core may not import application layers | `mealie.core.dependencies.dependencies` | `mealie.db.db_setup` | cross-cutting |
| 32 | Cross-cutting: core may not import application layers | `mealie.core.dependencies.dependencies` | `mealie.schema.user` | cross-cutting |
| 33 | Cross-cutting: core may not import application layers | `mealie.core.security.providers.credentials_provider` | `mealie.db.models.users.users` | cross-cutting |
| 34 | Cross-cutting: schema may not import application layers | `mealie.schema._mealie.mealie_model` | `mealie.db.models._model_base` | cross-cutting |
| 35 | Cross-cutting: core may not import application layers | `mealie.core.dependencies.dependencies` | `mealie.repos.all_repositories` | cross-cutting |
| 36 | Layering: db may not import services | `mealie.db.init_db` | `mealie.services.household_services.household_service` | upward |
| 37 | Layering: db may not import repos | `mealie.db.init_db` | `mealie.services.household_services.household_service` | upward |
| 38 | Cross-cutting: core may not import application layers | `mealie.core.security.providers.ldap_provider` | `mealie.schema.user.auth` | cross-cutting |
| 39 | Cross-cutting: core may not import application layers | `mealie.core.security.providers.ldap_provider` | `mealie.repos.all_repositories` | cross-cutting |
| 40 | Layering: db may not import services | `mealie.db.init_db` | `mealie.services.group_services.group_service` | upward |
| 41 | Layering: db may not import repos | `mealie.db.init_db` | `mealie.services.group_services.group_service` | upward |
| 42 | Layering: db may not import services | `mealie.db.init_db` | `mealie.repos.seed.init_users` | upward |
| 43 | Layering: db may not import repos | `mealie.db.init_db` | `mealie.repos.seed.init_users` | upward |
| 44 | Cross-cutting: schema may not import application layers | `mealie.schema.cookbook.cookbook` | `mealie.db.models.household.cookbook` | cross-cutting |
| 45 | Cross-cutting: schema may not import application layers | `mealie.schema.household.household` | `mealie.db.models.household` | cross-cutting |
| 46 | Layering: repos may not import services | `mealie.repos.seed.seeders` | `mealie.services.group_services.labels_service` | upward |
| 47 | Cross-cutting: schema may not import application layers | `mealie.schema.household.household_preferences` | `mealie.db.models.household.household` | cross-cutting |
| 48 | Layering: repos may not import services | `mealie.repos.repository_cookbooks` | `mealie.schema.cookbook.cookbook` | upward |
| 49 | Cross-cutting: schema may not import application layers | `mealie.schema.reports.reports` | `mealie.db.models._model_utils.datetime` | cross-cutting |
| 50 | Cross-cutting: schema may not import application layers | `mealie.schema.recipe.recipe_timeline_events` | `mealie.db.models.recipe.recipe_timeline` | cross-cutting |
| 51 | Layering: db may not import services | `mealie.db.init_db` | `mealie.repos.all_repositories` | upward |
| 52 | Layering: db may not import repos | `mealie.db.init_db` | `mealie.repos.all_repositories` | upward |
| 53 | Cross-cutting: schema may not import application layers | `mealie.schema.household.group_events` | `mealie.db.models.household` | cross-cutting |
| 54 | Cross-cutting: schema may not import application layers | `mealie.schema.cookbook.cookbook` | `mealie.db.models.recipe` | cross-cutting |
| 55 | Cross-cutting: core may not import application layers | `mealie.core.security.providers.openid_provider` | `mealie.repos.all_repositories` | cross-cutting |
| 56 | Layering: repos may not import services | `mealie.repos.repository_meal_plan_rules` | `mealie.schema.meal_plan.plan_rules` | upward |
| 57 | Cross-cutting: schema may not import application layers | `mealie.schema.meal_plan.new_meal` | `mealie.db.models.household` | cross-cutting |
| 58 | Cross-cutting: schema may not import application layers | `mealie.schema.meal_plan.plan_rules` | `mealie.db.models.recipe` | cross-cutting |
| 59 | Cross-cutting: core may not import application layers | `mealie.core.security.providers.credentials_provider` | `mealie.schema.user.auth` | cross-cutting |
| 60 | Cross-cutting: core may not import application layers | `mealie.core.security.providers.credentials_provider` | `mealie.services.user_services.user_service` | cross-cutting |
| 61 | Cross-cutting: schema may not import application layers | `mealie.schema.household.household_preferences` | `mealie.db.models.household.preferences` | cross-cutting |
| 62 | Cross-cutting: schema may not import application layers | `mealie.schema.recipe.recipe_category` | `mealie.db.models.recipe` | cross-cutting |
| 63 | Cross-cutting: schema may not import application layers | `mealie.schema.response.query_search` | `mealie.db.models._model_base` | cross-cutting |
| 64 | Cross-cutting: schema may not import application layers | `mealie.schema.reports.reports` | `mealie.db.models.group` | cross-cutting |
| 65 | Cross-cutting: schema may not import application layers | `mealie.schema.meal_plan.new_meal` | `mealie.db.models.recipe` | cross-cutting |
| 66 | Cross-cutting: core may not import application layers | `mealie.core.security.providers.auth_provider` | `mealie.repos.all_repositories` | cross-cutting |
| 67 | Cross-cutting: core may not import application layers | `mealie.core.security.providers.credentials_provider` | `mealie.repos.all_repositories` | cross-cutting |
| 68 | Cross-cutting: core may not import application layers | `mealie.core.security.security` | `mealie.schema.user.auth` | cross-cutting |
| 69 | Cross-cutting: schema may not import application layers | `mealie.schema.recipe.recipe_tool` | `mealie.db.models.recipe` | cross-cutting |
| 70 | Cross-cutting: schema may not import application layers | `mealie.schema.recipe.recipe_share_token` | `mealie.db.models.recipe` | cross-cutting |
| 71 | Cross-cutting: schema may not import application layers | `mealie.schema.recipe.recipe_comments` | `mealie.db.models.recipe` | cross-cutting |
| 72 | Layering: repos may not import services | `mealie.repos.seed.init_users` | `mealie.core.security` | upward |
| 73 | Cross-cutting: schema may not import application layers | `mealie.schema.user.user_passwords` | `mealie.db.models.users` | cross-cutting |

## 3. Damage ranking

`damage = LOC(source) + LOC(target) + 5 × reverse-imports(source) + 10 × heavy-target`

where `heavy-target = 1` if the target's file (or any file inside it, if it's a package) imports `sqlalchemy`, `openai`, `anthropic`, `litellm`, `nltk`, or `alembic`.

Top 5 by score:

| # | source | target | LOC(s)+LOC(t) | rev × 5 | heavy | **score** | dominant term |
|---|---|---|---|---|---|---|---|
| 1 | `mealie.repos.repository_generic` | `mealie.services.query_filter.builder` | 517 + 595 = 1112 | 15 × 5 = 75 | +10 | **1197** | LOC |
| 2 | `mealie.repos.repository_recipes` | `mealie.services.query_filter.builder` | 532 + 595 = 1127 | 2 × 5 = 10 | +10 | **1147** | LOC |
| 3 | `mealie.schema.recipe.recipe` | `mealie.db.models.users.users` | 393 + 227 = 620 | 31 × 5 = 155 | +10 | **785** | LOC |
| 4 | `mealie.schema.user.user` | `mealie.db.models.recipe.recipe` | 315 + 300 = 615 | 28 × 5 = 140 | +10 | **765** | LOC |
| 5 | `mealie.schema.cookbook.cookbook` | `mealie.services.query_filter.builder` | 99 + 595 = 694 | 9 × 5 = 45 | +10 | **749** | LOC |

The top entry is the cure target for **step 1.7**.

## 4. Top violation — deep-dive

**Edge.** `mealie.repos.repository_generic` → `mealie.services.query_filter.builder` (contract: *Layering: repos may not import services*, type: *upward*).

**Score.** 1197  =  LOC(mealie.repos.repository_generic) `517`  +  LOC(mealie.services.query_filter.builder) `595`  +  5 × reverse-imports of source `15`  +  heavy-target `+10`.

**Source file.** [`mealie/repos/repository_generic.py`](mealie/repos/repository_generic.py) (28)

**Target file.** `mealie/services/query_filter/builder.py`

**Import line (verbatim).**

```python
from mealie.services.query_filter.builder import QueryFilterBuilder
```

**Smallest cure.** *(Filled in during step 1.7 once the team picks the cure shape — typically: extract the imported names into a new module owned by the right layer, or invert the dependency by introducing an interface in a cross-cutting package, or move the importing logic out of the cross-cutting package altogether.)*

**Blast radius.**

- Reverse-imports of `mealie.repos.repository_generic` = **15** modules. Touching the source's public surface ripples to that many call-sites.
- LOC under change ≈ 1112 lines (source + target combined).

## 5. Enforcement evidence

The contracts and their grandfathering land in `pyproject.toml`'s `[tool.importlinter]` section. Bite-tested in step 1.4b: removing one `ignore_imports` entry per non-empty contract turned `uv run lint-imports` red; restoring made it green. Sample of a `BROKEN` report — taken from removing the top-ranked entry above and re-running:

```
$ uv run lint-imports
...
Contracts: <N-1> kept, 1 broken.

Broken contracts
----------------

Layering: repos may not import services
---------------------------------------

mealie.repos is not allowed to import mealie.services:

-   mealie.repos.repository_generic -> mealie.services.query_filter.builder (l.NN)
```

The above is the canonical pattern: every grandfathered entry, if reintroduced into the codebase as a real import, would trigger this exact shape of report.

## Closure rules

- A row is closed by **removing** its `ignore_imports` line in `pyproject.toml`. The corresponding code change must remove (or invert) the actual import.
- A row is **never** closed by widening `source_modules` or `forbidden_modules`. See [ADR-0001 §Decision Outcome](../decisions/0001-adopt-layered-architecture.md#decision-outcome).
- After a refactor closes a row, regenerate `docs/architecture/grimp.dot` (`uv run --with grimp ...`) and the LikeC4 sources (`docs/architecture/_derive.py`) so the model reflects post-refactor reality. See [step 1.8](../../mealie-two-parts.md).

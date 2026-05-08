# Open questions — three-perspective walkthrough (step 1.3d)

> Initial draft from the AAC-foundation team's first pass through `SYSTEM_OVERVIEW.md`, the arc42 starter chapters, the LikeC4 model (`docs/architecture/*.c4`), and the import graph (`docs/architecture/grimp.dot`). Items are framed as **disagreements / open questions**, not conclusions — they feed Step 1.4 (layering rule + damage ranking).

Each item is annotated:
- **Source**: where the disagreement was first surfaced.
- **Status**: `open` (not yet decided) / `decided in ADR-NNNN` (resolved by an ADR).
- **Damage hypothesis**: a one-line guess at why this matters; the formal score lives in `layering-analysis.md` (1.4c).

---

## Perspective 1 — Outside-in (SystemContext + Container)

*Driving question: who talks to this system, why, and through which container?*

1. **Three auth providers, no canonical path.** Local credentials, LDAP, and OIDC all live behind independent feature flags (`mealie/app.py:84-93`, `mealie/core/security/providers/`). Is a Mealie deployment expected to run *one* of these, or multiple simultaneously? If multiple, which one wins when a user has matching identities in two of them? — Source: arc42 §3, model.c4. Status: open. Damage hypothesis: low (config concern), but the related smell (`core/security/providers/*` importing `sqlalchemy.orm.session.Session` at e.g. `mealie/core/security/providers/auth_provider.py:5`) shows up in §2.
2. **OPENAI_FEATURE has more sub-toggles than `mealie/services/openai/openai.py` reflects.** `mealie/schema/admin/about.py:24-26,75` exposes `enable_openai`, `enable_openai_image_services`, `enable_openai_transcription_services`. Does Mealie *actually* do transcription? If so, where? If not, the flag is a phantom and needs removal or scoping. — Source: SYSTEM_OVERVIEW LEGACY ASSESSMENT. Status: open. Damage hypothesis: low.
3. **MQTT vs in-process events.** `paho-mqtt` is in `pyproject.toml:41` and there is `mealie.services.event_bus_service`, but the route surface (`mealie/routes/__init__.py:3-18`) doesn't expose a notifications endpoint. What does the bus *do* end-to-end — broadcast to MQTT, fan out to Apprise notifiers, or stay in-process? — Source: SYSTEM_OVERVIEW open questions. Status: open. Damage hypothesis: relevant to chapter 6 (runtime view) once we draft it.
4. **Outbound mail path.** `apprise` (`pyproject.toml:17`) covers many backends; `mealie/services/email/` exists (`mealie/services/` ls); `python-multipart` is form-parsing, not SMTP. Where does the SMTP send actually live? — Source: SYSTEM_OVERVIEW. Status: open. Damage hypothesis: low.
5. **Two backend entry points, drifting flags.** `mealie/app.py:184-185` and `mealie/main.py:7-19` both invoke `uvicorn.run`. The latter takes TLS keyfiles, `WORKERS`, `HOST_IP`; the former doesn't. Which is canonical for production, and how do we keep them from drifting? — Source: SYSTEM_OVERVIEW LEGACY ASSESSMENT. Status: open. Damage hypothesis: low (config), high if a production-only TLS path is exercised only by the rarely-edited `main.py`.
6. **CORS is dev-only.** `mealie/app.py:112-121` adds CORS only when `not settings.PRODUCTION`. Production assumes same-origin (`spa.mount_spa(app)` at `mealie/app.py:154-155`). Does anyone deploy with the SPA on a separate origin? Reverse proxy split? — Source: SYSTEM_OVERVIEW. Status: open. Damage hypothesis: low for the typical hoster, but an undocumented surprise for one who tries it.

---

## Perspective 2 — Building blocks (arc42 §5 + Component view + grimp.dot)

*Driving question: which package owns which responsibility — where do edges look wrong?*

The Component view's package-level edges (from `_derive.py` over `grimp.dot`) surface several "wrong-direction" imports relative to a layered reading. Each row is a candidate for the import-linter contracts in **step 1.4b** and a candidate for the top of the damage ranking in **1.4c**.

| Edge | Module count | Why it looks wrong | First file:line evidence |
|---|---|---|---|
| `mealie.schema → mealie.db` | 34 | Schema (cross-cutting Pydantic DTOs) imports SQLAlchemy types **and** the `mealie.db.models._model_base.SqlAlchemyBase` class itself. Cross-cutting layer should not depend on db. | `mealie/schema/_mealie/mealie_model.py:11-15`; ~9 more in `schema/recipe/*`, `schema/cookbook/cookbook.py:3`, `schema/user/{user,user_passwords}.py` |
| `mealie.schema → mealie.core` | 7 | Cross-cutting → cross-cutting. May be benign (e.g. enum type imports), but DTOs reaching into settings/security is a smell. | grep needed |
| `mealie.schema → mealie.services` | 2 | Cross-cutting reaching *up* into application logic. Hard inversion. | grep needed |
| `mealie.core → mealie.repos` | 5 | Cross-cutting `core` (settings/deps/security) importing the data-access layer. `mealie/core/security/providers/*` likely culprit. | `mealie/core/security/providers/auth_provider.py:5` (Session) — Repo imports likely cluster around the same files |
| `mealie.core → mealie.schema` | 7 | Cross-cutting → cross-cutting; symmetric to row 2 above. | grep needed |
| `mealie.core → mealie.db` | 4 | Cross-cutting reaching into the bottom layer. Same providers cluster as rows 4–5. | `mealie/core/security/providers/auth_provider.py:5` |
| `mealie.db → mealie.repos` | 3 | Bottom layer importing **upward**. | grep needed |
| `mealie.db → mealie.services` | 2 | Same direction, even higher. Strongly inverted. | grep needed |
| `mealie.db → mealie.schema` | 2 | DB layer importing the cross-cutting DTO layer. | grep needed |
| `mealie.repos → mealie.services` | 3 | Repos calling up into services. Inverted. | grep needed |
| `mealie.core → release_checker → requests` | n/a (1 file) | Cross-cutting `core` makes outbound HTTP. `requests.get` and `requests.RequestException` in a cross-cutting deps/settings package is a service-shaped concern misplaced. | `mealie/core/release_checker.py:19,43` |

7. **Is `mealie.lang` cross-cutting or a layer?** It has 12 inbound edges from `services` and 4 from `routes`, with 3 own modules. The model treats it as a component; arguably it belongs *inside* `pkgs.i18n` (5 modules already there). If kept separate, the layering rule must allow `routes/services → lang`. — Source: Component view. Status: open. Damage hypothesis: low (just a refactoring question), but it changes the cross-cutting set in ADR-0001.
8. **Is `mealie.middleware` worth its own component?** One module (`locale_context`). The skill rule "no orphan chapters" arguably applies to components too — fold into `pkgs` or `core`? — Source: Component view. Status: open.
9. **Two backend entry points (`mealie.app`, `mealie.main`) — both at the component level.** They share startup duties. Shall the layering rule treat both as "above routes"? Or is one a thin re-export? — Source: §1 row 5; Component view.

---

## Perspective 3 — Drift (LEGACY ASSESSMENT)

*Driving question: where do the patterns in this codebase disagree with each other?*

10. **No formal layering rule today.** The package layout (`routes / services / repos / db / schema / core / pkgs`) tells a layered story; the import graph contradicts it (rows 1–11 above). That contradiction has gone unreviewed in PRs because there's no contract to enforce it. **ADR-0001 (1.4a)** declares the rule; **import-linter (1.4b)** makes it CI-checkable. — Source: SYSTEM_OVERVIEW. Status: to be decided in ADR-0001.
11. **`scraper` vs `services/recipe` overlap on "create recipe from URL".** Both packages contain orchestration for the same flow. The walkthrough should settle who owns what: scraper fetches HTML; recipe service persists; or scraper does both end-to-end? — Source: SYSTEM_OVERVIEW open questions; visible in `mealie/services/scraper/` ls (6 modules) vs `mealie/services/recipe/` (4 modules). Status: open.
12. **Tag-deduplication post-init.** `mealie/app.py:162-164` walks `app.routes` and de-duplicates `route.tags = list(set(route.tags))` after registration. The comment at `:160-161` says it's a workaround for `@controller`-style tag duplication. The bandaid suggests a routing-decoration interaction worth fixing at source. — Source: SYSTEM_OVERVIEW LEGACY ASSESSMENT. Status: open.
13. **Single LLM boundary — verified once, not enforced.** `mealie/services/openai/openai.py:10-12` is the **only** `import openai` site today. But nothing prevents a future PR from adding another one. Step 2.2c codifies this with an `import-linter` contract. — Source: SYSTEM_OVERVIEW + Component view. Status: to be decided in ADR-0002.
14. **`enable_openai_transcription_services`** appears in the schema (`mealie/schema/admin/about.py:26`) but no transcription service module is obviously present. Phantom feature, or hidden in an existing module? — Source: §1 row 2.
15. **Old vs new — UNVERIFIED.** With 343 modules and 1573 internal edges, generation-difference between older and newer domains is statistically certain but cannot be pinned from a static read. The walkthrough should flag any sub-package whose conventions look out of step with its siblings. — Source: SYSTEM_OVERVIEW LEGACY ASSESSMENT. Status: open.

---

## Conversion to backlog items

When the team is ready to act, items convert in this order:

1. **Item 10** — write **ADR-0001** declaring the layering rule (step 1.4a), translate it to import-linter contracts (1.4b), grandfather all current violations (1.4c), then close them one ranked refactor at a time (1.7).
2. **Items 1–11 in §2** — feed the violations table in `docs/architecture/layering-analysis.md` (step 1.4c). Damage formula: `LOC(source) + LOC(target) + 5 × reverse-imports + 10 × heavy-dep-touch`. Top row drives 1.6b's snapshot fixtures.
3. **Items 13, 14** — hold for **Part 2**: the single-boundary contract becomes ADR-0002 (step 2.2a); the phantom-feature flag is a cleanup that may or may not need its own ADR.
4. **Items 1, 5, 6, 12** — small ADRs of their own when someone has the energy. They are cheap individually but compound the "many bandaids" feel of the codebase.

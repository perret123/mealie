---
status: "accepted"
date: 2026-05-08
decision-makers: Mealie AAC-foundation team
consulted: arc42 chapter 5 authors; LikeC4 model owners
informed: future contributors; reviewers
---

# Adopt a classical layered architecture, enforced by import-linter

## Context and Problem Statement

Mealie's package layout (`mealie/{routes,services,repos,db,schema,core,pkgs}`) tells a layered story, but the import graph (`docs/architecture/grimp.dot`, 343 modules / 1573 internal `mealie.*` edges) contradicts it on at least 11 distinct package-level edges (see [`docs/architecture/open-questions.md`](../architecture/open-questions.md) §2). The most prominent: `mealie.schema → mealie.db` (34 module imports), `mealie.core → mealie.{repos,schema,db}` (5+7+4), `mealie.db → mealie.{repos,services,schema}` (3+2+2), `mealie.repos → mealie.services` (3). These edges have gone unreviewed in PRs because there was no contract to gate them — reviewers had to spot them by hand, and rarely did.

This ADR establishes a **classical layered architecture** for the application code under `mealie/`, and a **CI-enforced contract** so layer-rule violations cannot land silently.

The scope is the `mealie` Python package only (the FastAPI backend). The frontend (`frontend/`) and the LikeC4 model (`docs/architecture/`) are out of scope for this rule.

## Decision Drivers

* **Reviewability.** A reviewer should reject a layer-violating PR by reading CI output, not by chasing imports across files.
* **Onboarding speed.** A new contributor should be able to read this ADR + run `lint-imports` and know within minutes which edges are forbidden.
* **No legitimisation of drift.** Inferring the rule from current code would bake in the smell. The rule must describe the *target* topology, not the present-day one.
* **Forward-compatible cure path.** Existing violations should not block adoption; they should be tracked, ranked, and closed one at a time.
* **Tool reproducibility.** Whatever rule is chosen must be checkable both locally (developer machine) and in CI without divergence.

## Considered Options

* **(a) Status quo — no formal rule.** Reviewers spot wrong-direction imports by eye.
* **(b) Infer the layering from current code.** Read `grimp.dot`, accept whatever shape exists, write the rule to match.
* **(c) Adopt the layered architecture target topology and grandfather current violations.** Declare the *intended* shape; pin every existing violating edge into `ignore_imports` so the linter goes green on day one; close those entries one ranked refactor at a time.

## Decision Outcome

Chosen option: **(c) Adopt the layered target and grandfather current violations**.

The layering, top → bottom:

| Position | Package | Responsibility |
|---|---|---|
| 1 (top) | `mealie.routes` | FastAPI controllers |
| 2 | `mealie.services` | Business logic + integrations |
| 3 | `mealie.repos` | Data access (Repository pattern over SQLAlchemy) |
| 4 (bottom) | `mealie.db` | SQLAlchemy models, sessions, alembic |

Cross-cutting (importable by any layer; **must not** import any application layer):

| Package | Responsibility |
|---|---|
| `mealie.schema` | Pydantic 2 DTOs |
| `mealie.core` | Settings, security, deps, logging, exceptions |
| `mealie.pkgs` | Generic utilities (cache, i18n, img, safehttp, stats) |

**Allowed.** A module in a layer may import: any module strictly *below* it in the layer order; any module in a cross-cutting package; standard library and third-party packages.

**Forbidden.** A module may not import:
* Upward across layers (e.g. `mealie.repos` may not import `mealie.services`).
* From a cross-cutting package into any application layer (e.g. `mealie.schema` may not import `mealie.db`).
* `mealie.pkgs` may additionally not import `mealie.schema` or `mealie.core` — `pkgs` is the foundation cross-cutting layer; it must stay free of application-shape concerns.

**Out of scope of this ADR (parked for separate ADRs):**
* `mealie.middleware`, `mealie.lang`, `mealie.app`, `mealie.main`, `mealie.assets` — small components whose layer placement is open question 7–9 in `open-questions.md`. They are excluded from contracts at v1; if they grow, a future ADR brings them in.

### Consequences

* Good, because the rule is greppable, lintable, and reviewable as part of every PR.
* Good, because the cure path is incremental — no big-bang refactor; one ranked violation at a time (step 1.7).
* Good, because the import graph (`grimp.dot`) and the LikeC4 Component view become reviewable artefacts: a structural change must update both, and CI catches drift.
* Bad, because contracts will be noisy on day one (every grandfathered edge is an `ignore_imports` line). Mitigation: `layering-analysis.md` (1.4c) explains why each entry exists and ranks them by damage.
* Bad, because the rule constrains design choices. A future feature that genuinely needs to break a layer must do so by writing a follow-up ADR that supersedes this one for that scope, not by relaxing the contract. Mitigation: explicit `superseded by ADR-NNNN` machinery exists in MADR v4 (see ADR-0000).
* Bad, because the small components (`middleware`, `lang`, `app`, `main`, `assets`) are excluded at v1. They could quietly accumulate cross-layer imports until brought in. Mitigation: open-question §2 row 7 tracks this; if they grow, a follow-up ADR adds them.

### Confirmation

* **import-linter contracts in `pyproject.toml`** under `[tool.importlinter]` and one `[[tool.importlinter.contracts]]` block per forbidden direction. The contract set is mechanical translation of the "Forbidden" list above:
  * one upward-pair contract per pair across the four layers (`routes ← services`, `routes ← repos`, `routes ← db`, `services ← repos`, `services ← db`, `repos ← db`) → 6 upward-direction contracts;
  * one purity contract per cross-cutting package (`schema`, `core`, `pkgs`) → 3 purity contracts;
  * `pkgs ↛ schema` and `pkgs ↛ core` → combined into 1 `pkgs`-foundation contract.
* **Grandfathering.** Each currently-failing edge is added to the relevant contract's `ignore_imports` list verbatim. The ledger of grandfathered entries is the input to `docs/architecture/layering-analysis.md` (step 1.4c).
* **No relaxation.** A grandfathered entry is closed by *removing* it (refactor-driven), never by widening `source_modules` or `forbidden_modules`.
* **Bite test.** Each non-empty contract is verified to bite by removing one `ignore_imports` entry and confirming `lint-imports` reports BROKEN, then restoring.
* **CI.** `uv run lint-imports` runs as a step in [`.github/workflows/test-backend.yml`](../../.github/workflows/test-backend.yml), job `tests`, after the Ruff lint step. The job is invoked from `pull-requests.yml` on every PR targeting `mealie-next`. — verified 2026-05-08.
* **Refactor evidence — verified 2026-05-08.** Step 1.7 closed one grandfathered entry (`mealie.services.scheduler.tasks.delete_old_checked_shopping_list_items → mealie.routes.households.controller_shopping_lists`) by relocating `publish_list_item_events` from the controller to `mealie/services/household_services/shopping_lists.py`. Post-refactor: 72 ignore_imports entries (was 73); `lint-imports` 10/10 kept; 574 unit tests pass; both syrupy snapshots stable; the post-refactor `grimp.dot` diff shows the violating edge gone and one new in-services edge added. The discipline — refactor → snapshot stays green → remove ignore_imports → re-run `lint-imports` → commit — is now demonstrated end-to-end.

## Pros and Cons of the Options

### (a) Status quo — no formal rule

* Good, because zero authoring overhead.
* Bad, because wrong-direction edges keep accumulating with no review gate.
* Bad, because new contributors cannot tell "intended" from "accidental" couplings.
* Bad, because the package layout already implies a layered model — the absence of a rule is a *broken promise*, not a neutral state.

### (b) Infer the layering from current code

* Neutral, because it produces a green linter on day one.
* Bad, because it legitimises every drift edge currently in `grimp.dot` — including `mealie.schema → mealie.db`'s 34 imports — as "intended". The rule then describes the smell, not the cure.
* Bad, because future violations of the *real* intended shape would not show up; the linter would be a false sense of safety.

### (c) Adopt the target and grandfather

* Good, because the rule describes the cure topology, not the disease.
* Good, because every grandfathered entry is a tracked debt item (visible in `pyproject.toml`'s `ignore_imports` and ranked in `layering-analysis.md`).
* Good, because progress is measurable: each closed entry is a green-arrow change in CI.
* Neutral, because the linter is green on day one but `pyproject.toml`'s `ignore_imports` lists are large. Reviewers must read them.
* Bad, because new code edges can be slipped past by adding to `ignore_imports`. Mitigation: a code-review rule (in `AGENTS.md`) that no new `ignore_imports` entry lands without a reviewer-acknowledged note, **and** a CI lint that fails when an `ignore_imports` line is added but no `layering-analysis.md` row updates.

## More Information

* Layering rule input: [`docs/architecture/open-questions.md`](../architecture/open-questions.md) §2.
* Ground-truth import graph: [`docs/architecture/grimp.dot`](../architecture/grimp.dot).
* arc42 chapter linking this rule: [`docs/arc42/05-building-block-view.md`](../arc42/05-building-block-view.md).
* Damage ranking that drives the cure order: [`docs/architecture/layering-analysis.md`](../architecture/layering-analysis.md) (created in step 1.4c).
* Visual cure target: [`docs/architecture/layering/target.view.c4`](../architecture/layering/target.view.c4) (created in step 1.4d).
* Meta-ADR for the format used: [ADR-0000](0000-record-architecture-decisions.md).

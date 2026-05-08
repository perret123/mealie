---
status: "accepted"
date: 2026-05-08
decision-makers: Mealie AAC-foundation team
consulted: arc42 chapter 5 authors; LikeC4 model owners; Mealie self-hoster community (existing OpenAI feature)
informed: future contributors; reviewers; downstream packagers
---

# Route LLM calls through a LiteLLM sidecar

## Context and Problem Statement

Step 2.0 pinned Mealie's LLM boundary to a single Python file: `mealie/services/openai/openai.py` (verified by `grep -rln "import openai\|from openai" mealie/`). Five user-facing features depend on it — ingredient parsing, recipe-from-image, recipe-from-URL (OpenAI fallback), recipe-from-video transcribe, admin debug — each behind a route enumerated in [`docs/architecture/llm.view.c4`](../architecture/llm.view.c4). The wrapper is configured by twelve `OPENAI_*` environment variables (`mealie/core/settings/settings.py:391-421`), the most relevant of which is `OPENAI_BASE_URL`: the wrapper already accepts an OpenAI-compatible endpoint, defaulting to `https://api.openai.com/v1`.

Three concerns motivate moving past a direct OpenAI integration:

1. **Provider choice.** Self-hosters increasingly want Anthropic, Azure, or local (Ollama/vLLM) models, both for cost and for data residency. Today Mealie speaks only the OpenAI wire shape, with no routing layer.
2. **Resilience.** Step 2.0 surfaced the `RateLimitError` paths in `mealie/services/scraper/scraper_strategies.py:554`, but Mealie has no fallback policy: a transient OpenAI outage breaks every LLM-backed feature with no graceful degradation. Step 2.3 plans to *experiment* with fallback and per-key rate limiting; that needs a swappable target.
3. **Anti-corruption boundary (step 2.4).** The Pydantic/Instructor anti-corruption layer should not bake provider-specific quirks (Anthropic vs OpenAI vs Gemini structured-output semantics) into the Python wrapper. A gateway upstream can normalise those before Mealie's typed boundary.

This ADR decides *where* the routing/fallback layer lives — Python in-process, an out-of-process sidecar, or no routing at all — and is the structural prerequisite for steps 2.3 and 2.4.

Scope: the `mealie/services/openai/openai.py` boundary and the deployment topology around it. Out of scope: the typed-Pydantic anti-corruption layer (deferred to a later ADR alongside step 2.4).

## Decision Drivers

* **Minimum Python blast radius.** The wrapper already supports `OPENAI_BASE_URL`; a routing solution that reuses that path is a config change, not a code change. Step 2.0's smoke baseline (`docs/architecture/llm-baseline.md`) must remain valid — only `base_url` and credentials may change in 2.2c.
* **Layering preservation.** ADR-0001 forbids upward and cross-cutting layer violations. A routing solution that adds a new application-layer dependency (especially one that pulls in many third-party SDKs) risks new `ignore_imports` lines.
* **Provider-mix experiments without per-route branching.** Step 2.3 wants to sabotage one provider and prove the fallback fires across *every* baseline row, not just the "AI parse" row. That means the fallback must live somewhere the route handlers don't see.
* **Operator simplicity.** Mealie's audience is self-hosters running compose. One extra container is acceptable; a fragile in-Python orchestration layer that needs Mealie redeployment to add a provider is not.
* **Decoupling from Mealie's release cadence.** Gateway logic (fallback rules, rate limits, model name aliases) should be reconfigurable without restarting the Mealie process or invalidating the import graph.

## Considered Options

* **(a) Keep the OpenAI SDK; rely on `OPENAI_BASE_URL`.** Self-hosters point at any OpenAI-compatible endpoint themselves (Azure, vLLM, llama.cpp's OpenAI shim). No routing, no fallback.
* **(b) Add a Python-side router as a library dependency** (`litellm` SDK, OpenRouter SDK, or a hand-rolled retry/fallback wrapper). The single Python file at `mealie/services/openai/openai.py` imports a new package and dispatches across providers in-process.
* **(c) Run LiteLLM as a Docker sidecar** speaking OpenAI-compatible HTTP. Mealie continues to speak the OpenAI wire shape; only `OPENAI_BASE_URL` and the API key change.

## Decision Outcome

Chosen option: **(c) LiteLLM proxy sidecar**.

The sidecar is added to `docker/docker-compose.dev.yml` first (gating self-hosters until step 2.4 stabilises the typed boundary), with provider mappings declared in a version-controlled `docker/litellm/config.yaml`. Mealie talks to it on port 4000; the only Mealie-side change is setting `OPENAI_BASE_URL=http://litellm:4000` (compose) or `http://localhost:4000` (host-Mealie + compose-deps). The OpenAI external-actor element in `docs/architecture/model.c4` stays — LiteLLM forwards to it (and, in step 2.3, optionally to other providers).

Option (a) does not address resilience or fallback (driver §3), so it cannot stand alone past step 2.2. Option (b) widens the Python import surface (every provider's SDK becomes a transitive Mealie dependency), risks new ADR-0001 violations, and ties gateway-config changes to Mealie's release cycle. Option (c) is the only one that meets *all four* decision drivers.

### Consequences

* Good, because the Python wrapper does not change. `lint-imports` stays at 10 kept / 0 broken; the layering grandfather list (`pyproject.toml`'s `ignore_imports`) does not grow. ADR-0001's contracts are unaffected.
* Good, because the smoke baseline (`llm-baseline.md`) is reusable verbatim — step 2.2c re-runs the same five rows with `OPENAI_BASE_URL` flipped, asserting same status codes and same JSON shape.
* Good, because `docker/litellm/config.yaml` becomes the single point where provider routing, fallback, and rate-limiting are declared — reviewable in PRs, decoupled from Mealie's `mealie/core/settings/settings.py`, and rolling-restartable independently of the Mealie process.
* Good, because step 2.4's typed Pydantic/Instructor boundary can stay provider-agnostic — provider-specific structured-output quirks are normalised by the sidecar before the wrapper ever sees them.
* Bad, because one more container to operate. The sidecar adds an extra port, an extra healthcheck, and an extra failure mode that operators must monitor; we mitigate by giving it a `--healthcheck` endpoint and documenting the failure modes in `docker/litellm/README.md`.
* Bad, because every LLM call now traverses an extra network hop. On localhost / Docker bridge this is typically <2ms but still non-zero; for the high-fan-out parser (`OPENAI_WORKERS`, default 2) the cumulative latency is small but real.
* Bad, because secrets shift from Mealie's `.env` to the sidecar's config (or environment). Operators must learn a second secret-management surface; we mitigate by reading provider keys from the sidecar's environment (so existing `.env` workflows keep working), not from a config file containing literal keys.
* Bad, because the sidecar is a single point of failure for *all* LLM-backed features. Mitigation: the existing per-feature `OPENAI_FEATURE` and `OPENAI_ENABLE_*` flags already let operators disable LLM features wholesale, so a sidecar outage does not crash recipe creation — it only disables the AI-assisted variants.
* Neutral, because adopting the sidecar is reversible: removing the LiteLLM service from compose and resetting `OPENAI_BASE_URL=https://api.openai.com/v1` returns Mealie to step 2.0's baseline with no code changes.

### Confirmation

* **Smoke equivalence (step 2.2c).** Re-run all five rows of `docs/architecture/llm-baseline.md` with `OPENAI_BASE_URL=http://localhost:4000` and the same `OPENAI_MODEL=gpt-5-mini`. Pass criterion: every row returns the same HTTP status code and the same top-level JSON keys as the row's "verified at 2.0" body. A 5xx, a missing key, or a structurally different body is a stop-and-diagnose signal — *the contract is not loosened to make red turn green*, mirroring ADR-0001.
* **No layering regression.** `uv run lint-imports` stays at 10 kept / 0 broken (the wrapper imports nothing new; the sidecar runs out-of-process). Verified locally and in CI on every PR via `.github/workflows/test-backend.yml`.
* **No model-graph regression.** `npx -y likec4 validate --ignore-layout docs/architecture` stays green after `docs/architecture/llm.view.c4` is updated to add the LiteLLM container element and reroute the wrapper's outbound edge.
* **Fallback experiment (step 2.3).** Sabotage the primary provider in `docker/litellm/config.yaml` (e.g., wrong API key) and re-run the same five rows. Pass criterion: every row still returns 200 (via the configured fallback). The experiment results are pinned in `docs/architecture/llm-experiments.md`.
* **Configuration ledger.** The set of providers, model names, and fallback chains lives in `docker/litellm/config.yaml`, version-controlled. Any structural change to it (new provider, new fallback rule) requires a PR — mirroring the "no silent layering edge" rule in ADR-0001.

## Pros and Cons of the Options

### (a) Keep the OpenAI SDK; rely on `OPENAI_BASE_URL`

* Good, because zero new infrastructure. The existing wrapper already supports any OpenAI-compatible base URL.
* Good, because operators can already point at Azure / vLLM / llama.cpp's OpenAI shim today.
* Bad, because no fallback policy. A primary-provider outage breaks every LLM feature; `RateLimitError` is the only path Mealie acknowledges and it just propagates upward.
* Bad, because no provider mix per call. A self-hoster who wants "use Anthropic for parsing but OpenAI Whisper for transcription" cannot express that without forking.
* Bad, because step 2.3 (fallback experiments) becomes infeasible without bespoke wrapper code — pushing logic *into* the Python layer that option (c) keeps *out* of it.

### (b) Add a Python-side router as a library dependency

* Good, because no new container. One process, one operational surface.
* Good, because the router can read Mealie's existing settings module directly — no separate config file.
* Neutral, because LiteLLM (the most likely candidate library) is well-maintained and used in production at many companies.
* Bad, because every supported provider's SDK becomes a transitive Mealie dependency at install time. The Python image grows; install latency grows; supply-chain surface grows.
* Bad, because the router likely violates ADR-0001 — it would import provider SDKs at module level inside `mealie.services`, and any helper it pulls into `mealie.core` or `mealie.pkgs` to share configuration could trip the cross-cutting purity contracts.
* Bad, because gateway changes (new provider, new fallback rule) require a Mealie release. Operators cannot tune routing without a redeployment cycle.
* Bad, because it concentrates failure: a bug in the router crashes the Mealie process. Option (c)'s sidecar can be restarted without touching Mealie.

### (c) Run LiteLLM as a Docker sidecar

* Good, because the Python wrapper does not change. ADR-0001's import contracts are untouched; `lint-imports` stays green by construction.
* Good, because `docker/litellm/config.yaml` is the single ledger for routing — version-controlled, PR-reviewable, restart-only-the-sidecar.
* Good, because step 2.3's experiments are mechanical — edit the config, re-run the smoke baseline.
* Good, because secrets stay in environment variables (the sidecar reads `OPENAI_API_KEY` from its env, not from the config file), so existing `.env` workflows keep working.
* Neutral, because LiteLLM's OpenAI-compatible surface is wide but not universal — corner-case OpenAI features (e.g., file uploads beyond images, fine-tuning APIs) may not be perfectly transparent. Mealie does not currently use those; we monitor as features are added.
* Bad, because one extra container, one extra port, one extra failure mode. Mitigated by `OPENAI_ENABLE_*` flags letting operators disable AI features wholesale.
* Bad, because every LLM call adds a network hop. <2ms on local Docker bridge; non-zero but acceptable.

## More Information

* Step 2.0 baseline being preserved: [`docs/architecture/llm-baseline.md`](../architecture/llm-baseline.md).
* Step 2.1 LLM data-path view (the boundary this ADR moves): [`docs/architecture/llm.view.c4`](../architecture/llm.view.c4).
* The wrapper that already supports `OPENAI_BASE_URL`: `mealie/services/openai/openai.py:115`.
* The twelve env vars wired into the wrapper at boot: `mealie/core/settings/settings.py:391-421`.
* The compose service introduced by this ADR: `docker/docker-compose.dev.yml` `services.litellm` (added 2026-05-08 alongside this ADR). Operator notes: [`docker/litellm/README.md`](../../docker/litellm/README.md).
* LiteLLM proxy upstream: https://docs.litellm.ai/docs/proxy/quick_start (model_list / fallbacks / rate-limit reference).
* Layering contract this ADR is structurally compatible with: [ADR-0001](0001-adopt-layered-architecture.md) — `Decision Outcome` §"Forbidden". The sidecar adds zero Python imports, so no contract is touched.
* When to revisit: after step 2.4 lands and the typed Pydantic/Instructor boundary is in place, evaluate whether the production compose (`docker/docker-compose.yml`) should adopt the sidecar by default. That decision lives in a follow-up ADR.

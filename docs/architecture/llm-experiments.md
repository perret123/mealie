# LLM experiments — fallback + rate-limit (step 2.3)

> Step 2.3 deliverable. Companion of [ADR-0002](../decisions/0002-introduce-litellm-sidecar.md). Records what the LiteLLM gateway *actually does* when the primary provider fails or the request rate exceeds a configured budget — and what Mealie sees through its single boundary in `mealie/services/openai/openai.py`.

## Why this file exists

ADR-0002 §Confirmation makes two structural promises that `llm-baseline.md` cannot answer alone:

1. The sidecar is the place where **resilience policy lives**. Step 2.3 must demonstrate fallback firing end-to-end, not just claim it.
2. The sidecar is the place where **rate limits are observed**. Mealie's existing `RateLimitError` path (`mealie/services/scraper/scraper_strategies.py:554`) was written assuming OpenAI returned 429 directly; with the sidecar in front, we need to know what Mealie *actually receives*.

This file is the regression net for those promises.

## Methodology

For each experiment:

1. Edit `docker/litellm/config.yaml` to the YAML shown.
2. `docker compose -f docker/docker-compose.dev.yml restart litellm` and wait for `/health/liveliness` to return 200.
3. Drive the gateway via `POST /v1/chat/completions` (the same endpoint the wrapper hits — auth is open in dev, any bearer works).
4. Capture the HTTP status code, top-level JSON keys, and the relevant `docker logs mealie_dev_litellm` line.
5. Restore the step-2.2 baseline config at the end of this file.

The `model_name` key is what Mealie sends on the wire (`OPENAI_MODEL=gpt-5-mini`); the `litellm_params.model` is the upstream identifier LiteLLM forwards to. Mealie never sees the upstream identifier — that is the layer we are exercising.

## Step-2.2 baseline (control)

Reference config — what's restored at the end of this file:

```yaml
model_list:
  - model_name: gpt-5-mini
    litellm_params:
      model: openai/gpt-5-mini
      api_key: os.environ/OPENAI_API_KEY
litellm_settings:
  drop_params: true
  set_verbose: false
```

Smoke probe (used as the "did the gateway respond at all" signal in every experiment):

```bash
curl -s -o /tmp/r.json -w "http=%{http_code}\n" http://localhost:4000/v1/chat/completions \
  -H "Authorization: Bearer sk-anything" -H "Content-Type: application/json" \
  -d '{"model":"gpt-5-mini","messages":[{"role":"user","content":"reply with the single word OK"}]}'
jq '{model, content: .choices[0].message.content, finish: .choices[0].finish_reason}' /tmp/r.json
```

Baseline run: **`http=200`**, body shape `{id, model, choices, usage}`. (Already verified at step 2.2c — that's the row this file builds on.)

---

## Experiment 1 — fallback fires when the primary key is wrong

**Hypothesis.** A bad-key primary causes the upstream call to 401; with a fallback configured, the gateway should retry against the fallback deployment and return its 200 to the client *transparently* — the client (Mealie's wrapper) sees a normal success.

**Config diff.** Two deployments share an upstream model but different keys; `litellm_settings.fallbacks` redirects `gpt-5-mini` → `gpt-5-mini-fallback`.

```yaml
model_list:
  - model_name: gpt-5-mini
    litellm_params:
      model: openai/gpt-5-mini
      api_key: sk-deliberately-invalid-key-for-experiment-1
  - model_name: gpt-5-mini-fallback
    litellm_params:
      model: openai/gpt-5-mini
      api_key: os.environ/OPENAI_API_KEY

litellm_settings:
  drop_params: true
  set_verbose: false
  fallbacks:
    - gpt-5-mini: ["gpt-5-mini-fallback"]
```

**Result.** `http=200` in **2.92s**. Body shape unchanged: `{id, model: "gpt-5-mini-2025-08-07", choices, usage}`. Sidecar log shows a single `POST /v1/chat/completions HTTP/1.1 200 OK` — the failed primary attempt is internal, not surfaced.

**Implication for Mealie.** The wrapper sees nothing unusual. `OpenAIService.get_response` returns a populated `OpenAIText`/`OpenAIIngredients`/`OpenAIRecipe`; no `OpenAIServiceError` is raised. ⇒ A primary-key rotation accident behind the gateway is a non-event for Mealie operators, *provided a fallback chain is configured*.

---

## Experiment 2 — fallback fires when the primary model doesn't exist

**Hypothesis.** A 404 from the upstream (model name doesn't exist) is in the same error class as 401 from LiteLLM's perspective; the same fallback chain should fire.

**Config diff** (only the primary's `litellm_params.model` changes vs experiment 1):

```yaml
model_list:
  - model_name: gpt-5-mini
    litellm_params:
      model: openai/gpt-99-doesnotexist
      api_key: os.environ/OPENAI_API_KEY
  - model_name: gpt-5-mini-fallback
    litellm_params:
      model: openai/gpt-5-mini
      api_key: os.environ/OPENAI_API_KEY

litellm_settings:
  drop_params: true
  set_verbose: false
  fallbacks:
    - gpt-5-mini: ["gpt-5-mini-fallback"]
```

**Result.** `http=200` in **5.43s** (the 404 round-trip burns longer than experiment 1's 401). Body shape unchanged. Sidecar logs the same single `200 OK` — the 404 is internal.

**Implication for Mealie.** Same as experiment 1: silent success. The added latency is small enough to fit comfortably under `OPENAI_REQUEST_TIMEOUT=300` (the default).

---

## Experiment 3 — control: primary fails, no fallback

**Hypothesis.** Without a `fallbacks` entry, the primary's error must propagate to the client. Mealie's `OpenAIServiceError` path is what receives it.

**Config diff** (single deployment, no fallback section):

```yaml
model_list:
  - model_name: gpt-5-mini
    litellm_params:
      model: openai/gpt-5-mini
      api_key: sk-deliberately-invalid-key-for-experiment-3

litellm_settings:
  drop_params: true
  set_verbose: false
```

**Result.** `http=401` in **0.66s**. Body is a structured error envelope:

```json
{
  "error": {
    "message": "litellm.AuthenticationError: AuthenticationError: OpenAIException - Incorrect API key provided: sk-delib********************************nt-3. […] Received Model Group=gpt-5-mini\nAvailable Model Group Fallbacks=None",
    "code": "401"
  }
}
```

Two valuable details:

- The bad key is partially obfuscated by LiteLLM (`sk-delib********nt-3`) — operator paste-into-issue safer than a raw OpenAI 401.
- The error message explicitly names `Available Model Group Fallbacks=None` — the gateway tells you why it couldn't recover.

**Implication for Mealie.** The wrapper's `AsyncOpenAI` client raises `openai.AuthenticationError` (HTTP 401), which `mealie/services/openai/openai.py` translates into the existing `OpenAIServiceError` path; the route handlers (`mealie/routes/admin/admin_debug.py:56`, `mealie/services/scraper/scraper_strategies.py:557`) already log and return their normal failure responses. ⇒ Mealie's behaviour with a bad-key gateway is identical to its behaviour with a bad-key direct-OpenAI: degraded, but well-behaved. The gateway adds *no* new failure modes here.

---

## Experiment 4 — rate-limit observation under N concurrent requests

**Hypothesis.** With `rpm=1` configured on the primary deployment and `num_retries=0`, five concurrent calls should expose how the gateway responds when its rate budget is saturated — does it return `429` immediately, or queue?

**Config diff:**

```yaml
model_list:
  - model_name: gpt-5-mini
    litellm_params:
      model: openai/gpt-5-mini
      api_key: os.environ/OPENAI_API_KEY
      rpm: 1

litellm_settings:
  drop_params: true
  set_verbose: false
  num_retries: 0
  request_timeout: 30
```

**Probe** (5 concurrent curls of the same single-token request):

```bash
for i in 1 2 3 4 5; do
  ( curl -s -o /tmp/r4_$i.json -w "req$i: http=%{http_code} time=%{time_total}s\n" ... ) &
done; wait
```

**Result.** All five returned `http=200`; latency ramped linearly:

| request | http | wall time |
|---|---|---|
| req3 | 200 | 2.38s |
| req1 | 200 | 5.29s |
| req2 | 200 | 7.67s |
| req4 | 200 | 11.06s |
| req5 | 200 | 13.28s |

**Implication for Mealie.** The gateway's default rate-limit response is **queueing**, not `429`. The client sees only added latency. Mealie's wrapper has `OPENAI_REQUEST_TIMEOUT=300` (settings.py:417) and the parser's worker pool is `OPENAI_WORKERS=2` (settings.py:407), so a 5-deep queue at ~3s/req fits comfortably under the timeout — Mealie operators with bursty workloads (e.g., bulk ingredient parse on a 30-line recipe) will see the AI parse take longer, not fail.

This means the existing `RateLimitError` path in `mealie/services/scraper/scraper_strategies.py:554` is **rarely** exercised once the gateway is in front. To make Mealie's existing error path testable (step 2.4), an operator would need to either (a) tighten `OPENAI_REQUEST_TIMEOUT` so the queue exceeds it, or (b) configure the gateway with `num_retries=0` *and* a low enough `request_timeout` that the queue itself times out — which then *does* surface a 429-equivalent error.

---

## What we now know (executive summary)

| Concern | Step 2.0 (direct OpenAI) | Step 2.2 + fallback (this file) |
|---|---|---|
| Primary key rotated wrong | Mealie raises `OpenAIServiceError`, AI features fail | **Silent success** if a fallback deployment with a working key is configured (exp 1) |
| Primary model deprecated/unavailable | Mealie raises `OpenAIServiceError`, AI features fail | **Silent success** if a fallback deployment with a working model is configured (exp 2) |
| Primary fails with no fallback | Mealie raises `OpenAIServiceError` | Same — gateway is transparent (exp 3) |
| Bursty workload | OpenAI 429 → `RateLimitError` propagates | Gateway **queues**; latency ramps; Mealie sees no error within `OPENAI_REQUEST_TIMEOUT` (exp 4) |

Step 2.3 confirms the structural promise of ADR-0002 §Confirmation: the sidecar is the place where resilience policy lives, and it lets us add resilience *without modifying Mealie's Python boundary*. Step 2.4's typed-Pydantic anti-corruption layer can therefore assume the network-layer concerns are already handled upstream.

## Open follow-ups (out of scope for step 2.3)

- **Multi-provider fallback chain.** All four experiments stayed within OpenAI. The same `fallbacks` syntax accepts cross-provider chains (e.g., `gpt-5-mini` → `claude-3-7-sonnet` → `local-ollama`); we have not exercised those because the AAC-foundation exercise scopes to OpenAI. A follow-up ADR (separate from this file) would record the choice once a real second provider lands.
- **Observability.** The sidecar's `set_verbose: false` (chosen for PII reasons in `docker/litellm/config.yaml`) makes per-call latency visible only in HTTP timing. A follow-up could wire LiteLLM's structured-log mode into a log aggregator and surface fallback firings as a metric.
- **Gateway HA.** Step 2.2 keeps the gateway as a single container (single point of failure for *all* LLM features). Adoption in production compose, plus optional gateway-pair, is the decision deferred by ADR-0002 to a future ADR.

## Restore

The step-2.2 baseline config (`docker/litellm/config.yaml`) was restored at the end of the experiment session, and `gpt-5-mini` round-trip re-verified. No artefact persists beyond this document and the four config snapshots reproduced inline above.

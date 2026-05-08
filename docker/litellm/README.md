# LiteLLM sidecar — operator notes

This directory holds the LiteLLM proxy config consumed by the `litellm` service in
[`docker/docker-compose.dev.yml`](../docker-compose.dev.yml). The sidecar is the
structural change documented in [ADR-0002](../../docs/decisions/0002-introduce-litellm-sidecar.md);
read that first for the *why*.

## What it does

LiteLLM exposes an OpenAI-compatible HTTP API on `localhost:4000`. Mealie keeps
talking the OpenAI wire shape (no Python changes); only `OPENAI_BASE_URL` flips
from `https://api.openai.com/v1` to `http://localhost:4000`.

The sidecar then forwards each call to the configured upstream provider —
OpenAI today, with Anthropic / local Ollama / others arriving in step 2.3's
fallback experiments.

## Run it

```bash
# 1. Make sure your .env has OPENAI_API_KEY (rotated after the AAC exercise — see HANDOVER.md).
# 2. Start the dev dependencies including the sidecar:
docker compose -f docker/docker-compose.dev.yml up -d litellm

# 3. Point Mealie at it. Either edit .env:
#       OPENAI_BASE_URL=http://localhost:4000
#    or export it for the dev session:
export OPENAI_BASE_URL=http://localhost:4000

# 4. Restart Mealie's backend (the wrapper reads OPENAI_BASE_URL at process start).

# 5. Smoke-test (one of the rows from llm-baseline.md):
curl -X POST http://localhost:17900/api/parser/ingredient \
  -H 'Authorization: Bearer <your-token>' \
  -H 'Content-Type: application/json' \
  -d '{"parser":"openai","ingredient":"2 cups all-purpose flour, sifted"}'
```

A `200` with the same JSON shape as the step-2.0 baseline confirms the sidecar
is transparent. A `5xx` or a structurally different body is a stop-and-diagnose
signal — the contract is *not* loosened to make red turn green (mirroring
ADR-0001's grandfather discipline).

## Roll back to direct OpenAI

The sidecar is reversible. Stop the container and reset `OPENAI_BASE_URL`:

```bash
docker compose -f docker/docker-compose.dev.yml stop litellm
unset OPENAI_BASE_URL                 # or set it back to https://api.openai.com/v1 in .env
# restart Mealie
```

No code changes; no config to undo elsewhere.

## Configuration

Routing, model aliases, and (later) fallback chains live in [`config.yaml`](config.yaml).
Edit, then `docker compose restart litellm` — Mealie does not need to restart.

The sidecar reads provider keys from its own environment (currently
`OPENAI_API_KEY`, plumbed in `docker-compose.dev.yml`). Do **not** put literal
keys into `config.yaml`; the `os.environ/<NAME>` form keeps secrets in the
compose env and out of git.

## Failure modes

- **Sidecar down.** Every LLM-backed Mealie feature returns its existing error
  (`OpenAIServiceError`). Non-AI features are unaffected. Operators who want
  graceful degradation can disable AI features wholesale via the existing
  `OPENAI_ENABLE_*` flags (see `mealie/core/settings/settings.py:403-405`).
- **Upstream provider down.** Today (step 2.2) the sidecar simply propagates
  the upstream error. Step 2.3 adds explicit fallback rules in `config.yaml`.
- **Wrong key.** LiteLLM returns the upstream's `401` verbatim; Mealie raises
  `OpenAIServiceError`. Rotate via the sidecar's environment, not via
  Mealie's `.env` (Mealie no longer holds the key).

## Production compose

Adoption in `docker/docker-compose.yml` is intentionally deferred until step 2.4
stabilises the typed-Pydantic boundary. ADR-0002's "More Information" notes
when that decision is revisited.

# LLM baseline — Mealie ↔ OpenAI

> Step 2.0 deliverable. Pins the working baseline of Mealie's OpenAI integration *before* the LiteLLM gateway lands in step 2.2. Step 2.2c re-runs every row through the gateway and checks for the same status codes / response shapes.

## Configuration

`.env` (gitignored):

```env
OPENAI_API_KEY=sk-***   # set locally; key rotated after the exercise
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-5-mini
# OPENAI_AUDIO_MODEL=whisper-1                  (default)
# OPENAI_ENABLE_IMAGE_SERVICES=true             (default)
# OPENAI_ENABLE_TRANSCRIPTION_SERVICES=true     (default)
```

Feature flag at startup (`mealie/app.py:91-92`): `Enabled: True`.
Public probe (`GET /api/app/about`): `enableOpenai: true`, `enableOpenaiImageServices: true`, `enableOpenaiTranscriptionServices: true`.
Admin probe (`GET /api/admin/about`, bearer-gated): same.

## Smoke-test surfaces

| feature                     | route (method + path)                          | trigger                                      | success signal              | verified at 2.0 |
| --------------------------- | ---------------------------------------------- | -------------------------------------------- | --------------------------- | --------------- |
| Config sanity (no LLM call) | `GET /api/app/about`                           | hit endpoint                                 | `enableOpenai: true`; 200   | ✓               |
| Config sanity (admin)       | `GET /api/admin/about`                         | bearer-gated                                 | `enableOpenai: true`; 200   | ✓               |
| Parse ingredient (AI)       | `POST /api/parser/ingredient`                  | recipe editor → "AI parse" (or curl)         | parsed JSON; 200            | ✓               |
| Parse ingredients (AI bulk) | `POST /api/parser/ingredients`                 | bulk parse                                   | parsed JSON list; 200       | (re-verify 2.2c) |
| Recipe from image (AI)      | `POST /api/recipes/create-from-image`          | new recipe → "From image"                    | new recipe id; 201          | (re-verify 2.2c) |

The "verified at 2.0" column captures what was actually exercised against `gpt-5-mini` at this step. The remaining rows are wired but not yet smoke-tested; step 2.2c re-runs **all** rows through the LiteLLM sidecar.

## Verified call — parse one ingredient

Input: `"2 cups all-purpose flour, sifted"`. Model: `gpt-5-mini`.

Status: **200**. Response (trimmed, single round-trip):

```json
{
  "input": "2 cups all-purpose flour, sifted",
  "confidence": { "average": 1.0, "comment": 1.0, "name": null, "unit": 1.0, "quantity": 1.0, "food": 1.0 },
  "ingredient": {
    "quantity": 2.0,
    "unit":  { "name": "cups", "abbreviation": "" },
    "food":  { "name": "all-purpose flour" },
    "note":  "sifted",
    "display": "2 cups all-purpose flour sifted",
    "originalText": "2 cups all-purpose flour, sifted",
    "referenceId": "39b2b57d-35d5-4ec6-b784-717a8b277cee"
  }
}
```

The `confidence: 1.0` average is the OpenAI structured-output path returning a fully-validated `ParsedIngredient`. Step 2.2c will re-run this exact row against the same input and assert the response shape (status code + JSON keys) is unchanged. Free-text values (e.g. abbreviation hints) may differ across providers behind the LiteLLM gateway; that's expected.

## Why this file is the regression net for Part 2

- 2.2c (post-LiteLLM smoke): re-runs each row above; same status codes, same JSON shape. A 5xx or structurally different body is a stop-and-diagnose signal.
- 2.3 (fallback + rate-limit experiments): triggers the same routes again, this time with intentional sabotage (primary down, primary over rate limit) — comparing against this baseline tells us whether LiteLLM's routing did the right thing.
- 2.4 (Instructor / anti-corruption layer): re-runs each row again; status codes stay; body shape pinned by the LLM module's typed-Pydantic boundary; provoke one `pydantic.ValidationError` to confirm the retry loop fires.

## Out-of-band notes

- Boundary today: `mealie/services/openai/openai.py:10-12` is the only file in `mealie/` that imports the OpenAI SDK (verified via `grep -rln "import openai\|from openai" mealie/`). Step 2.2 takes this single boundary as ground truth — the existing module stays as the gateway's client; only `base_url` and credentials change in 2.2c.
- The cookbook `query_filter_string` validator (the top layering smell) is unrelated to LLM behaviour — it parses locally and never hits the network. Confirmed in step 1.6b's `test_query_filter_snapshot.py`.

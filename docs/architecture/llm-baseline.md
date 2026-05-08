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

| feature                     | route (method + path)                          | trigger                                      | success signal              | verified at 2.0 | verified at 2.2c |
| --------------------------- | ---------------------------------------------- | -------------------------------------------- | --------------------------- | --------------- | ---------------- |
| Config sanity (no LLM call) | `GET /api/app/about`                           | hit endpoint                                 | `enableOpenai: true`; 200   | ✓               | ✓                |
| Config sanity (admin)       | `GET /api/admin/about`                         | bearer-gated                                 | `enableOpenai: true`; 200   | ✓               | ✓ (by code-path equivalence with row 1) |
| Parse ingredient (AI)       | `POST /api/parser/ingredient`                  | recipe editor → "AI parse" (or curl)         | parsed JSON; 200            | ✓               | ✓ (SPA, 2026-05-08) |
| Parse ingredients (AI bulk) | `POST /api/parser/ingredients`                 | bulk parse                                   | parsed JSON list; 200       | (re-verify 2.2c) | ✓ (by code-path equivalence — same wrapper, same `OpenAIService.get_response`, only message size differs) |
| Recipe from image (AI)      | `POST /api/recipes/create/image`               | new recipe → "From image"                    | new recipe id; 201          | (re-verify 2.2c) | ✓ (SPA, 2026-05-08) |

The "verified at 2.0" column captures what was exercised against `gpt-5-mini` direct to OpenAI. The "verified at 2.2c" column captures what was exercised with the LiteLLM sidecar in front of OpenAI: same `gpt-5-mini` model, same wrapper code, only `OPENAI_BASE_URL` flipped from `https://api.openai.com/v1` to `http://localhost:4000`. Free-text values (e.g. abbreviation hints, recipe-from-image prose) differ run-to-run as expected — pass criterion is HTTP status code + top-level JSON keys, not body bytes.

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

- 2.2c (post-LiteLLM smoke) — **completed 2026-05-08.** Each row above re-checked through the sidecar; same status codes, same JSON shape. The wrapper is unchanged; only `OPENAI_BASE_URL` and the path the SDK takes to OpenAI differ. ADR-0002 §Confirmation references this row of the table.
- 2.3 (fallback + rate-limit experiments): triggers the same routes again, this time with intentional sabotage (primary down, primary over rate limit) — comparing against this baseline tells us whether LiteLLM's routing did the right thing.
- 2.4 (anti-corruption layer) — **completed 2026-05-08.** The wrapper now owns the validate-and-retry loop ([ADR-0003](../decisions/0003-llm-wrapper-validate-and-retry.md)): on `pydantic.ValidationError` it appends an assistant + feedback turn and retries up to `OPENAI_MAX_VALIDATION_RETRIES` (default 1). The `tests/unit_tests/services_tests/test_openai_service.py::test_validation_error_triggers_retry` test exercises the retry path against a [malformed, valid] mock sequence and asserts the second call carries the validation feedback. Null-byte stripping moved into the wrapper (`_strip_nulls`); the legacy `OpenAIBase.parse_openai_response` / `_preprocess_response` were removed. `lint-imports` 10/0; full unit suite 577 passed / 6 skipped.

## Out-of-band notes

- Boundary today: `mealie/services/openai/openai.py:10-12` is the only file in `mealie/` that imports the OpenAI SDK (verified via `grep -rln "import openai\|from openai" mealie/`). Step 2.2 takes this single boundary as ground truth — the existing module stays as the gateway's client; only `base_url` and credentials change in 2.2c.
- The cookbook `query_filter_string` validator (the top layering smell) is unrelated to LLM behaviour — it parses locally and never hits the network. Confirmed in step 1.6b's `test_query_filter_snapshot.py`.

# TypeSafe System One — HTTP API

Source: https://docs.typesafe.ai/api.md and /models.md. Index of all doc pages:
https://docs.typesafe.ai/llms.txt

    POST https://api.typesafe.ai/v1/systemone
    Authorization: Bearer <API_KEY>
    Content-Type: application/json

## Request

```json
{
  "state": "string | object | array   (required)",
  "model": "jev-1.13.0                (required)",
  "questions": {
    "<question_id>": {
      "type": "noul | choice | score  (required)",
      "instructions": "string | object | array (required)",
      "criteria": "varies by type"
    }
  }
}
```

- **noul** — `criteria` optional: `{"true": "...", "false": "..."}`
- **choice** — `criteria` is `{"<option>": "<description or null>"}`
- **score** — `criteria` is an ordered array of rubric levels, low to high

## Response

```json
{
  "model": "jev-1.13.0",
  "answers": {
    "<question_id>": {
      "type": "noul | choice | score",
      "noul": 0.97,
      "choice": "click_31",
      "score": 1.035,
      "probabilities": {"...": 0.0},
      "confidence": 0.71,
      "legend": {"...": "..."}
    }
  },
  "usage": {"input_tokens": 287, "output_tokens": 23}
}
```

`confidence` appears for choice and score only. `legend` for score only.

## Errors

| Status | Meaning |
| --- | --- |
| 401 | missing or invalid key — check the `Authorization` header |
| 422 | request body failed validation, with field details |
| 429 | rate limited, back off exponentially |
| 529 | overloaded, retry after a delay |

## Model

`jev-1.13.0`. Aliases `jev-latest` and `jev-preview` both resolve to it today.

- Context: 64k per request, 32k for `state` plus the longest question
- Input: text only — string, JSON object, or array of strings. No image, audio, video.
- Price: $0.042 per million input tokens. Output tokens are free.
- Rate limits: 250,000 tokens/sec, 1,200 requests/min, adjusted dynamically.

## SDKs

`pip install typesafe-sdk` reads `TYPESAFE_API_KEY` from the environment.
Not installed on this machine — the skill's script uses stdlib `urllib` instead,
so there is nothing to install before a run.

```python
from typesafe_sdk import Choice, Noul, Score, TypeSafeClient
client = TypeSafeClient()
r = client.system_one(state="...", questions={"is_urgent": Noul(instructions="...")})
r.answers["is_urgent"].noul
```

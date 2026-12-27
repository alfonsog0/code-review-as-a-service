import json, time
import os
from typing import Dict, Optional, Any
from openai import OpenAI

_OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
_client: Optional[OpenAI] = None

def _client_singleton() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _client

SYSTEM_PROMPT = (
    "You are a senior code reviewer. Return ONLY a compact JSON object that conforms to the schema: "
    "{summary: string, suggestions: string[], findings: object[], rating: int}. "
    "findings may include objects like {type: 'bug'|'style'|'security'|'perf'|'doc', detail: string, line?: number}. "
    "Rate from 0-10 where 10 is production-ready. Be concise but actionable."
)

USER_TEMPLATE = (
    "Language: {language}\n\n"
    "Optional lines metadata: {lines}\n\n"
    "Code snippet (between <code> tags):\n<code>\n{code}\n</code>\n"
)

# def review_code(language: str, code: str, lines: Optional[str]) -> Dict:
#     """
#     Call OpenAI to review code and return a dict matching ReviewPayload.
#     """
#     user_msg = USER_TEMPLATE.format(language=language, code=code, lines=lines or "(none)")
#     client = _client_singleton()
#     resp = client.chat.completions.create(
#         model=_OPENAI_MODEL,
#         temperature=0.2,
#         response_format={"type": "json_object"},
#         messages=[
#             {"role": "system", "content": SYSTEM_PROMPT},
#             {"role": "user", "content": user_msg},
#         ],
#     )
#     text = resp.choices[0].message.content or "{}"
#     try:
#         data = json.loads(text)
#     except json.JSONDecodeError:
#         data = {
#             "summary": text[:2000],
#             "suggestions": [],
#             "findings": [],
#             "rating": 5,
#         }
#     data.setdefault("summary", "")
#     data.setdefault("suggestions", [])
#     data.setdefault("findings", [])
#     data.setdefault("rating", 5)
#     return data

def _empty_review(summary: str = "") -> Dict[str, Any]:
    # keep only fields your Pydantic schema expects
    return {"summary": summary, "suggestions": [], "findings": [], "rating": 5}

def _coerce_review(data: Dict[str, Any], fallback_text: str) -> Dict[str, Any]:
    """Ensure required keys exist and have the right types; fall back to text."""
    out = _empty_review()
    if not isinstance(data, dict):
        return _empty_review(summary=fallback_text[:2000])

    # summary
    summary = data.get("summary")
    out["summary"] = summary if isinstance(summary, str) else fallback_text[:2000]

    # suggestions
    suggestions = data.get("suggestions", [])
    if not isinstance(suggestions, list):
        suggestions = []
    # keep only strings
    out["suggestions"] = [s for s in suggestions if isinstance(s, str)]

    # findings
    findings = data.get("findings", [])
    if not isinstance(findings, list):
        findings = []
    # allow dict findings, but drop invalids
    out["findings"] = [f for f in findings if isinstance(f, dict)]

    # rating
    rating = data.get("rating", 5)
    try:
        rating_int = int(rating)
        out["rating"] = max(1, min(5, rating_int))
    except Exception:
        out["rating"] = 5

    return out

def _parse_llm_json(text: str) -> Dict[str, Any]:
    """Best-effort JSON parse with common cleanup tricks."""
    if not text or not text.strip():
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to salvage a JSON object if the model wrapped it in prose
        start = text.find("{")
        end = text.rfind("}")
        if 0 <= start < end:
            try:
                return json.loads(text[start : end + 1])
            except Exception:
                pass
    return {}

def _call_openai_with_retries(client, *, messages, model, temperature=0.2, max_retries=2, timeout=20):
    """Retry on transient errors; return None on hard failure."""
    # if your SDK supports per-call timeout, prefer client.with_options(timeout=timeout)
    last_err = None
    for attempt in range(max_retries + 1):
        try:
            return client.chat.completions.create(
                model=model,
                temperature=temperature,
                response_format={"type": "json_object"},
                messages=messages,
            )
        except Exception as e:
            last_err = e
            # simple exponential backoff: 0.5s, 1s, 2s ...
            sleep_s = 0.5 * (2 ** attempt)
            time.sleep(sleep_s)
    # You could log last_err here if you have logging
    return None
# --- end helpers ---


def review_code(language: str, code: str, lines: str | None) -> Dict[str, Any]:
    """
    Call OpenAI to review code and return a dict matching ReviewPayload.
    Robust to: transport errors, empty choices, non-JSON, partial JSON.
    """
    user_msg = USER_TEMPLATE.format(language=language, code=code, lines=lines or "(none)")
    client = _client_singleton()

    # 1) Try the LLM with retries
    resp = _call_openai_with_retries(
        client,
        messages=[{"role": "system", "content": SYSTEM_PROMPT},
                  {"role": "user", "content": user_msg}],
        model=_OPENAI_MODEL,
        temperature=0.2,
        max_retries=2,
        timeout=20,
    )

    # 2) If the API call itself failed hard, return a minimal but valid payload
    if resp is None:
        return _empty_review(
            summary="The automated reviewer was temporarily unavailable. Returned a safe fallback."
        )

    # 3) Validate structure and extract text safely
    try:
        choices = getattr(resp, "choices", None) or []
        msg = choices[0].message if choices else None
        text = (getattr(msg, "content", None) or "").strip()
    except Exception:
        text = ""

    # 4) Parse JSON (best-effort), coerce to schema, with graceful fallback
    data = _parse_llm_json(text)
    return _coerce_review(data, fallback_text=text or "No content returned by the model.")
# # ==> validation 422, LLM 502, fallback behavior (rating=5), and large payload handling.

# def test_post_snippet_missing_required_field_returns_422(client):
#     # Missing 'language'
#     payload = {"code": "print('hi')\n", "lines": "1-2"}
#     res = client.post("/snippets", json=payload)
#     assert res.status_code == 422
#     body = res.json()
#     assert "detail" in body

# def test_post_snippet_llm_raises_returns_502(monkeypatch, client):
#     import app.llm as llm

#     def _boom(*_args, **_kwargs):
#         raise RuntimeError("fake-llm-outage")

#     monkeypatch.setattr(llm, "review_code", _boom)

#     payload = {"language": "python", "code": "x=1\n", "lines": None}
#     res = client.post("/snippets", json=payload)
#     assert res.status_code == 502
#     assert "LLM error" in res.json()["detail"]

# def test_post_snippet_llm_non_json_fallback(monkeypatch, client):
#     # Force llm.review_code to return a plain string -> llm.review_code wrapper must parse/fallback
#     # We'll monkeypatch at a lower level (unit tests cover this fully); here we patch at the public call.
#     import app.llm as llm
#     def _non_json(_language, _code, _lines):
#         # In llm.review_code this would be a string returned by the provider.
#         # Our llm.review_code already does a try/except JSON load + fallback.
#         # So imitate the post-parse dict you'd expect after fallback:
#         return {
#             "summary": "Non-JSON fallback summary",
#             "suggestions": [],
#             "findings": [],
#             "rating": 5,
#         }
#     monkeypatch.setattr(llm, "review_code", _non_json)

#     payload = {"language": "python", "code": "print('hi')\n", "lines": None}
#     res = client.post("/snippets", json=payload)
#     assert res.status_code == 201
#     body = res.json()
#     assert body["review"]["summary"] == "Non-JSON fallback summary"
#     assert body["review"]["rating"] == 5

# def test_post_snippet_large_payload_ok(client):
#     big_code = "def f():\n    pass\n" * 5000  # ~ large request body
#     payload = {"language": "python", "code": big_code, "lines": None}
#     res = client.post("/snippets", json=payload)
#     assert res.status_code == 201
#     body = res.json()
#     assert "id" in body and "review" in body

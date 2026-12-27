# """
# We'll fully stub the OpenAI client so we can force a non-JSON response and ensure 
# your fallback code sets sensible defaults.
# """
# import types
# import app.llm as llm

# class _Msg:
#     def __init__(self, content):
#         self.content = content

# class _Choice:
#     def __init__(self, content):
#         self.message = _Msg(content)

# class _Resp:
#     def __init__(self, content):
#         self.choices = [_Choice(content)]

# class _FakeCompletions:
#     def create(self, **_kwargs):
#         # Return a non-JSON payload to trigger fallback in llm.review_code
#         return _Resp("this is not json")

# class _FakeClient:
#     def __init__(self):
#         self.chat = types.SimpleNamespace(completions=_FakeCompletions())

# def test_llm_review_code_fallback(monkeypatch):
#     monkeypatch.setattr(llm, "_client_singleton", lambda: _FakeClient())
#     data = llm.review_code("python", "print('hi')", None)
#     assert isinstance(data, dict)
#     assert "summary" in data
#     assert data.get("rating") == 5
#     assert isinstance(data.get("suggestions"), list)
#     assert isinstance(data.get("findings"), list)

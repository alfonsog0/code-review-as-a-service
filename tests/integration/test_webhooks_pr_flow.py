# import hashlib
# import hmac
# import json
# import os

# def _sign(secret: str, body: bytes) -> str:
#     return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()

# def _payload_pr_opened():
#     return {
#         "action": "opened",
#         "repository": {"full_name": "acme/demo"},
#         "pull_request": {
#             "number": 42,
#             "head": {"sha": "cafebabe", "ref": "feature/refactor"},
#         },
#     }

# def test_pr_flow_happy_path(client, monkeypatch):
#     # secrets
#     monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", "whsec-test")
#     monkeypatch.setenv("GITHUB_TOKEN", "ghp_dummy")

#     # Stub GitHubClient methods
#     import app.github as github

#     posted = {}
#     def fake_get_pr_files(_o, _r, _n):
#         return [
#             {"filename": "app/llm.py", "patch": "diff --git ...\n+def foo():\n+    pass\n"},
#             {"filename": "README.md", "patch": "- old\n+ new\n"},
#             {"filename": "binary.dat"}  # no patch -> will be skipped
#         ]

#     def fake_get_file_content(_o, _r, _ref, path):
#         return "print('real file content fallback')"  # used if patch missing

#     def fake_post_pr_review(_o, _r, pr_number, body):
#         posted["pr"] = pr_number
#         posted["body"] = body
#         return {"id": 1}

#     class FakeGH(github.GitHubClient):
#         def __init__(self, *a, **kw):
#             pass
#         def get_pr_files(self, o, r, n): return fake_get_pr_files(o, r, n)
#         def get_file_content(self, o, r, ref, path): return fake_get_file_content(o, r, ref, path)
#         def post_pr_review(self, o, r, n, body): return fake_post_pr_review(o, r, n, body)

#     monkeypatch.setattr(github, "GitHubClient", FakeGH)

#     # Stub LLM
#     import app.llm as llm
#     def fake_review(language, code, lines):
#         return {
#             "summary": f"Lang={language}; Lines={lines}",
#             "suggestions": ["Improve naming", "Add tests"],
#             "findings": [{"type": "style", "detail": "nit"}],
#             "rating": 7,
#         }
#     monkeypatch.setattr(llm, "review_code", fake_review)

#     body = json.dumps(_payload_pr_opened()).encode("utf-8")
#     sig = _sign("whsec-test", body)

#     res = client.post(
#         "/webhooks/github",
#         headers={
#             "X-GitHub-Event": "pull_request",
#             "X-Hub-Signature-256": sig,
#             "Content-Type": "application/json",
#         },
#         data=body,
#     )

#     assert res.status_code == 200, res.text
#     js = res.json()
#     assert js["status"] == "ok"
#     assert js["reviewed_files"] >= 2
#     assert posted["pr"] == 42
#     assert "Automated review for PR #42" in posted["body"]
#     assert "**app/llm.py**" in posted["body"]
#     assert "Rating: 7" in posted["body"]

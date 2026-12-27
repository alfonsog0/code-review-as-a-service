# import hashlib
# import hmac
# import json
# import os

# def _sign(secret: str, body: bytes) -> str:
#     return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()

# def _sample_pr_payload():
#     return {
#         "action": "opened",
#         "repository": {"full_name": "acme/demo"},
#         "pull_request": {
#             "number": 7,
#             "head": {"sha": "abc123", "ref": "feature-branch"},
#         },
#     }

# def test_webhook_rejects_bad_signature(client, monkeypatch):
#     # Ensure webhook secret set for test
#     monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", "whsec-test")
#     body = json.dumps(_sample_pr_payload()).encode("utf-8")

#     res = client.post(
#         "/webhooks/github",
#         headers={
#             "X-GitHub-Event": "pull_request",
#             "X-Hub-Signature-256": "sha256=deadbeef",  # wrong
#             "Content-Type": "application/json",
#         },
#         data=body,
#     )
#     assert res.status_code == 401

# def test_webhook_accepts_good_signature_but_ignores_non_pr(client, monkeypatch):
#     monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", "whsec-test")
#     body = json.dumps({"zen": "Keep it logically awesome."}).encode("utf-8")
#     sig = _sign("whsec-test", body)

#     res = client.post(
#         "/webhooks/github",
#         headers={
#             "X-GitHub-Event": "ping",
#             "X-Hub-Signature-256": sig,
#             "Content-Type": "application/json",
#         },
#         data=body,
#     )
#     assert res.status_code == 200
#     assert res.json()["status"] == "ignored"

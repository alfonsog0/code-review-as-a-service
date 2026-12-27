# app/webhooks.py
import hashlib
import hmac
import json
import os
from typing import Optional, Tuple

from fastapi import APIRouter, Header, HTTPException, Request
from app.github import GitHubClient
import app.llm as llm

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

def _verify_signature(secret: str, body: bytes, sent_sig_256: Optional[str]) -> None:
    # GitHub sends: X-Hub-Signature-256: sha256=<hexdigest>
    if not sent_sig_256 or not sent_sig_256.startswith("sha256="):
        raise HTTPException(status_code=401, detail="Missing/invalid signature header")

    expected = "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    # Use hmac.compare_digest to avoid timing attacks
    if not hmac.compare_digest(expected, sent_sig_256):
        raise HTTPException(status_code=401, detail="Signature mismatch")

def _parse_repo_full_name(full: str) -> Tuple[str, str]:
    # "owner/repo" -> ("owner", "repo")
    parts = full.split("/")
    if len(parts) != 2:
        raise HTTPException(status_code=400, detail="Invalid repository full_name")
    return parts[0], parts[1]

def _lang_from_filename(name: str) -> str:
    # trivial mapping
    if name.endswith((".py",)):
        return "python"
    if name.endswith((".js", ".ts")):
        return "javascript"
    if name.endswith((".go",)):
        return "go"
    if name.endswith((".cpp", ".cc", ".hpp", ".h")):
        return "cpp"
    if name.endswith((".java",)):
        return "java"
    if name.endswith((".rs",)):
        return "rust"
    return "unknown"

@router.post("/github")
async def github_webhook(
    request: Request,
    x_github_event: str = Header(default=""),
    x_hub_signature_256: Optional[str] = Header(default=None),
):
    raw = await request.body()

    secret = os.getenv("GITHUB_WEBHOOK_SECRET", "")
    if not secret:
        raise HTTPException(status_code=500, detail="Server misconfigured: missing GITHUB_WEBHOOK_SECRET")

    # Verify signature for all events
    _verify_signature(secret, raw, x_hub_signature_256)

    try:
        payload = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    if x_github_event != "pull_request":
        # Acknowledge other events without action
        return {"status": "ignored", "event": x_github_event}

    action = payload.get("action", "")
    if action not in {"opened", "reopened", "synchronize"}:
        return {"status": "ignored", "event": x_github_event, "action": action}

    repo_info = payload.get("repository", {}) or {}
    full_name = repo_info.get("full_name", "")
    owner, repo = _parse_repo_full_name(full_name)

    pr = payload.get("pull_request", {}) or {}
    number = pr.get("number")
    if not isinstance(number, int):
        raise HTTPException(status_code=400, detail="Missing PR number")

    # We'll review the current head ref of the PR
    head = pr.get("head", {}) or {}
    head_sha = head.get("sha", "")
    head_ref = head.get("ref", "")

    gh = GitHubClient()

    # 1) list changed files
    files = gh.get_pr_files(owner, repo, number)

    # 2) For MVP, choose approach:
    #    - if patch is present, use patch (contextual diff)
    #    - otherwise fetch full file contents at head
    reviews = []
    for f in files:
        filename = f.get("filename", "")
        patch = f.get("patch")  # might be None for binary/large files
        lang = _lang_from_filename(filename)

        code_to_review = patch
        if not code_to_review:
            try:
                code_to_review = gh.get_file_content(owner, repo, head_sha, filename)
            except Exception:
                code_to_review = None

        if not code_to_review:
            continue  # skip unreviewable/binary

        review = llm.review_code(lang, code_to_review, f"PR {number} :: {filename}")
        # Keep it compact per file
        one = f"**{filename}**\n- Rating: {review.get('rating', '?')}\n- Summary: {review.get('summary','').strip()[:400]}"
        if review.get("suggestions"):
            sugg = "\n".join([f"  • {s}" for s in review["suggestions"][:5]])
            one += f"\n- Suggestions:\n{sugg}"
        reviews.append(one)

    if not reviews:
        body = "Automated review: no text changes to analyze or files were binary."
    else:
        header = f"Automated review for PR #{number} ({len(reviews)} file(s))"
        body = header + "\n\n" + "\n\n".join(reviews)

    gh.post_pr_review(owner, repo, number, body=body)
    return {"status": "ok", "reviewed_files": len(reviews)}

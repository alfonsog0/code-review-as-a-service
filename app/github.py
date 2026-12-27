 # app/github.py
import base64
import os
from typing import List, Dict, Optional
import httpx

_GH_API = "https://api.github.com"

class GitHubClient:
    def __init__(self, token: Optional[str] = None):
        # make the client able to talk to github securely
        self.token = token or os.getenv("GITHUB_TOKEN", "")
        if not self.token:
            raise RuntimeError("GITHUB_TOKEN not set")
        self._client = httpx.Client(
            base_url=_GH_API,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
            },
            timeout=30.0,
        )

    def get_pr_files(self, owner: str, repo: str, pr_number: int) -> List[Dict]:
        # https://docs.github.com/en/rest/pulls/pulls#list-pull-requests-files
        files: List[Dict] = []
        page = 1
        while True:
            r = self._client.get(f"/repos/{owner}/{repo}/pulls/{pr_number}/files", params={"per_page": 100, "page": page})
            r.raise_for_status()
            chunk = r.json()
            files.extend(chunk)
            if len(chunk) < 100:
                break
            page += 1
        return files

    def get_file_content(self, owner: str, repo: str, ref: str, path: str) -> str:
        # https://docs.github.com/en/rest/repos/contents#get-repository-content
        r = self._client.get(f"/repos/{owner}/{repo}/contents/{path}", params={"ref": ref})
        r.raise_for_status()
        data = r.json()
        if data.get("encoding") == "base64" and "content" in data:
            return base64.b64decode(data["content"]).decode("utf-8", errors="replace")
        # Fallback: some endpoints return raw
        return data if isinstance(data, str) else ""

    def post_pr_review(self, owner: str, repo: str, pr_number: int, body: str):
        # https://docs.github.com/en/rest/pulls/reviews#create-a-review-for-a-pull-request
        # event could be "COMMENT" (general) or we can add per-file comments with another endpoint
        payload = {"body": body, "event": "COMMENT"}
        r = self._client.post(f"/repos/{owner}/{repo}/pulls/{pr_number}/reviews", json=payload)
        r.raise_for_status()
        return r.json()

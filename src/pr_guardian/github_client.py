"""GitHub REST API client for reading Pull Requests and posting reviews."""

from __future__ import annotations

from typing import Any, Self

import httpx

from pr_guardian.config import DEFAULT_IGNORE_PATTERNS, DEFAULT_MAX_DIFF_CHARS, DEFAULT_MAX_FILES
from pr_guardian.diff_parser import build_file_diffs_from_github
from pr_guardian.formatter import format_inline_comment
from pr_guardian.models import InlineComment, PRContext
from pr_guardian.rules import RULES_FILENAMES, RepoRules, parse_rules_yaml

GITHUB_API_BASE = "https://api.github.com"


class GitHubClient:
    """Minimal, reliable GitHub REST API client for PR Guardian."""

    def __init__(self, token: str, *, base_url: str = GITHUB_API_BASE, timeout: float = 30.0) -> None:
        if not token:
            raise ValueError("GITHUB_TOKEN is required to interact with the GitHub API.")
        self._client = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "pr-guardian/0.1.0",
            },
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def get_repo_rules(self, repository: str, *, ref: str | None = None) -> RepoRules | None:
        """Auto-detect and fetch `.pr-guardian.yml` from the repository root via GitHub API."""
        params = {"ref": ref} if ref else None
        for filename in RULES_FILENAMES:
            resp = self._client.get(
                f"/repos/{repository}/contents/{filename}",
                params=params,
                headers={"Accept": "application/vnd.github.raw+json"},
            )
            if resp.status_code == 404:
                continue
            resp.raise_for_status()
            return parse_rules_yaml(resp.text, source=filename)
        return None

    def get_pr_context(
        self,
        repository: str,
        pr_number: int,
        *,
        ignore_patterns: tuple[str, ...] = DEFAULT_IGNORE_PATTERNS,
        max_diff_chars: int = DEFAULT_MAX_DIFF_CHARS,
        max_files: int = DEFAULT_MAX_FILES,
    ) -> PRContext:
        """Fetch PR metadata and paginated changed files from GitHub."""
        pr_resp = self._client.get(f"/repos/{repository}/pulls/{pr_number}")
        pr_resp.raise_for_status()
        pr_data = pr_resp.json()

        all_files: list[dict[str, Any]] = []
        page = 1
        while True:
            files_resp = self._client.get(
                f"/repos/{repository}/pulls/{pr_number}/files",
                params={"per_page": 100, "page": page},
            )
            files_resp.raise_for_status()
            batch = files_resp.json()
            if not batch:
                break
            all_files.extend(batch)
            if len(batch) < 100:
                break
            page += 1

        files, skipped = build_file_diffs_from_github(
            all_files,
            ignore_patterns=ignore_patterns,
            max_diff_chars=max_diff_chars,
            max_files=max_files,
        )

        return PRContext(
            title=str(pr_data.get("title") or f"PR #{pr_number}"),
            description=str(pr_data.get("body") or ""),
            files=files,
            skipped_files=skipped,
            head_sha=(pr_data.get("head") or {}).get("sha"),
            pr_number=pr_number,
            repository=repository,
        )

    def post_review(
        self,
        repository: str,
        pr_number: int,
        *,
        body: str,
        inline_comments: list[InlineComment],
        event: str = "COMMENT",
        commit_id: str | None = None,
    ) -> dict[str, Any]:
        """Publish a Pull Request review with optional inline comments."""
        payload: dict[str, Any] = {
            "body": body,
            "event": event,
            "comments": [
                {
                    "path": c.file,
                    "line": c.line,
                    "side": "RIGHT",
                    "body": format_inline_comment(c),
                }
                for c in inline_comments
            ],
        }
        if commit_id:
            payload["commit_id"] = commit_id

        resp = self._client.post(f"/repos/{repository}/pulls/{pr_number}/reviews", json=payload)
        resp.raise_for_status()
        return resp.json()

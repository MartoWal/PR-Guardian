"""Configuration management for PR Guardian."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

DEFAULT_MODEL = "gemini-4-hydrogen"
DEFAULT_MAX_DIFF_CHARS = 60_000
DEFAULT_MAX_FILES = 30
DEFAULT_LANGUAGE = "es"

DEFAULT_IGNORE_PATTERNS: tuple[str, ...] = (
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "uv.lock",
    "Cargo.lock",
    "go.sum",
    "composer.lock",
    "*.min.js",
    "*.min.css",
    "*.map",
    "*.svg",
    "*.png",
    "*.jpg",
    "*.jpeg",
    "*.gif",
    "*.ico",
    "*.webp",
    "*.pdf",
    "*.woff",
    "*.woff2",
    "*.ttf",
    "*.eot",
    "dist/*",
    "build/*",
    "node_modules/*",
    ".venv/*",
)


@dataclass(frozen=True)
class Settings:
    """Runtime settings for PR Guardian."""

    gemini_api_key: str
    model: str = DEFAULT_MODEL
    language: str = DEFAULT_LANGUAGE
    max_diff_chars: int = DEFAULT_MAX_DIFF_CHARS
    max_files: int = DEFAULT_MAX_FILES
    ignore_patterns: tuple[str, ...] = field(default_factory=lambda: DEFAULT_IGNORE_PATTERNS)
    github_token: str | None = None
    github_repository: str | None = None
    pr_number: int | None = None
    post_request_changes: bool = False

    @classmethod
    def from_env(
        cls,
        *,
        model: str | None = None,
        language: str | None = None,
        max_diff_chars: int | None = None,
        github_repository: str | None = None,
        pr_number: int | None = None,
        post_request_changes: bool | None = None,
    ) -> Settings:
        """Build Settings from environment variables with optional CLI overrides."""
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("INPUT_GEMINI_API_KEY") or ""
        resolved_model = (
            model
            or os.getenv("PR_GUARDIAN_MODEL")
            or os.getenv("INPUT_MODEL")
            or DEFAULT_MODEL
        )
        resolved_lang = (
            language
            or os.getenv("PR_GUARDIAN_LANGUAGE")
            or os.getenv("INPUT_LANGUAGE")
            or DEFAULT_LANGUAGE
        )
        raw_max_chars = (
            str(max_diff_chars)
            if max_diff_chars is not None
            else (os.getenv("PR_GUARDIAN_MAX_DIFF_CHARS") or os.getenv("INPUT_MAX_DIFF_CHARS"))
        )
        resolved_max_chars = int(raw_max_chars) if raw_max_chars else DEFAULT_MAX_DIFF_CHARS

        raw_extra_ignores = os.getenv("PR_GUARDIAN_IGNORE_PATTERNS") or os.getenv(
            "INPUT_IGNORE_PATTERNS"
        )
        ignore_patterns = list(DEFAULT_IGNORE_PATTERNS)
        if raw_extra_ignores:
            extra = [p.strip() for p in raw_extra_ignores.split(",") if p.strip()]
            ignore_patterns.extend(extra)

        token = os.getenv("GITHUB_TOKEN") or os.getenv("INPUT_GITHUB_TOKEN")
        repo = github_repository or os.getenv("GITHUB_REPOSITORY")

        raw_pr = (
            str(pr_number)
            if pr_number is not None
            else (os.getenv("PR_NUMBER") or os.getenv("INPUT_PR_NUMBER"))
        )
        resolved_pr = int(raw_pr) if raw_pr else None

        if post_request_changes is not None:
            resolved_req_changes = post_request_changes
        else:
            raw_flag = (
                os.getenv("PR_GUARDIAN_REQUEST_CHANGES")
                or os.getenv("INPUT_REQUEST_CHANGES")
                or "false"
            )
            resolved_req_changes = raw_flag.strip().lower() in {"1", "true", "yes"}

        return cls(
            gemini_api_key=api_key,
            model=resolved_model,
            language=resolved_lang,
            max_diff_chars=resolved_max_chars,
            ignore_patterns=tuple(ignore_patterns),
            github_token=token,
            github_repository=repo,
            pr_number=resolved_pr,
            post_request_changes=resolved_req_changes,
        )

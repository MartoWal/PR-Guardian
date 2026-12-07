"""Unit tests for GeminiPRReviewer and CLI helpers."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from pr_guardian.cli import _infer_pr_number_from_event, _resolve_github_event
from pr_guardian.config import Settings
from pr_guardian.models import FileDiff, PRContext, PRReviewResult
from pr_guardian.reviewer import GeminiPRReviewer


def test_reviewer_returns_empty_review_when_no_files() -> None:
    fake_client = MagicMock()
    settings = Settings(gemini_api_key="test-key", language="es")
    reviewer = GeminiPRReviewer(settings, client=fake_client)

    result = reviewer.review(PRContext(title="Docs only", description="", files=[]))

    assert result.risk_level == "low"
    assert result.verdict == "approve"
    fake_client.interactions.create.assert_not_called()


def test_reviewer_calls_interactions_api_with_structured_schema() -> None:
    expected = PRReviewResult(
        plain_language_summary="Refactor menor en utilidades.",
        key_changes=["Simplifica función helper"],
        risk_level="low",
        verdict="approve",
        merge_recommendation="Seguro para hacer merge.",
        security_and_bug_highlights=[],
        inline_comments=[],
    )

    fake_client = MagicMock()
    fake_client.interactions.create.return_value = SimpleNamespace(
        output_text=expected.model_dump_json()
    )

    settings = Settings(gemini_api_key="test-key", model="gemini-4-hydrogen", language="es")
    reviewer = GeminiPRReviewer(settings, client=fake_client)

    pr_context = PRContext(
        title="Refactor helpers",
        description="Cleanup",
        files=[
            FileDiff(
                path="src/utils.py",
                annotated_patch="@@ -1,2 +1,2 @@\n[DEL] -x = 1\n[L1] +x = 2",
                valid_lines={1},
                additions=1,
                deletions=1,
            )
        ],
    )

    result = reviewer.review(pr_context)

    assert result == expected
    fake_client.interactions.create.assert_called_once()
    kwargs = fake_client.interactions.create.call_args.kwargs
    assert kwargs["model"] == "gemini-4-hydrogen"
    assert kwargs["store"] is False
    assert kwargs["response_format"]["type"] == "text"
    assert kwargs["response_format"]["mime_type"] == "application/json"
    assert "schema" in kwargs["response_format"]


def test_resolve_github_event_respects_opt_in_flag() -> None:
    assert _resolve_github_event("request_changes", allow_request_changes=False) == "COMMENT"
    assert _resolve_github_event("request_changes", allow_request_changes=True) == "REQUEST_CHANGES"
    assert _resolve_github_event("approve", allow_request_changes=True) == "COMMENT"


def test_infer_pr_number_from_event_file(tmp_path: Path, monkeypatch) -> None:
    event_file = tmp_path / "event.json"
    event_file.write_text(json.dumps({"pull_request": {"number": 42}}), encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event_file))

    assert _infer_pr_number_from_event() == 42

"""Unit tests for per-repository `.pr-guardian.yml` rules."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from pr_guardian.config import Settings
from pr_guardian.formatter import format_review_summary
from pr_guardian.models import FileDiff, PRContext, PRReviewResult
from pr_guardian.reviewer import GeminiPRReviewer
from pr_guardian.rules import (
    RepoRules,
    format_rules_for_prompt,
    load_local_rules,
    parse_rules_yaml,
)


def test_parse_rules_yaml_valid_config() -> None:
    raw = """
language: es
tone: non_technical
project_context: "Plataforma de pagos internos"
focus_areas:
  - security
  - bugs
custom_rules:
  - "Explicar impacto en el negocio"
  - "Prohibir secretos hardcodeados"
ignore_patterns:
  - "docs/*"
"""
    rules = parse_rules_yaml(raw)

    assert rules.language == "es"
    assert rules.tone == "non_technical"
    assert rules.focus_areas == ["security", "bugs"]
    assert len(rules.custom_rules) == 2
    assert rules.ignore_patterns == ["docs/*"]
    assert rules.source == ".pr-guardian.yml"


def test_parse_rules_yaml_rejects_invalid_tone() -> None:
    with pytest.raises(ValueError, match="Invalid configuration"):
        parse_rules_yaml("tone: pirate_mode\n")


def test_example_rules_template_is_valid() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    example_path = repo_root / ".pr-guardian.example.yml"
    rules = load_local_rules(explicit_path=str(example_path))

    assert rules is not None
    assert rules.tone == "non_technical"
    assert len(rules.custom_rules) >= 1


def test_load_local_rules_autodetects_file(tmp_path: Path) -> None:
    rules_file = tmp_path / ".pr-guardian.yml"
    rules_file.write_text("tone: mentor\ncustom_rules:\n  - 'Pedir docstrings'\n", encoding="utf-8")

    rules = load_local_rules(tmp_path)

    assert rules is not None
    assert rules.tone == "mentor"
    assert rules.custom_rules == ["Pedir docstrings"]


def test_reviewer_injects_repo_rules_into_system_instruction() -> None:
    expected = PRReviewResult(
        plain_language_summary="Cambio menor verificado.",
        key_changes=["Actualiza validación"],
        risk_level="low",
        verdict="approve",
        merge_recommendation="Seguro para merge.",
        security_and_bug_highlights=[],
        inline_comments=[],
    )
    fake_client = MagicMock()
    fake_client.interactions.create.return_value = SimpleNamespace(
        output_text=expected.model_dump_json()
    )

    rules = RepoRules(
        tone="mentor",
        project_context="Sistema escolar",
        focus_areas=["security", "testing"],
        custom_rules=["Verificar permisos de docente"],
        source=".pr-guardian.yml",
    )
    prompt_block = format_rules_for_prompt(rules)
    assert "mentor" in prompt_block
    assert "Verificar permisos de docente" in prompt_block

    settings = Settings(gemini_api_key="test-key", language="es")
    reviewer = GeminiPRReviewer(settings, client=fake_client)
    pr_context = PRContext(
        title="Update permissions",
        description="",
        files=[FileDiff(path="src/perm.py", annotated_patch="[L1] +ok = True", valid_lines={1})],
    )

    result = reviewer.review(pr_context, rules=rules)

    assert result == expected
    system_instruction = fake_client.interactions.create.call_args.kwargs["system_instruction"]
    assert "Verificar permisos de docente" in system_instruction
    assert "Sistema escolar" in system_instruction

    md = format_review_summary(result, pr_context, language="es", rules=rules)
    assert "Reglas personalizadas aplicadas desde `.pr-guardian.yml`" in md
    assert "tono: `mentor`" in md

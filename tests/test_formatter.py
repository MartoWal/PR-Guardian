"""Unit tests for Markdown formatter and inline comment partitioning."""

from pr_guardian.formatter import (
    REVIEW_MARKER,
    format_inline_comment,
    format_review_summary,
    partition_inline_comments,
)
from pr_guardian.models import FileDiff, InlineComment, PRContext, PRReviewResult


def _sample_review() -> PRReviewResult:
    return PRReviewResult(
        plain_language_summary="Se agregó un endpoint de login, pero la consulta SQL concatena texto del usuario directamente.",
        key_changes=["Agrega ruta POST /login en src/auth.py"],
        risk_level="critical",
        verdict="request_changes",
        merge_recommendation="No hacer merge todavía: corregir primero la inyección SQL en src/auth.py.",
        security_and_bug_highlights=["Posible SQL Injection en la consulta de usuario."],
        inline_comments=[
            InlineComment(
                file="src/auth.py",
                line=15,
                severity="critical",
                category="security",
                title="Inyección SQL en consulta de login",
                explanation="Concatenar el email del usuario permite ejecutar SQL arbitrario.",
                suggested_code='cursor.execute("SELECT * FROM users WHERE email = %s", (email,))',
            ),
            InlineComment(
                file="src/auth.py",
                line=999,
                severity="warning",
                category="testing",
                title="Faltan tests de autenticación",
                explanation="Agregar tests unitarios para credenciales inválidas.",
                suggested_code=None,
            ),
        ],
    )


def test_partition_inline_comments_separates_invalid_lines() -> None:
    review = _sample_review()
    pr_context = PRContext(
        title="Add login",
        description="",
        files=[FileDiff(path="src/auth.py", valid_lines={14, 15, 16})],
    )

    anchorable, fallback = partition_inline_comments(review, pr_context)

    assert len(anchorable) == 1
    assert anchorable[0].line == 15
    assert len(fallback) == 1
    assert fallback[0].line == 999


def test_format_inline_comment_includes_github_suggestion_block() -> None:
    comment = _sample_review().inline_comments[0]
    rendered = format_inline_comment(comment)

    assert "🚨 **[SECURITY · CRITICAL] Inyección SQL en consulta de login**" in rendered
    assert "```suggestion" in rendered
    assert 'cursor.execute("SELECT * FROM users WHERE email = %s", (email,))' in rendered


def test_format_review_summary_renders_sections_and_fallback() -> None:
    review = _sample_review()
    pr_context = PRContext(
        title="Add login",
        description="",
        files=[FileDiff(path="src/auth.py", valid_lines={14, 15, 16})],
        skipped_files=["package-lock.json (ignored pattern)"],
    )
    _, fallback = partition_inline_comments(review, pr_context)

    md = format_review_summary(review, pr_context, fallback_comments=fallback, language="es")

    assert REVIEW_MARKER in md
    assert "🔴 Crítico / Critical" in md
    assert "🛑 Solicitar cambios / Request Changes" in md
    assert "Resumen en lenguaje claro" in md
    assert "Observaciones adicionales" in md
    assert "`src/auth.py:999`" in md
    assert "package-lock.json (ignored pattern)" in md

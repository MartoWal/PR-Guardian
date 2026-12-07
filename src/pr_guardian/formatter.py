"""Markdown formatter for GitHub Pull Request reviews and terminal output."""

from __future__ import annotations

from pr_guardian.models import InlineComment, PRContext, PRReviewResult
from pr_guardian.rules import RepoRules

REVIEW_MARKER = "<!-- pr-guardian-review -->"

_RISK_BADGES = {
    "low": "🟢 Bajo / Low",
    "medium": "🟡 Medio / Medium",
    "high": "🟠 Alto / High",
    "critical": "🔴 Crítico / Critical",
}

_VERDICT_BADGES = {
    "approve": "✅ Aprobar / Approve",
    "comment": "💬 Revisar comentarios / Comment",
    "request_changes": "🛑 Solicitar cambios / Request Changes",
}

_SEVERITY_ICONS = {
    "info": "ℹ️",
    "warning": "⚠️",
    "high": "🟠",
    "critical": "🚨",
}


def partition_inline_comments(
    review: PRReviewResult,
    pr_context: PRContext,
) -> tuple[list[InlineComment], list[InlineComment]]:
    """Separate comments that can be anchored to valid diff lines from fallback comments.

    GitHub's Pull Request Review API rejects comments whose file or line is outside
    the diff hunk (422 Unprocessable Entity). Falling back gracefully guarantees the
    review always succeeds.
    """
    valid_map = {f.path: f.valid_lines for f in pr_context.files}
    anchorable: list[InlineComment] = []
    fallback: list[InlineComment] = []

    for comment in review.inline_comments:
        valid_lines = valid_map.get(comment.file)
        if valid_lines and comment.line in valid_lines:
            anchorable.append(comment)
        else:
            fallback.append(comment)

    return anchorable, fallback


def format_inline_comment(comment: InlineComment) -> str:
    """Format a single inline comment with an optional 1-click GitHub suggestion block."""
    icon = _SEVERITY_ICONS.get(comment.severity, "💬")
    lines = [
        f"{icon} **[{comment.category.upper()} · {comment.severity.upper()}] {comment.title}**",
        "",
        comment.explanation.strip(),
    ]

    if comment.suggested_code is not None and comment.suggested_code.strip():
        lines.extend(
            [
                "",
                "```suggestion",
                comment.suggested_code.rstrip("\n"),
                "```",
            ]
        )

    return "\n".join(lines)


def format_review_summary(
    review: PRReviewResult,
    pr_context: PRContext,
    *,
    fallback_comments: list[InlineComment] | None = None,
    language: str = "es",
    rules: RepoRules | None = None,
) -> str:
    """Format the main Pull Request review summary body in Markdown."""
    is_es = language.lower().startswith("es")
    risk_label = _RISK_BADGES.get(review.risk_level, review.risk_level)
    verdict_label = _VERDICT_BADGES.get(review.verdict, review.verdict)

    lines: list[str] = [
        REVIEW_MARKER,
        "## 🛡️ PR Guardian — Revisión Automática con IA"
        if is_es
        else "## 🛡️ PR Guardian — Automated AI Code Review",
        "",
        f"| {'Nivel de Riesgo' if is_es else 'Risk Level'} | {'Veredicto' if is_es else 'Verdict'} | {'Archivos analizados' if is_es else 'Files Reviewed'} | {'Comentarios inline' if is_es else 'Inline Comments'} |",
        "| :--- | :--- | :---: | :---: |",
        f"| **{risk_label}** | **{verdict_label}** | {len(pr_context.files)} | {len(review.inline_comments)} |",
        "",
        f"### {'📖 Resumen en lenguaje claro' if is_es else '📖 Plain-Language Summary'}",
        review.plain_language_summary.strip(),
        "",
        f"### {'🚦 Recomendación de Merge' if is_es else '🚦 Merge Recommendation'}",
        f"> {review.merge_recommendation.strip()}",
        "",
    ]

    if review.key_changes:
        lines.append(f"### {'🔍 Cambios principales' if is_es else '🔍 Key Changes'}")
        for item in review.key_changes:
            lines.append(f"- {item}")
        lines.append("")

    if review.security_and_bug_highlights:
        lines.append(
            f"### {'🚨 Alertas de Seguridad y Bugs' if is_es else '🚨 Security & Bug Highlights'}"
        )
        for alert in review.security_and_bug_highlights:
            lines.append(f"- {alert}")
        lines.append("")

    if fallback_comments:
        lines.append(
            f"### {'💡 Observaciones adicionales' if is_es else '💡 Additional Observations'}"
        )
        for comment in fallback_comments:
            lines.append(f"#### `{comment.file}:{comment.line}`")
            lines.append(format_inline_comment(comment))
            lines.append("")

    if pr_context.skipped_files:
        summary_title = (
            f"Archivos omitidos ({len(pr_context.skipped_files)})"
            if is_es
            else f"Skipped files ({len(pr_context.skipped_files)})"
        )
        lines.append("<details>")
        lines.append(f"<summary>{summary_title}</summary>")
        lines.append("")
        for skipped in pr_context.skipped_files:
            lines.append(f"- `{skipped}`")
        lines.append("")
        lines.append("</details>")
        lines.append("")

    lines.append("---")
    if rules is not None:
        source_name = rules.source or ".pr-guardian.yml"
        focus_str = ", ".join(rules.focus_areas) if rules.focus_areas else "general"
        lines.append(
            f"⚙️ *Reglas personalizadas aplicadas desde `{source_name}` "
            f"(tono: `{rules.tone}`, enfoque: `{focus_str}`, reglas extra: {len(rules.custom_rules)}).*"
            if is_es
            else f"⚙️ *Custom rules applied from `{source_name}` "
            f"(tone: `{rules.tone}`, focus: `{focus_str}`, custom rules: {len(rules.custom_rules)}).*"
        )
    lines.append(
        "*Generado automáticamente por **PR Guardian** con Gemini API.*"
        if is_es
        else "*Automatically generated by **PR Guardian** powered by Gemini API.*"
    )

    return "\n".join(lines)

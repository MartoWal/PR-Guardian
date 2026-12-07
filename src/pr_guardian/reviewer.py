"""Gemini-powered Pull Request reviewer using the official Interactions API."""

from __future__ import annotations

from google import genai

from pr_guardian.config import Settings
from pr_guardian.models import PRContext, PRReviewResult
from pr_guardian.rules import RepoRules, format_rules_for_prompt


def _build_system_instruction(language: str, rules: RepoRules | None = None) -> str:
    lang_label = "Spanish (es)" if language.lower().startswith("es") else f"language code '{language}'"
    base_instruction = f"""You are PR Guardian, a principal software engineer and security auditor performing an automated Pull Request review.

Your audience includes BOTH senior engineers AND less-technical teammates or AI-assisted developers who need to clearly understand what changed and whether it is safe to merge.

CRITICAL RULES:
1. Write ALL natural-language text (summary, explanations, recommendations, titles) in {lang_label}. Keep code snippets and file paths exact.
2. Be thorough and high-signal: focus on real bugs, security vulnerabilities (injection, auth flaws, secret leaks, unsafe deserialization, XSS/SSRF), logic errors, race conditions, performance regressions, and missing error handling or tests. Avoid nitpicking formatting unless it causes bugs.
3. For `inline_comments`:
   - ONLY reference files present in the diff.
   - ONLY use exact line numbers shown as `[L<number>]` in the annotated diff (never use `[DEL]` lines or invent line numbers).
   - Provide `suggested_code` ONLY when you can offer an exact, drop-in replacement for that single line (without markdown fences or `[L<n>]` prefixes). If the fix spans multiple lines or requires broader refactoring, set `suggested_code` to null and explain the fix in `explanation`.
4. Set `risk_level` accurately:
   - `low`: safe refactor, docs, or small well-tested change.
   - `medium`: non-trivial logic changes or minor issues/missing tests worth checking.
   - `high`: likely bug, edge-case failure, or significant maintainability/performance issue.
   - `critical`: security vulnerability, data loss risk, or guaranteed runtime crash.
5. Set `verdict`:
   - `approve` if safe to merge with no blocking issues.
   - `comment` if there are suggestions/questions but nothing strictly blocking.
   - `request_changes` if there are high/critical bugs or security issues that must be fixed before merging.
"""
    if rules is not None:
        return f"{base_instruction}\n{format_rules_for_prompt(rules)}\n"
    return base_instruction


def build_review_prompt(pr_context: PRContext) -> str:
    """Build the structured user prompt containing PR metadata and annotated diffs."""
    sections: list[str] = [
        f"# Pull Request: {pr_context.title}",
        "",
        "## Description",
        pr_context.description.strip() if pr_context.description.strip() else "(No description provided)",
        "",
    ]

    if pr_context.skipped_files:
        sections.append("## Skipped Files (filtered or truncated)")
        for skipped in pr_context.skipped_files:
            sections.append(f"- {skipped}")
        sections.append("")

    sections.append("## Annotated Diffs")
    sections.append(
        "Each added or context line is prefixed with `[L<line_number>]` indicating its exact line number in the new file."
    )
    sections.append("")

    for file_diff in pr_context.files:
        sections.append(
            f"### File: `{file_diff.path}` ({file_diff.status}, +{file_diff.additions}/-{file_diff.deletions})"
        )
        sections.append("```diff")
        sections.append(file_diff.annotated_patch)
        sections.append("```")
        sections.append("")

    return "\n".join(sections)


class GeminiPRReviewer:
    """Runs structured Pull Request analysis via Google's Gemini Interactions API."""

    def __init__(self, settings: Settings, client: genai.Client | None = None) -> None:
        if client is None and not settings.gemini_api_key:
            raise ValueError(
                "GEMINI_API_KEY is required. Set it in your environment or GitHub Secrets."
            )
        self.settings = settings
        self.client = client or genai.Client(api_key=settings.gemini_api_key)

    def review(self, pr_context: PRContext, *, rules: RepoRules | None = None) -> PRReviewResult:
        """Analyze a PRContext and return a validated PRReviewResult."""
        effective_language = rules.language if (rules and rules.language) else self.settings.language
        if not pr_context.files:
            is_es = effective_language.lower().startswith("es")
            return PRReviewResult(
                plain_language_summary=(
                    "No se encontraron archivos de código revisables en este cambio (todos fueron omitidos o filtrados)."
                    if is_es
                    else "No reviewable code files were found in this change (all files were skipped or filtered)."
                ),
                key_changes=[],
                risk_level="low",
                verdict="approve",
                merge_recommendation=(
                    "Sin cambios de código analizables; seguro para continuar."
                    if is_es
                    else "No analyzable code changes detected; safe to proceed."
                ),
                security_and_bug_highlights=[],
                inline_comments=[],
            )

        prompt = build_review_prompt(pr_context)
        interaction = self.client.interactions.create(
            model=self.settings.model,
            system_instruction=_build_system_instruction(effective_language, rules),
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": PRReviewResult.model_json_schema(),
            },
            store=False,
        )

        raw_output = interaction.output_text
        if not raw_output:
            raise RuntimeError("Gemini returned an empty response while reviewing the PR.")

        return PRReviewResult.model_validate_json(raw_output)

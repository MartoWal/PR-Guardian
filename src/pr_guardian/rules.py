"""Per-repository rules loader and Pydantic schema for `.pr-guardian.yml`."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, ValidationError

RULES_FILENAMES: tuple[str, ...] = (".pr-guardian.yml", ".pr-guardian.yaml")

TonePreset = Literal["non_technical", "mentor", "balanced", "strict_senior"]
FocusArea = Literal[
    "security",
    "bugs",
    "performance",
    "architecture",
    "testing",
    "maintainability",
]

TONE_GUIDANCE: dict[str, str] = {
    "non_technical": (
        "Write in clear, approachable language suitable for non-technical stakeholders and "
        "AI-assisted builders. Explain the business/user impact of every issue before technical details, "
        "and avoid unnecessary jargon."
    ),
    "mentor": (
        "Adopt a supportive, educational mentor tone for junior/mid developers. Explain WHY an issue "
        "matters, teach the underlying concept briefly, and provide clear examples or suggestions."
    ),
    "balanced": (
        "Balance clear plain-language summaries for the whole team with concise, actionable "
        "engineering feedback for developers."
    ),
    "strict_senior": (
        "Adopt a rigorous principal-engineer review bar. Be direct, concise, and uncompromising on "
        "correctness, security, edge cases, architecture, and test coverage."
    ),
}

FOCUS_LABELS: dict[str, str] = {
    "security": "Security (injections, auth/authz, secret leaks, unsafe inputs)",
    "bugs": "Bugs & Edge Cases (null/empty handling, off-by-one, crashes, race conditions)",
    "performance": "Performance (N+1 queries, unnecessary loops, memory/latency regressions)",
    "architecture": "Architecture & Design (modularity, coupling, separation of concerns)",
    "testing": "Testing (missing unit/integration tests for new logic or edge cases)",
    "maintainability": "Maintainability & Readability (clarity, naming, dead code, complexity)",
}


class RepoRules(BaseModel):
    """Customizable per-repository review rules loaded from `.pr-guardian.yml`."""

    language: str | None = Field(
        default=None,
        description="Optional language override (e.g. 'es', 'en').",
    )
    tone: TonePreset = Field(
        default="balanced",
        description="Review tone & target audience preset.",
    )
    focus_areas: list[FocusArea] = Field(
        default_factory=lambda: ["security", "bugs", "testing"],
        description="Priority areas the reviewer should emphasize.",
    )
    custom_rules: list[str] = Field(
        default_factory=list,
        description="Team-specific rules written in natural language.",
    )
    ignore_patterns: list[str] = Field(
        default_factory=list,
        description="Extra glob patterns to exclude from review.",
    )
    project_context: str | None = Field(
        default=None,
        description="Optional short description of the project/domain so the AI understands business context.",
    )
    source: str | None = Field(
        default=None,
        exclude=True,
        description="Internal metadata indicating where rules were loaded from.",
    )


def parse_rules_yaml(raw_yaml: str, *, source: str = ".pr-guardian.yml") -> RepoRules:
    """Parse and validate YAML content into a RepoRules instance."""
    if not raw_yaml or not raw_yaml.strip():
        return RepoRules(source=source)

    data = yaml.safe_load(raw_yaml)
    if data is None:
        return RepoRules(source=source)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid {source}: expected a YAML mapping at the root.")

    try:
        rules = RepoRules.model_validate(data)
    except ValidationError as exc:
        raise ValueError(f"Invalid configuration in {source}: {exc}") from exc

    return rules.model_copy(update={"source": source})


def load_local_rules(base_dir: Path | None = None, *, explicit_path: str | None = None) -> RepoRules | None:
    """Load `.pr-guardian.yml` from disk if present, or return None."""
    if explicit_path:
        path = Path(explicit_path)
        if not path.is_file():
            raise FileNotFoundError(f"Rules file not found: {explicit_path}")
        return parse_rules_yaml(path.read_text(encoding="utf-8"), source=str(path))

    root = base_dir or Path.cwd()
    for filename in RULES_FILENAMES:
        candidate = root / filename
        if candidate.is_file():
            return parse_rules_yaml(candidate.read_text(encoding="utf-8"), source=filename)

    return None


def format_rules_for_prompt(rules: RepoRules) -> str:
    """Render RepoRules into a clear instruction block for the Gemini system prompt."""
    lines: list[str] = ["## Repository-Specific Team Rules (`.pr-guardian.yml`)"]

    tone_desc = TONE_GUIDANCE.get(rules.tone, TONE_GUIDANCE["balanced"])
    lines.append(f"- **Tone & Audience (`{rules.tone}`):** {tone_desc}")

    if rules.project_context and rules.project_context.strip():
        lines.append(f"- **Project Context:** {rules.project_context.strip()}")

    if rules.focus_areas:
        lines.append("- **Priority Focus Areas:**")
        for area in rules.focus_areas:
            lines.append(f"  - {FOCUS_LABELS.get(area, area)}")

    if rules.custom_rules:
        lines.append("- **Mandatory Team Rules (always check and enforce these):**")
        for rule in rules.custom_rules:
            cleaned = rule.strip()
            if cleaned:
                lines.append(f"  - {cleaned}")

    return "\n".join(lines)

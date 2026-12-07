"""Command-line interface for PR Guardian (GitHub Actions & local git diffs)."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from pr_guardian import __version__
from pr_guardian.config import Settings
from pr_guardian.diff_parser import parse_unified_diff
from pr_guardian.formatter import (
    format_inline_comment,
    format_review_summary,
    partition_inline_comments,
)
from pr_guardian.github_client import GitHubClient
from pr_guardian.models import PRContext
from pr_guardian.reviewer import GeminiPRReviewer
from pr_guardian.rules import RepoRules, load_local_rules


def _infer_pr_number_from_event() -> int | None:
    """Read pull_request.number from GITHUB_EVENT_PATH when running inside GitHub Actions."""
    event_path = os.getenv("GITHUB_EVENT_PATH")
    if not event_path:
        return None
    path = Path(event_path)
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        pr_num = (payload.get("pull_request") or {}).get("number") or payload.get("number")
        return int(pr_num) if pr_num is not None else None
    except (ValueError, OSError, json.JSONDecodeError):
        return None


def _resolve_github_event(verdict: str, allow_request_changes: bool) -> str:
    """Map PRReviewResult.verdict to GitHub Pull Request Review API event."""
    if verdict == "request_changes" and allow_request_changes:
        return "REQUEST_CHANGES"
    # Default to COMMENT so an automated bot never unexpectedly blocks merges unless opted-in
    return "COMMENT"


def _cmd_review_pr(args: argparse.Namespace) -> int:
    pr_number = args.pr or _infer_pr_number_from_event()
    settings = Settings.from_env(
        model=args.model,
        language=args.language,
        max_diff_chars=args.max_diff_chars,
        github_repository=args.repo,
        pr_number=pr_number,
        post_request_changes=args.request_changes if args.request_changes else None,
    )

    if not settings.github_repository:
        print("Error: GITHUB_REPOSITORY (or --repo owner/name) is required.", file=sys.stderr)
        return 1
    if not settings.pr_number:
        print(
            "Error: PR number could not be determined. Pass --pr <number> or run inside a pull_request workflow.",
            file=sys.stderr,
        )
        return 1
    if not settings.github_token:
        print("Error: GITHUB_TOKEN is required.", file=sys.stderr)
        return 1

    print(
        f"[PR Guardian v{__version__}] Fetching PR #{settings.pr_number} from {settings.github_repository}..."
    )
    with GitHubClient(settings.github_token) as gh:
        workspace_dir = Path(os.getenv("GITHUB_WORKSPACE")) if os.getenv("GITHUB_WORKSPACE") else Path.cwd()
        rules: RepoRules | None = load_local_rules(workspace_dir, explicit_path=args.rules)
        if rules is None and not args.rules:
            rules = gh.get_repo_rules(settings.github_repository)

        effective_ignores = settings.ignore_patterns
        if rules and rules.ignore_patterns:
            effective_ignores = tuple(list(effective_ignores) + list(rules.ignore_patterns))

        pr_context = gh.get_pr_context(
            settings.github_repository,
            settings.pr_number,
            ignore_patterns=effective_ignores,
            max_diff_chars=settings.max_diff_chars,
            max_files=settings.max_files,
        )

        effective_language = rules.language if (rules and rules.language) else settings.language
        if rules:
            print(
                f"[PR Guardian] Loaded custom rules from {rules.source or '.pr-guardian.yml'} "
                f"(tone={rules.tone}, custom_rules={len(rules.custom_rules)})"
            )

        print(
            f"[PR Guardian] Analyzing {len(pr_context.files)} file(s) with {settings.model}..."
        )
        reviewer = GeminiPRReviewer(settings)
        review = reviewer.review(pr_context, rules=rules)

        anchorable, fallback = partition_inline_comments(review, pr_context)
        summary_body = format_review_summary(
            review,
            pr_context,
            fallback_comments=fallback,
            language=effective_language,
            rules=rules,
        )

        if args.dry_run:
            print("\n" + summary_body)
            if anchorable:
                print("\n### Inline Comments (Dry Run)")
                for comment in anchorable:
                    print(f"\n#### `{comment.file}:{comment.line}`")
                    print(format_inline_comment(comment))
            return 0

        event = _resolve_github_event(review.verdict, settings.post_request_changes)
        result = gh.post_review(
            settings.github_repository,
            settings.pr_number,
            body=summary_body,
            inline_comments=anchorable,
            event=event,
            commit_id=pr_context.head_sha,
        )
        review_url = result.get("html_url", "(published)")
        print(
            f"[PR Guardian] Review published ({event}, risk={review.risk_level}, "
            f"inline={len(anchorable)}, fallback={len(fallback)}): {review_url}"
        )

    return 0


def _cmd_review_local(args: argparse.Namespace) -> int:
    settings = Settings.from_env(
        model=args.model,
        language=args.language,
        max_diff_chars=args.max_diff_chars,
    )

    git_cmd = ["git", "diff", "--unified=3"]
    if args.staged:
        git_cmd.append("--staged")
    elif args.base:
        git_cmd.append(f"{args.base}...HEAD")

    try:
        proc = subprocess.run(
            git_cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        print(f"Error running {' '.join(git_cmd)}: {exc.stderr.strip()}", file=sys.stderr)
        return 1

    raw_diff = proc.stdout
    if not raw_diff.strip():
        print("No local git changes found to review.")
        return 0

    rules = load_local_rules(explicit_path=args.rules)
    effective_ignores = settings.ignore_patterns
    if rules and rules.ignore_patterns:
        effective_ignores = tuple(list(effective_ignores) + list(rules.ignore_patterns))
    effective_language = rules.language if (rules and rules.language) else settings.language

    files, skipped = parse_unified_diff(
        raw_diff,
        ignore_patterns=effective_ignores,
        max_diff_chars=settings.max_diff_chars,
        max_files=settings.max_files,
    )

    pr_context = PRContext(
        title=args.title or "Local Git Diff Review",
        description=args.description or "",
        files=files,
        skipped_files=skipped,
    )

    reviewer = GeminiPRReviewer(settings)
    review = reviewer.review(pr_context, rules=rules)

    if args.json:
        print(review.model_dump_json(indent=2))
        return 0

    anchorable, fallback = partition_inline_comments(review, pr_context)
    summary_body = format_review_summary(
        review,
        pr_context,
        fallback_comments=fallback,
        language=effective_language,
        rules=rules,
    )
    print(summary_body)
    if anchorable:
        print("\n### Inline Comments")
        for comment in anchorable:
            print(f"\n#### `{comment.file}:{comment.line}`")
            print(format_inline_comment(comment))

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pr-guardian",
        description="PR Guardian — Autonomous AI Pull Request Reviewer powered by Gemini API.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # review-pr
    pr_parser = subparsers.add_parser(
        "review-pr",
        help="Review a GitHub Pull Request and publish structured comments & suggestions.",
    )
    pr_parser.add_argument("--repo", help="GitHub repository in 'owner/repo' format.")
    pr_parser.add_argument("--pr", type=int, help="Pull Request number.")
    pr_parser.add_argument("--model", help="Gemini model name (default: gemini-4-hydrogen).")
    pr_parser.add_argument("--language", help="Output language code, e.g. 'es' or 'en'.")
    pr_parser.add_argument("--max-diff-chars", type=int, help="Max diff characters sent to LLM.")
    pr_parser.add_argument("--rules", help="Optional path to a custom .pr-guardian.yml rules file.")
    pr_parser.add_argument(
        "--request-changes",
        action="store_true",
        help="Submit a REQUEST_CHANGES review event when critical/high issues are found.",
    )
    pr_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the generated review to stdout without posting it to GitHub.",
    )
    pr_parser.set_defaults(func=_cmd_review_pr)

    # review-local
    local_parser = subparsers.add_parser(
        "review-local",
        help="Review local uncommitted or staged git changes in your terminal.",
    )
    local_parser.add_argument("--staged", action="store_true", help="Review only staged changes.")
    local_parser.add_argument("--base", help="Compare HEAD against a base branch/ref (e.g. main).")
    local_parser.add_argument("--title", help="Optional title for the local review context.")
    local_parser.add_argument("--description", help="Optional description for context.")
    local_parser.add_argument("--model", help="Gemini model name (default: gemini-4-hydrogen).")
    local_parser.add_argument("--language", help="Output language code, e.g. 'es' or 'en'.")
    local_parser.add_argument("--max-diff-chars", type=int, help="Max diff characters sent to LLM.")
    local_parser.add_argument("--rules", help="Optional path to a custom .pr-guardian.yml rules file.")
    local_parser.add_argument("--json", action="store_true", help="Output raw JSON review result.")
    local_parser.set_defaults(func=_cmd_review_local)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())

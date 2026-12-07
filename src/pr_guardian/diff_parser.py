"""Unified diff parser, noise filter, and line-number annotator."""

from __future__ import annotations

import fnmatch
import posixpath
import re
from typing import Any

from pr_guardian.config import DEFAULT_IGNORE_PATTERNS, DEFAULT_MAX_DIFF_CHARS, DEFAULT_MAX_FILES
from pr_guardian.models import FileDiff

_HUNK_HEADER_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
_DIFF_GIT_RE = re.compile(r"^diff --git a/(.+?) b/(.+)$")


def should_ignore_file(path: str, ignore_patterns: tuple[str, ...] = DEFAULT_IGNORE_PATTERNS) -> bool:
    """Return True if a file path matches any ignore glob pattern."""
    normalized = path.replace("\\", "/")
    basename = posixpath.basename(normalized)
    for pattern in ignore_patterns:
        if fnmatch.fnmatch(normalized, pattern) or fnmatch.fnmatch(basename, pattern):
            return True
    return False


def annotate_patch(patch: str) -> tuple[str, set[int]]:
    """Annotate a unified diff patch with exact right-side [L<n>] line numbers.

    Returns:
        (annotated_patch, valid_lines) where valid_lines is the set of new-file
        line numbers that GitHub's Pull Request Review API accepts for inline comments.
    """
    if not patch:
        return "", set()

    annotated_lines: list[str] = []
    valid_lines: set[int] = set()
    new_line: int | None = None

    for raw_line in patch.splitlines():
        hunk_match = _HUNK_HEADER_RE.match(raw_line)
        if hunk_match:
            new_line = int(hunk_match.group(1))
            annotated_lines.append(raw_line)
            continue

        if new_line is None:
            annotated_lines.append(raw_line)
            continue

        if raw_line.startswith("+"):
            valid_lines.add(new_line)
            annotated_lines.append(f"[L{new_line}] {raw_line}")
            new_line += 1
        elif raw_line.startswith("-"):
            annotated_lines.append(f"[DEL] {raw_line}")
        elif raw_line.startswith("\\"):
            # e.g., "\ No newline at end of file"
            annotated_lines.append(raw_line)
        else:
            # Context line
            valid_lines.add(new_line)
            annotated_lines.append(f"[L{new_line}] {raw_line}")
            new_line += 1

    return "\n".join(annotated_lines), valid_lines


def build_file_diffs_from_github(
    gh_files: list[dict[str, Any]],
    *,
    ignore_patterns: tuple[str, ...] = DEFAULT_IGNORE_PATTERNS,
    max_diff_chars: int = DEFAULT_MAX_DIFF_CHARS,
    max_files: int = DEFAULT_MAX_FILES,
) -> tuple[list[FileDiff], list[str]]:
    """Convert GitHub /pulls/{number}/files payloads into filtered, annotated FileDiffs."""
    parsed: list[FileDiff] = []
    skipped: list[str] = []
    total_chars = 0

    for item in gh_files:
        path = str(item.get("filename", ""))
        if not path:
            continue

        if should_ignore_file(path, ignore_patterns):
            skipped.append(f"{path} (ignored pattern)")
            continue

        patch = item.get("patch") or ""
        if not patch:
            skipped.append(f"{path} (binary or empty diff)")
            continue

        if len(parsed) >= max_files:
            skipped.append(f"{path} (max files limit reached)")
            continue

        annotated, valid_lines = annotate_patch(patch)
        remaining = max_diff_chars - total_chars
        if remaining <= 200:
            skipped.append(f"{path} (diff character budget reached)")
            continue

        truncated = False
        if len(annotated) > remaining:
            annotated = annotated[:remaining] + "\n... [diff truncated due to size limit]"
            truncated = True

        total_chars += len(annotated)
        parsed.append(
            FileDiff(
                path=path,
                status=str(item.get("status", "modified")),
                patch=patch,
                annotated_patch=annotated,
                valid_lines=valid_lines,
                additions=int(item.get("additions", 0)),
                deletions=int(item.get("deletions", 0)),
                truncated=truncated,
            )
        )

    return parsed, skipped


def parse_unified_diff(
    raw_diff: str,
    *,
    ignore_patterns: tuple[str, ...] = DEFAULT_IGNORE_PATTERNS,
    max_diff_chars: int = DEFAULT_MAX_DIFF_CHARS,
    max_files: int = DEFAULT_MAX_FILES,
) -> tuple[list[FileDiff], list[str]]:
    """Parse a raw `git diff` string into filtered, annotated FileDiffs."""
    if not raw_diff.strip():
        return [], []

    file_blocks: list[tuple[str, str, list[str]]] = []
    current_path: str | None = None
    current_status = "modified"
    current_patch_lines: list[str] = []
    in_hunk = False

    for line in raw_diff.splitlines():
        header_match = _DIFF_GIT_RE.match(line)
        if header_match:
            if current_path is not None:
                file_blocks.append((current_path, current_status, current_patch_lines))
            current_path = header_match.group(2)
            current_status = "modified"
            current_patch_lines = []
            in_hunk = False
            continue

        if current_path is None:
            continue

        if line.startswith("new file mode"):
            current_status = "added"
        elif line.startswith("deleted file mode"):
            current_status = "removed"
        elif line.startswith("rename to "):
            current_status = "renamed"
        elif line.startswith("@@ "):
            in_hunk = True
            current_patch_lines.append(line)
        elif in_hunk:
            current_patch_lines.append(line)

    if current_path is not None:
        file_blocks.append((current_path, current_status, current_patch_lines))

    gh_like_files: list[dict[str, Any]] = []
    for path, status, patch_lines in file_blocks:
        patch_text = "\n".join(patch_lines)
        additions = sum(1 for ln in patch_lines if ln.startswith("+") and not ln.startswith("+++"))
        deletions = sum(1 for ln in patch_lines if ln.startswith("-") and not ln.startswith("---"))
        gh_like_files.append(
            {
                "filename": path,
                "status": status,
                "patch": patch_text,
                "additions": additions,
                "deletions": deletions,
            }
        )

    return build_file_diffs_from_github(
        gh_like_files,
        ignore_patterns=ignore_patterns,
        max_diff_chars=max_diff_chars,
        max_files=max_files,
    )

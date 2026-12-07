"""Unit tests for diff_parser."""

from pr_guardian.diff_parser import (
    annotate_patch,
    build_file_diffs_from_github,
    parse_unified_diff,
    should_ignore_file,
)


def test_should_ignore_lockfiles_and_assets() -> None:
    assert should_ignore_file("package-lock.json") is True
    assert should_ignore_file("frontend/pnpm-lock.yaml") is True
    assert should_ignore_file("assets/logo.png") is True
    assert should_ignore_file("dist/bundle.min.js") is True
    assert should_ignore_file("src/auth/login.py") is False


def test_annotate_patch_tracks_right_side_line_numbers() -> None:
    patch = (
        "@@ -10,4 +10,5 @@ def authenticate(user, password):\n"
        "     if not user:\n"
        "-        return False\n"
        "+        raise ValueError('Missing user')\n"
        "+    check_rate_limit(user)\n"
        "     return verify_hash(user, password)"
    )

    annotated, valid_lines = annotate_patch(patch)

    assert "[L10]      if not user:" in annotated
    assert "[DEL] -        return False" in annotated
    assert "[L11] +        raise ValueError('Missing user')" in annotated
    assert "[L12] +    check_rate_limit(user)" in annotated
    assert "[L13]      return verify_hash(user, password)" in annotated
    assert valid_lines == {10, 11, 12, 13}


def test_parse_unified_diff_filters_ignored_and_parses_code() -> None:
    raw_diff = """diff --git a/package-lock.json b/package-lock.json
index 1111111..2222222 100644
--- a/package-lock.json
+++ b/package-lock.json
@@ -1,2 +1,2 @@
-  "version": "1.0.0"
+  "version": "1.0.1"
diff --git a/src/app.py b/src/app.py
index 3333333..4444444 100644
--- a/src/app.py
+++ b/src/app.py
@@ -1,3 +1,4 @@
 def greet(name: str) -> str:
+    if not name:
+        return "Hello!"
     return f"Hello, {name}!"
"""
    files, skipped = parse_unified_diff(raw_diff)

    assert len(files) == 1
    assert files[0].path == "src/app.py"
    assert files[0].additions == 2
    assert files[0].valid_lines == {1, 2, 3, 4}
    assert any("package-lock.json" in item for item in skipped)


def test_build_file_diffs_respects_max_chars_truncation() -> None:
    big_patch = "@@ -1,1 +1,50 @@\n" + "\n".join(f"+line_number_{i} = {i}" for i in range(50))
    files, _ = build_file_diffs_from_github(
        [{"filename": "src/big.py", "status": "modified", "patch": big_patch, "additions": 50, "deletions": 0}],
        max_diff_chars=300,
    )

    assert len(files) == 1
    assert files[0].truncated is True
    assert "truncated due to size limit" in files[0].annotated_patch

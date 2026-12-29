#!/usr/bin/env python3
"""Fail-closed PR governance validator enforcing AGENTS.md Rules 6, 7, and 8."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

PHASE_CHECKBOX_RE = re.compile(
    r"^\s*[-*]\s*\[[xX]\]\s*\*{0,2}Phase\s+([1-4])\b",
    re.IGNORECASE | re.MULTILINE,
)
RULE7_EXCEPTION_RE = re.compile(
    r"<!--\s*rule-7-exception:\s*([^\r\n]+?)\s*-->",
    re.IGNORECASE,
)
RULE7_APPROVED_LABEL = "rule-7-approved"
GATING_LINE_RE = re.compile(r"^.*gating\s+pr.*$", re.IGNORECASE | re.MULTILINE)
PR_NUMBER_RE = re.compile(r"#(\d+)")
WHY_HEADING_RE = re.compile(
    r"^\s*#{2,3}\s+(?:why(?:\s*/\s*motivation)?|motivation)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
NEXT_HEADING_RE = re.compile(r"^\s*#{1,3}\s+\S", re.MULTILINE)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
FILE_LIST_LINE_RE = re.compile(r"^\s*(?:[-*]\s+)?`?[A-Za-z0-9_./-]+\.[A-Za-z0-9_-]+`?\s*$")
MIN_MOTIVATION_CHARS = 40
MIN_MOTIVATION_WORDS = 6

PREAMBLE_PREFIXES = ("specs/changes/", "docs/adr/")
SPEC_ARCHIVE_PREFIX = "specs/changes/archive/"
HIGHER_SCOPE_TEST_PREFIXES = ("tests/integration/", "tests/e2e/", "tests/security/")
CAPABILITY_PREFIX = "specs/capabilities/"
PHASE4_FORBIDDEN_CODE_PREFIXES = ("scripts/", "src/", "app/", "infra/")
PHASE4_BASELINE_EXACT = {
    "README.md",
    "AGENTS.md",
    "GEMINI.md",
    "CLAUDE.md",
    "docs/SECURITY_CONTROLS.md",
    "docs/SECURITY_CONTROLS.md.jinja",
    "docs/ARCHITECTURE.md",
}
PHASE4_BASELINE_PREFIXES = ("specs/capabilities/", "docs/runbooks/", "schemas/")
DEFAULT_ALLOWED_DEPENDENCY_BOTS = ("dependabot[bot]",)
DEPENDENCY_BOT_ALLOWED_EXACT = {
    ".github/dependabot.yml",
    ".github/dependabot.yaml",
}
DEPENDENCY_BOT_ALLOWED_BASENAMES = {
    "pyproject.toml",
    "poetry.lock",
    "uv.lock",
    "pipfile",
    "pipfile.lock",
    "setup.py",
    "setup.cfg",
    "package.json",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "go.mod",
    "go.sum",
    "cargo.toml",
    "cargo.lock",
    ".terraform.lock.hcl",
    "gemfile",
    "gemfile.lock",
    "composer.json",
    "composer.lock",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
}


def normalize_path(path: str) -> str:
    cleaned = path.strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def parse_allowed_bots(raw: str | None) -> list[str]:
    if raw is None or not raw.strip():
        return list(DEFAULT_ALLOWED_DEPENDENCY_BOTS)
    stripped = raw.strip()
    if stripped.lower() == "none":
        return []
    return [item.strip() for item in stripped.split(",") if item.strip()]


def is_allowed_dependency_bot_file(path: str) -> bool:
    norm = normalize_path(path)
    if not norm or ".." in Path(norm).parts:
        return False
    lower_norm = norm.lower()
    if lower_norm in DEPENDENCY_BOT_ALLOWED_EXACT:
        return True
    if lower_norm.startswith(".github/workflows/") and (
        lower_norm.endswith(".yml") or lower_norm.endswith(".yaml")
    ):
        return True
    basename = Path(norm).name.lower()
    if basename in DEPENDENCY_BOT_ALLOWED_BASENAMES:
        return True
    if basename.startswith("requirements") and basename.endswith(".txt"):
        return True
    if basename.startswith("dockerfile") or basename.endswith(".dockerfile"):
        return True
    if basename.endswith(".tf"):
        return True
    return False


def validate_dependency_bot_paths(changed_files: list[str]) -> list[str]:
    files = [normalize_path(p) for p in changed_files if p.strip()]
    if not files:
        return ["No changed files were provided for governance validation."]
    disallowed = [p for p in files if not is_allowed_dependency_bot_file(p)]
    if disallowed:
        return [
            "Allowed dependency bot PRs may only modify recognized dependency, CI workflow, "
            "container, or Terraform manifest files; found disallowed file(s): "
            f"{', '.join(disallowed)}"
        ]
    return []


def is_phase4_baseline_file(path: str) -> bool:
    norm = normalize_path(path)
    if norm in PHASE4_BASELINE_EXACT:
        return True
    if any(norm.startswith(prefix) for prefix in PHASE4_BASELINE_PREFIXES):
        return True
    if norm.endswith(".example"):
        return True
    basename = Path(norm).name.lower()
    if basename.startswith("openapi."):
        return True
    return False


def parse_selected_phases(body: str) -> list[int]:
    phases = {int(match.group(1)) for match in PHASE_CHECKBOX_RE.finditer(body)}
    return sorted(phases)


def parse_rule7_exception(body: str) -> str | None:
    match = RULE7_EXCEPTION_RE.search(body)
    if not match:
        return None
    reason = match.group(1).strip()
    return reason if reason else None


def parse_gating_prs(body: str) -> list[int]:
    numbers: list[int] = []
    for line_match in GATING_LINE_RE.finditer(body):
        line = line_match.group(0)
        for num_match in PR_NUMBER_RE.finditer(line):
            num = int(num_match.group(1))
            if num not in numbers:
                numbers.append(num)
    return numbers


def extract_motivation_section(body: str) -> str | None:
    match = WHY_HEADING_RE.search(body)
    if not match:
        return None
    rest = body[match.end() :]
    next_heading = NEXT_HEADING_RE.search(rest)
    raw_section = rest[: next_heading.start()] if next_heading else rest
    return HTML_COMMENT_RE.sub("", raw_section).strip()


def validate_phase1_motivation(body: str) -> list[str]:
    section = extract_motivation_section(body)
    if section is None:
        return [
            "Phase 1 (Preamble) PRs must include a `## Why / Motivation` section explaining "
            "the problem context (from the ADR) and goal (from the spec) for human reviewers."
        ]

    prose_lines = [
        line.strip()
        for line in section.splitlines()
        if line.strip() and not FILE_LIST_LINE_RE.match(line)
    ]
    prose = " ".join(prose_lines)
    if len(prose) < MIN_MOTIVATION_CHARS or len(prose.split()) < MIN_MOTIVATION_WORDS:
        return [
            "Phase 1 (Preamble) PR `## Why / Motivation` section must contain substantive "
            "human-readable prose explaining why the change is needed (context and goal), "
            "not an empty placeholder or bare list of files."
        ]
    return []


def validate_phase_paths(phase: int, changed_files: list[str]) -> list[str]:
    files = [normalize_path(p) for p in changed_files if p.strip()]
    if not files:
        return ["No changed files were provided for governance validation."]

    errors: list[str] = []
    if phase == 1:
        disallowed = [p for p in files if not p.startswith(PREAMBLE_PREFIXES)]
        if disallowed:
            errors.append(
                "Phase 1 (Preamble) PRs may only modify files under specs/changes/ or docs/adr/; "
                f"found disallowed file(s): {', '.join(disallowed)}"
            )
        archived = [p for p in files if p.startswith(SPEC_ARCHIVE_PREFIX)]
        if archived:
            errors.append(
                "Phase 1 (Preamble) PRs must create active plans under specs/changes/<slug>.md, "
                f"not under specs/changes/archive/: {', '.join(archived)}"
            )
    elif phase == 2:
        higher_scope = [p for p in files if p.startswith(HIGHER_SCOPE_TEST_PREFIXES)]
        if higher_scope:
            errors.append(
                "Phase 2 (Implementation + Unit Tests) PRs must not bundle decoupled higher-scope "
                f"tests (Phase 3): {', '.join(higher_scope)}"
            )
        capabilities = [p for p in files if p.startswith(CAPABILITY_PREFIX)]
        if capabilities:
            errors.append(
                "Phase 2 (Implementation + Unit Tests) PRs must not bundle living capability "
                f"baselines (Phase 4): {', '.join(capabilities)}"
            )
        non_preamble = [p for p in files if not p.startswith(PREAMBLE_PREFIXES)]
        if not non_preamble:
            errors.append(
                "Phase 2 (Implementation + Unit Tests) PRs must modify at least one file outside "
                "specs/changes/ and docs/adr/."
            )
    elif phase == 3:
        disallowed = [p for p in files if not p.startswith(HIGHER_SCOPE_TEST_PREFIXES)]
        if disallowed:
            errors.append(
                "Phase 3 (Higher-Scope Tests) PRs may only modify files under tests/integration/, "
                f"tests/e2e/, or tests/security/; found disallowed file(s): {', '.join(disallowed)}"
            )
    elif phase == 4:
        has_baseline = any(is_phase4_baseline_file(p) for p in files)
        if not has_baseline:
            errors.append(
                "Phase 4 (Contracts & Living Baseline) PRs must update at least one baseline, "
                "security control register, contract, runbook, or documentation file."
            )
        higher_scope = [p for p in files if p.startswith(HIGHER_SCOPE_TEST_PREFIXES)]
        if higher_scope:
            errors.append(
                "Phase 4 (Contracts & Living Baseline) PRs must not bundle decoupled higher-scope "
                f"tests (Phase 3): {', '.join(higher_scope)}"
            )
        runtime_code = [
            p
            for p in files
            if p.startswith(PHASE4_FORBIDDEN_CODE_PREFIXES) and not is_phase4_baseline_file(p)
        ]
        if runtime_code:
            errors.append(
                "Phase 4 (Contracts & Living Baseline) PRs must not bundle runtime implementation "
                f"changes (Phase 2): {', '.join(runtime_code)}"
            )
    else:
        errors.append(f"Unsupported slice phase: {phase}")

    return errors


def parse_denylist(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def scan_portability_denylist(
    changed_files: list[str],
    repo_root: Path,
    denylist: list[str],
) -> list[str]:
    tokens = [token for token in denylist if token.strip()]
    if not tokens:
        return []

    errors: list[str] = []
    lowered_tokens = [(token, token.lower()) for token in tokens]
    for raw_path in changed_files:
        norm = normalize_path(raw_path)
        if not norm:
            continue
        file_path = repo_root / norm
        if not file_path.is_file():
            continue
        data = file_path.read_bytes()
        if b"\x00" in data:
            continue
        text = data.decode("utf-8", errors="ignore")
        for line_no, line in enumerate(text.splitlines(), start=1):
            lowered_line = line.lower()
            for original_token, lowered_token in lowered_tokens:
                if lowered_token in lowered_line:
                    errors.append(
                        f"Portability violation (Rule 6): denylisted term '{original_token}' "
                        f"found in {norm}:{line_no}"
                    )
    return errors


def verify_gating_pr_merged(pr_number: int, repo: str | None = None) -> tuple[bool, str]:
    cmd = ["gh", "pr", "view", str(pr_number), "--json", "state", "--jq", ".state"]
    if repo:
        cmd.extend(["--repo", repo])
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return False, "gh CLI not found on PATH"
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or f"exit code {result.returncode}"
        return False, detail
    state = result.stdout.strip()
    return (state == "MERGED"), state


def evaluate_pr_governance(
    body: str,
    changed_files: list[str],
    repo_root: Path,
    denylist: list[str],
    verify_gating_pr: bool = False,
    repo: str | None = None,
    gating_checker=verify_gating_pr_merged,
    pr_author: str = "",
    allowed_bots: list[str] | None = None,
    pr_labels: list[str] | None = None,
    allowed_rule7_bots: list[str] | None = None,
) -> tuple[list[str], list[str]]:
    """Return (errors, info_messages)."""
    errors: list[str] = []
    info: list[str] = []

    effective_bots = (
        list(DEFAULT_ALLOWED_DEPENDENCY_BOTS) if allowed_bots is None else allowed_bots
    )
    normalized_author = pr_author.strip()
    is_allowed_bot = bool(normalized_author) and normalized_author.lower() in {
        bot.lower() for bot in effective_bots
    }

    if is_allowed_bot:
        info.append(f"Allowed dependency bot PR author: {normalized_author}")
        errors.extend(validate_dependency_bot_paths(changed_files))
    else:
        exception_reason = parse_rule7_exception(body)
        if exception_reason:
            has_approved_label = any(
                label.strip().lower() == RULE7_APPROVED_LABEL for label in (pr_labels or [])
            )
            is_authorized_rule7_bot = bool(normalized_author) and normalized_author.lower() in {
                bot.strip().lower() for bot in (allowed_rule7_bots or []) if bot.strip()
            }
            if has_approved_label or is_authorized_rule7_bot:
                auth_source = (
                    f"label '{RULE7_APPROVED_LABEL}'"
                    if has_approved_label
                    else f"authorized bot '{normalized_author}'"
                )
                info.append(
                    f"Rule 7 exception declared and authorized via {auth_source}: {exception_reason}"
                )
            else:
                errors.append(
                    f"Rule 7 exception declared ('{exception_reason}') but not authorized: "
                    f"a maintainer must apply the '{RULE7_APPROVED_LABEL}' label to this PR "
                    "(or list the bot in ALLOWED_RULE7_BOTS)."
                )
        else:
            phases = parse_selected_phases(body)
            if len(phases) == 0:
                errors.append(
                    "PR description must select exactly one Slice Phase checkbox "
                    "(`- [x] **Phase 1..4**`) from .github/pull_request_template.md."
                )
            elif len(phases) > 1:
                errors.append(
                    f"PR description selected multiple Slice Phases ({phases}); "
                    "do not bundle phases into a single PR (AGENTS.md Rule 8)."
                )
            else:
                phase = phases[0]
                info.append(f"Validated Slice Phase: Phase {phase}")
                errors.extend(validate_phase_paths(phase, changed_files))

                if phase == 1:
                    motivation_errors = validate_phase1_motivation(body)
                    if motivation_errors:
                        errors.extend(motivation_errors)
                    else:
                        info.append("Validated Phase 1 Why / Motivation prose")

                if phase in (2, 3, 4):
                    gating_prs = parse_gating_prs(body)
                    if not gating_prs:
                        errors.append(
                            f"Phase {phase} PRs must reference a merged gating PR (`#<number>`) "
                            "on the `Gating PR` line of the PR description."
                        )
                    elif verify_gating_pr:
                        for pr_num in gating_prs:
                            is_merged, detail = gating_checker(pr_num, repo=repo)
                            if not is_merged:
                                errors.append(
                                    f"Gating PR #{pr_num} is not MERGED (status: {detail}). "
                                    "Merge the gating PR before proceeding (AGENTS.md Rule 8)."
                                )
                            else:
                                info.append(f"Verified gating PR #{pr_num} is MERGED")

    errors.extend(scan_portability_denylist(changed_files, repo_root, denylist))
    return errors, info


def discover_changed_files_from_git(base_ref: str, repo_root: Path = Path(".")) -> list[str]:
    """Return repo-relative changed file paths between ``base_ref`` and ``HEAD``."""
    proc = subprocess.run(
        ["git", "diff", "--name-only", f"{base_ref}...HEAD"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit code {proc.returncode}"
        raise RuntimeError(f"git diff --name-only {base_ref}...HEAD failed: {detail}")
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Enforce AGENTS.md Rules 6, 7, and 8 on pull request metadata and changed files."
    )
    parser.add_argument(
        "--body-file",
        type=Path,
        help="Path to file containing the PR description (defaults to PR_BODY env var).",
    )
    parser.add_argument(
        "--files-file",
        type=Path,
        help="Path to file containing newline-separated changed repo-relative paths.",
    )
    parser.add_argument(
        "--changed-file",
        action="append",
        default=[],
        help="Changed repo-relative file path (may be repeated).",
    )
    parser.add_argument(
        "--git-diff-base",
        default=None,
        help="Auto-discover changed files from `git diff --name-only <ref>...HEAD` (e.g., origin/main).",
    )
    parser.add_argument(
        "--phase",
        type=int,
        choices=(1, 2, 3, 4),
        default=None,
        help=(
            "Local pre-flight mode: validate changed-file phase boundaries and Rule 6 portability "
            "for the specified slice phase without requiring a full PR description."
        ),
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Repository root directory for Rule 6 portability scanning.",
    )
    parser.add_argument(
        "--denylist",
        default=None,
        help="Comma-separated Rule 6 portability denylist (defaults to PORTABILITY_DENYLIST env var).",
    )
    parser.add_argument(
        "--pr-author",
        default=None,
        help="Pull request author login (defaults to PR_AUTHOR env var).",
    )
    parser.add_argument(
        "--pr-labels",
        default=None,
        help="Comma-separated pull request label names (defaults to PR_LABELS env var).",
    )
    parser.add_argument(
        "--allowed-bots",
        default=None,
        help=(
            "Comma-separated allowlisted dependency bot logins, or 'none' to disable "
            "(defaults to ALLOWED_DEPENDENCY_BOTS env var, then dependabot[bot])."
        ),
    )
    parser.add_argument(
        "--allowed-rule7-bots",
        default=None,
        help=(
            "Comma-separated bot logins authorized to declare Rule 7 exceptions without "
            "the rule-7-approved label (defaults to ALLOWED_RULE7_BOTS env var)."
        ),
    )
    parser.add_argument(
        "--verify-gating-pr",
        action="store_true",
        help="Verify via `gh pr view` that every referenced gating PR is MERGED.",
    )
    parser.add_argument(
        "--repo",
        default=None,
        help="Optional owner/repo passed to `gh pr view --repo`.",
    )
    args = parser.parse_args(argv)

    changed_files = list(args.changed_file)
    if args.files_file is not None:
        changed_files.extend(
            line.strip()
            for line in args.files_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    if args.git_diff_base is not None:
        try:
            changed_files.extend(discover_changed_files_from_git(args.git_diff_base, args.repo_root))
        except RuntimeError as exc:
            print(f"[FAIL] {exc}", file=sys.stderr)
            return 1

    raw_denylist = (
        args.denylist if args.denylist is not None else os.environ.get("PORTABILITY_DENYLIST", "")
    )
    denylist = parse_denylist(raw_denylist)

    if args.phase is not None:
        print(f"[INFO] Local pre-flight for Phase {args.phase} ({len(changed_files)} changed file(s))")
        errors = validate_phase_paths(args.phase, changed_files)
        errors.extend(scan_portability_denylist(changed_files, args.repo_root, denylist))
        if errors:
            for err in errors:
                print(f"[FAIL] {err}", file=sys.stderr)
            return 1
        print("[PASS] Local PR governance pre-flight succeeded.")
        return 0

    if args.body_file is not None:
        body = args.body_file.read_text(encoding="utf-8")
    else:
        body = os.environ.get("PR_BODY", "")

    pr_author = args.pr_author if args.pr_author is not None else os.environ.get("PR_AUTHOR", "")
    raw_labels = (
        args.pr_labels if args.pr_labels is not None else os.environ.get("PR_LABELS", "")
    )
    pr_labels = parse_denylist(raw_labels)

    raw_allowed_bots = (
        args.allowed_bots
        if args.allowed_bots is not None
        else os.environ.get("ALLOWED_DEPENDENCY_BOTS")
    )
    allowed_bots = parse_allowed_bots(raw_allowed_bots)

    raw_rule7_bots = (
        args.allowed_rule7_bots
        if args.allowed_rule7_bots is not None
        else os.environ.get("ALLOWED_RULE7_BOTS", "")
    )
    allowed_rule7_bots = parse_denylist(raw_rule7_bots)

    errors, info = evaluate_pr_governance(
        body=body,
        changed_files=changed_files,
        repo_root=args.repo_root,
        denylist=denylist,
        verify_gating_pr=args.verify_gating_pr,
        repo=args.repo,
        pr_author=pr_author,
        allowed_bots=allowed_bots,
        pr_labels=pr_labels,
        allowed_rule7_bots=allowed_rule7_bots,
    )

    for line in info:
        print(f"[INFO] {line}")

    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    print("[PASS] PR governance checks succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

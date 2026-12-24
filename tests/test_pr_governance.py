"""Unit and contract tests for scripts/check_pr_governance.py and .github/workflows/pr-governance.yml."""

from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_pr_governance  # noqa: E402


def _make_pr_body(phase: int | list[int], gating: str = "#30", extra: str = "") -> str:
    selected = [phase] if isinstance(phase, int) else phase
    lines = [
        "## Vertical Slice",
        "- **Feature / Slice:** Example slice",
        "- **Active Spec / ADR:** `specs/changes/example.md`",
        f"- **Gating PR (if Phase 2–4):** {gating}",
        "",
        "## Slice Phase (Select One — Do Not Bundle Phases)",
    ]
    labels = {
        1: "**Phase 1 — Preamble:** Plan and ADRs",
        2: "**Phase 2 — Implementation + File/Function-Scoped Tests:** Code and unit tests",
        3: "**Phase 3 — Higher-Scope Tests:** Integration/E2E/Security tests",
        4: "**Phase 4 — Contracts & Living Baseline:** Baseline and contracts",
    }
    for num, label in labels.items():
        mark = "x" if num in selected else " "
        lines.append(f"- [{mark}] {label}")
    if extra:
        lines.append("")
        lines.append(extra)
    return "\n".join(lines)


def test_parse_selected_phases_and_gating_prs() -> None:
    assert check_pr_governance.parse_selected_phases(_make_pr_body([])) == []
    assert check_pr_governance.parse_selected_phases(_make_pr_body(2)) == [2]
    assert check_pr_governance.parse_selected_phases(_make_pr_body([1, 2])) == [1, 2]
    assert check_pr_governance.parse_gating_prs(_make_pr_body(4, gating="#28 (and #26, #27)")) == [
        28,
        26,
        27,
    ]
    assert check_pr_governance.parse_gating_prs(_make_pr_body(1, gating="N/A")) == []


def test_phase_1_allows_only_preamble_paths() -> None:
    assert (
        check_pr_governance.validate_phase_paths(
            1, ["specs/changes/feature.md", "docs/adr/ADR-0006-feature.md", "docs/adr/INDEX.md"]
        )
        == []
    )
    errors = check_pr_governance.validate_phase_paths(
        1, ["specs/changes/feature.md", "scripts/verify.py"]
    )
    assert len(errors) == 1
    assert "scripts/verify.py" in errors[0]


def test_phase_2_forbids_higher_scope_tests_and_capabilities() -> None:
    assert (
        check_pr_governance.validate_phase_paths(
            2, ["scripts/check_pr_governance.py", "tests/test_pr_governance.py"]
        )
        == []
    )

    err_higher = check_pr_governance.validate_phase_paths(
        2, ["scripts/foo.py", "tests/integration/test_foo_e2e.py"]
    )
    assert any("Phase 3" in err for err in err_higher)

    err_cap = check_pr_governance.validate_phase_paths(
        2, ["scripts/foo.py", "specs/capabilities/agent-harness.md"]
    )
    assert any("Phase 4" in err for err in err_cap)

    err_preamble_only = check_pr_governance.validate_phase_paths(2, ["specs/changes/foo.md"])
    assert any("outside specs/changes/" in err for err in err_preamble_only)


def test_phase_3_allows_only_higher_scope_test_paths() -> None:
    assert (
        check_pr_governance.validate_phase_paths(
            3, ["tests/integration/test_foo_e2e.py", "tests/security/test_sec.py"]
        )
        == []
    )
    errors = check_pr_governance.validate_phase_paths(
        3, ["tests/integration/test_foo_e2e.py", "scripts/foo.py"]
    )
    assert len(errors) == 1
    assert "scripts/foo.py" in errors[0]


def test_phase_4_requires_baseline_and_forbids_runtime_code_and_phase3() -> None:
    assert (
        check_pr_governance.validate_phase_paths(
            4,
            [
                "specs/capabilities/agent-harness.md",
                "docs/SECURITY_CONTROLS.md",
                "README.md",
                "docs/runbooks/sync.md",
            ],
        )
        == []
    )

    err_no_baseline = check_pr_governance.validate_phase_paths(4, ["docs/notes.txt"])
    assert any("at least one baseline" in err for err in err_no_baseline)

    err_runtime = check_pr_governance.validate_phase_paths(
        4, ["README.md", "scripts/verify.py"]
    )
    assert any("runtime implementation" in err for err in err_runtime)

    err_phase3 = check_pr_governance.validate_phase_paths(
        4, ["README.md", "tests/e2e/test_flow.py"]
    )
    assert any("higher-scope tests" in err for err in err_phase3)


def test_evaluate_pr_governance_gating_and_rule7_exception(tmp_path: Path) -> None:
    # Missing gating PR on Phase 2 fails
    errors, _ = check_pr_governance.evaluate_pr_governance(
        body=_make_pr_body(2, gating="TBD"),
        changed_files=["scripts/tool.py"],
        repo_root=tmp_path,
        denylist=[],
    )
    assert any("Gating PR" in err for err in errors)

    # Unmerged gating PR fails when verify_gating_pr=True
    errors, _ = check_pr_governance.evaluate_pr_governance(
        body=_make_pr_body(2, gating="#30"),
        changed_files=["scripts/tool.py"],
        repo_root=tmp_path,
        denylist=[],
        verify_gating_pr=True,
        gating_checker=lambda num, repo=None: (False, "OPEN"),
    )
    assert any("Gating PR #30 is not MERGED" in err for err in errors)

    # Merged gating PR passes
    errors, info = check_pr_governance.evaluate_pr_governance(
        body=_make_pr_body(2, gating="#30"),
        changed_files=["scripts/tool.py"],
        repo_root=tmp_path,
        denylist=[],
        verify_gating_pr=True,
        gating_checker=lambda num, repo=None: (True, "MERGED"),
    )
    assert errors == []
    assert any("Verified gating PR #30 is MERGED" in msg for msg in info)

    # Rule 7 exception bypasses phase/gating checks but STILL enforces portability denylist
    leaked_file = tmp_path / "README.md"
    leaked_file.write_text("Owner handle: forbidden-corp-handle\n", encoding="utf-8")
    errors, info = check_pr_governance.evaluate_pr_governance(
        body=_make_pr_body([], extra="<!-- rule-7-exception: Approved cross-cutting refactor -->"),
        changed_files=["README.md"],
        repo_root=tmp_path,
        denylist=["forbidden-corp-handle"],
    )
    assert any("Rule 7 exception declared" in msg for msg in info)
    assert len(errors) == 1
    assert "Portability violation (Rule 6)" in errors[0]


def test_pr_governance_workflow_and_copier_contract() -> None:
    workflow = (REPO_ROOT / ".github/workflows/pr-governance.yml").read_text(encoding="utf-8")
    assert "pull_request:" in workflow
    assert "edited" in workflow
    assert "contents: read" in workflow
    assert "pull-requests: read" in workflow
    assert "scripts/check_pr_governance.py" in workflow
    assert "--verify-gating-pr" in workflow
    assert "vars.PORTABILITY_DENYLIST" in workflow
    # Ensure PR body is passed via env rather than interpolated directly into run shell
    assert "PR_BODY: ${{ github.event.pull_request.body }}" in workflow

    copier = (REPO_ROOT / "copier.yaml").read_text(encoding="utf-8")
    assert "pr-governance.yml" not in copier
    assert "check_pr_governance.py" not in copier


def test_phase1_requires_human_readable_why_motivation(tmp_path: Path) -> None:
    # Missing heading fails on Phase 1
    errors, _ = check_pr_governance.evaluate_pr_governance(
        body=_make_pr_body(1, gating="N/A"),
        changed_files=["specs/changes/example.md"],
        repo_root=tmp_path,
        denylist=[],
    )
    assert any("## Why / Motivation" in err for err in errors)

    # Comment-only placeholder fails
    placeholder_body = (
        "## Why / Motivation\n"
        "<!-- Explain why this change is needed -->\n\n"
        + _make_pr_body(1, gating="N/A")
    )
    errors, _ = check_pr_governance.evaluate_pr_governance(
        body=placeholder_body,
        changed_files=["specs/changes/example.md"],
        repo_root=tmp_path,
        denylist=[],
    )
    assert any("substantive human-readable prose" in err for err in errors)

    # Bare file list fails
    filelist_body = (
        "## Why / Motivation\n"
        "- `specs/changes/example.md`\n"
        "- `docs/adr/ADR-0009-example.md`\n\n"
        + _make_pr_body(1, gating="N/A")
    )
    errors, _ = check_pr_governance.evaluate_pr_governance(
        body=filelist_body,
        changed_files=["specs/changes/example.md"],
        repo_root=tmp_path,
        denylist=[],
    )
    assert any("substantive human-readable prose" in err for err in errors)

    # Valid human-readable narrative passes
    valid_body = (
        "## Why / Motivation\n"
        "Reviewers currently have to read raw spec diffs to understand the problem behind a Phase 1 PR. "
        "This change surfaces the ADR context and spec goal directly in the PR description.\n\n"
        + _make_pr_body(1, gating="N/A")
    )
    errors, info = check_pr_governance.evaluate_pr_governance(
        body=valid_body,
        changed_files=["specs/changes/example.md"],
        repo_root=tmp_path,
        denylist=[],
    )
    assert errors == []
    assert any("Validated Phase 1 Why / Motivation prose" in msg for msg in info)

    # Phase 2 PRs do not fail if Why / Motivation is omitted
    errors, _ = check_pr_governance.evaluate_pr_governance(
        body=_make_pr_body(2, gating="#42"),
        changed_files=["scripts/tool.py"],
        repo_root=tmp_path,
        denylist=[],
    )
    assert errors == []


def test_spec_archive_paths_blocked_in_phase1_and_allowed_in_phase4() -> None:
    phase1_errors = check_pr_governance.validate_phase_paths(
        1, ["specs/changes/archive/old-feature.md"]
    )
    assert len(phase1_errors) == 1
    assert "specs/changes/archive/" in phase1_errors[0]

    phase4_errors = check_pr_governance.validate_phase_paths(
        4,
        [
            "specs/capabilities/agent-harness.md",
            "specs/changes/feature.md",
            "specs/changes/archive/feature.md",
        ],
    )
    assert phase4_errors == []

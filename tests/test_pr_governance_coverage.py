"""Unit tests achieving 100% statement coverage on scripts/check_pr_governance.py."""

from __future__ import annotations

from pathlib import Path
import runpy
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_pr_governance  # noqa: E402


def test_pr_governance_edge_helpers(monkeypatch, tmp_path: Path) -> None:
    # normalize_path stripping ./ prefix
    assert check_pr_governance.normalize_path("./scripts/verify.py") == "scripts/verify.py"

    # Empty changed files for dependency bot & validate_phase_paths
    assert check_pr_governance.validate_dependency_bot_paths([]) == [
        "No changed files were provided for governance validation."
    ]
    assert check_pr_governance.validate_phase_paths(1, []) == [
        "No changed files were provided for governance validation."
    ]
    assert check_pr_governance.validate_phase_paths(99, ["README.md"]) == [
        "Unsupported slice phase: 99"
    ]

    # scan_portability_denylist: blank path, missing file, binary file
    (tmp_path / "binary.dat").write_bytes(b"\x00secret-token\n")
    assert (
        check_pr_governance.scan_portability_denylist(
            ["", "missing.txt", "binary.dat"], tmp_path, ["secret-token"]
        )
        == []
    )

    # verify_gating_pr_merged: FileNotFoundError, non-zero exit, and MERGED with --repo
    def raise_fnf(*_a, **_kw):
        raise FileNotFoundError("gh")

    monkeypatch.setattr(subprocess, "run", raise_fnf)
    assert check_pr_governance.verify_gating_pr_merged(10, repo="org/repo") == (
        False,
        "gh CLI not found on PATH",
    )

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **_kw: subprocess.CompletedProcess(cmd, 1, stdout="", stderr="not found"),
    )
    assert check_pr_governance.verify_gating_pr_merged(10, repo="org/repo") == (False, "not found")

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **_kw: subprocess.CompletedProcess(cmd, 0, stdout="MERGED\n", stderr=""),
    )
    assert check_pr_governance.verify_gating_pr_merged(10, repo="org/repo") == (True, "MERGED")

    # Multiple selected phases error in evaluate_pr_governance
    multi_body = "- [x] **Phase 1 — Preamble**\n- [x] **Phase 2 — Implementation**\n"
    errors, _info = check_pr_governance.evaluate_pr_governance(
        body=multi_body,
        changed_files=["specs/changes/demo.md"],
        repo_root=tmp_path,
        denylist=[],
        verify_gating_pr=False,
    )
    assert any("multiple Slice Phases" in e for e in errors)

    # discover_changed_files_from_git success path
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **_kw: subprocess.CompletedProcess(
            cmd, 0, stdout="scripts/verify.py\n\ntests/test_verify.py\n", stderr=""
        ),
    )
    assert check_pr_governance.discover_changed_files_from_git("main", tmp_path) == [
        "scripts/verify.py",
        "tests/test_verify.py",
    ]


def test_pr_governance_main_and_entrypoint(monkeypatch, tmp_path: Path, capsys) -> None:
    files_list = tmp_path / "files.txt"
    files_list.write_text("specs/changes/demo.md\n", encoding="utf-8")

    valid_phase1_body = (
        "## Why / Motivation\n"
        "This change adds deterministic unit coverage to prevent regressions across all scripts.\n\n"
        "- [x] **Phase 1 — Preamble**\n"
    )
    body_file = tmp_path / "body.md"
    body_file.write_text(valid_phase1_body, encoding="utf-8")

    # --body-file + --files-file passing path
    rc_ok = check_pr_governance.main(
        [
            "--body-file",
            str(body_file),
            "--files-file",
            str(files_list),
            "--repo-root",
            str(tmp_path),
            "--allowed-bots",
            "dependabot[bot]",
            "--allowed-rule7-bots",
            "agent-harness-bot",
        ]
    )
    assert rc_ok == 0
    assert "[PASS] PR governance checks succeeded." in capsys.readouterr().out

    # PR_BODY env fallback failing path
    monkeypatch.setenv("PR_BODY", "")
    rc_fail = check_pr_governance.main(
        ["--changed-file", "specs/changes/demo.md", "--repo-root", str(tmp_path)]
    )
    assert rc_fail == 1
    assert "[FAIL]" in capsys.readouterr().err

    # __main__ entrypoint
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "check_pr_governance.py",
            "--phase",
            "1",
            "--changed-file",
            "specs/changes/demo.md",
            "--repo-root",
            str(tmp_path),
        ],
    )
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(REPO_ROOT / "scripts" / "check_pr_governance.py"), run_name="__main__")
    assert exc.value.code == 0

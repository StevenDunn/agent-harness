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

    # Unlabeled Rule 7 exception must fail closed (cannot self-approve via PR body alone)
    errors, info = check_pr_governance.evaluate_pr_governance(
        body=_make_pr_body([], extra="<!-- rule-7-exception: Unapproved self-bypass -->"),
        changed_files=["README.md"],
        repo_root=tmp_path,
        denylist=[],
    )
    assert any("not authorized" in err and "rule-7-approved" in err for err in errors)
    assert not any("Rule 7 exception declared and authorized" in msg for msg in info)

    # Rule 7 exception authorized via rule-7-approved label bypasses phase/gating checks
    # but STILL enforces portability denylist
    leaked_file = tmp_path / "README.md"
    leaked_file.write_text("Owner handle: forbidden-corp-handle\n", encoding="utf-8")
    errors, info = check_pr_governance.evaluate_pr_governance(
        body=_make_pr_body([], extra="<!-- rule-7-exception: Approved cross-cutting refactor -->"),
        changed_files=["README.md"],
        repo_root=tmp_path,
        denylist=["forbidden-corp-handle"],
        pr_labels=["rule-7-approved"],
    )
    assert any("Rule 7 exception declared and authorized via label 'rule-7-approved'" in msg for msg in info)
    assert len(errors) == 1
    assert "Portability violation (Rule 6)" in errors[0]

    # Rule 7 exception authorized via ALLOWED_RULE7_BOTS passes without label
    errors, info = check_pr_governance.evaluate_pr_governance(
        body=_make_pr_body([], extra="<!-- rule-7-exception: Automated Fleet Sync -->"),
        changed_files=["README.md"],
        repo_root=tmp_path,
        denylist=[],
        pr_author="fleet-sync[bot]",
        allowed_rule7_bots=["fleet-sync[bot]"],
    )
    assert errors == []
    assert any("authorized bot 'fleet-sync[bot]'" in msg for msg in info)


def test_pr_governance_workflow_and_copier_contract() -> None:
    workflow = (REPO_ROOT / ".github/workflows/pr-governance.yml").read_text(encoding="utf-8")
    assert "pull_request:" in workflow
    assert "edited" in workflow
    assert "labeled" in workflow
    assert "unlabeled" in workflow
    assert "contents: read" in workflow
    assert "pull-requests: read" in workflow
    assert "scripts/check_pr_governance.py" in workflow
    assert "--verify-gating-pr" in workflow
    assert "vars.PORTABILITY_DENYLIST" in workflow
    # Ensure PR body, author, and labels are passed via env rather than interpolated directly into run shell
    assert "PR_BODY: ${{ github.event.pull_request.body }}" in workflow
    assert "PR_AUTHOR: ${{ github.event.pull_request.user.login }}" in workflow
    assert "PR_LABELS: ${{ join(github.event.pull_request.labels.*.name, ',') }}" in workflow
    assert "ALLOWED_DEPENDENCY_BOTS: ${{ vars.ALLOWED_DEPENDENCY_BOTS }}" in workflow
    assert "ALLOWED_RULE7_BOTS: ${{ vars.ALLOWED_RULE7_BOTS }}" in workflow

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


def test_parse_allowed_bots_defaults_override_and_opt_out() -> None:
    assert check_pr_governance.parse_allowed_bots(None) == ["dependabot[bot]"]
    assert check_pr_governance.parse_allowed_bots("") == ["dependabot[bot]"]
    assert check_pr_governance.parse_allowed_bots("   ") == ["dependabot[bot]"]
    assert check_pr_governance.parse_allowed_bots("none") == []
    assert check_pr_governance.parse_allowed_bots("NONE") == []
    assert check_pr_governance.parse_allowed_bots("dependabot[bot], custom-bot[bot]") == [
        "dependabot[bot]",
        "custom-bot[bot]",
    ]


def test_dependabot_allowlist_passes_recognized_manifests(tmp_path: Path) -> None:
    allowed_paths = [
        ".github/workflows/verify.yml",
        ".github/dependabot.yml",
        "requirements.txt",
        "services/api/requirements-dev.txt",
        "pyproject.toml",
        "Dockerfile",
        "services/api/app.Dockerfile",
        "infra/envs/dev/versions.tf",
        "infra/envs/dev/.terraform.lock.hcl",
        "package.json",
        "package-lock.json",
    ]
    errors, info = check_pr_governance.evaluate_pr_governance(
        body="Bumps actions/checkout from 6 to 7.",
        changed_files=allowed_paths,
        repo_root=tmp_path,
        denylist=[],
        verify_gating_pr=True,
        pr_author="dependabot[bot]",
    )
    assert errors == []
    assert any("Allowed dependency bot PR author: dependabot[bot]" in msg for msg in info)


def test_dependabot_allowlist_blocks_disallowed_paths(tmp_path: Path) -> None:
    for disallowed in [
        "AGENTS.md",
        "scripts/verify.py",
        ".gemini/hooks.json",
        "docs/SECURITY_CONTROLS.md",
        ".github/workflows/evil.sh",
        "../requirements.txt",
    ]:
        errors, _ = check_pr_governance.evaluate_pr_governance(
            body="Bumps dependency",
            changed_files=[".github/workflows/verify.yml", disallowed],
            repo_root=tmp_path,
            denylist=[],
            pr_author="dependabot[bot]",
        )
        assert len(errors) == 1
        assert disallowed in errors[0]


def test_dependabot_allowlist_still_enforces_portability_denylist(tmp_path: Path) -> None:
    wf_dir = tmp_path / ".github" / "workflows"
    wf_dir.mkdir(parents=True)
    wf_file = wf_dir / "verify.yml"
    wf_file.write_text("name: forbidden-corp-handle workflow\n", encoding="utf-8")

    errors, info = check_pr_governance.evaluate_pr_governance(
        body="Bumps actions/checkout",
        changed_files=[".github/workflows/verify.yml"],
        repo_root=tmp_path,
        denylist=["forbidden-corp-handle"],
        pr_author="dependabot[bot]",
    )
    assert any("Allowed dependency bot PR author: dependabot[bot]" in msg for msg in info)
    assert len(errors) == 1
    assert "Portability violation (Rule 6)" in errors[0]


def test_dependabot_opt_out_and_non_allowlisted_authors_require_phases(tmp_path: Path) -> None:
    # Opting out via ALLOWED_DEPENDENCY_BOTS=none forces dependabot[bot] through normal Phase 1-4 checks
    errors, _ = check_pr_governance.evaluate_pr_governance(
        body="Bumps actions/checkout",
        changed_files=[".github/workflows/verify.yml"],
        repo_root=tmp_path,
        denylist=[],
        pr_author="dependabot[bot]",
        allowed_bots=check_pr_governance.parse_allowed_bots("none"),
    )
    assert any("Slice Phase checkbox" in err for err in errors)

    # Non-allowlisted bots or human contributors still require Phase 1-4 checkboxes
    for author in ("renovate[bot]", "platform-engineer"):
        errors, _ = check_pr_governance.evaluate_pr_governance(
            body="Bumps actions/checkout",
            changed_files=[".github/workflows/verify.yml"],
            repo_root=tmp_path,
            denylist=[],
            pr_author=author,
        )
        assert any("Slice Phase checkbox" in err for err in errors)


def test_phase4_allows_example_contracts_under_runtime_prefixes_but_blocks_code() -> None:
    allowed_errors = check_pr_governance.validate_phase_paths(
        4,
        [
            "specs/capabilities/demo.md",
            "docs/SECURITY_CONTROLS.md",
            "infra/envs/prod/terraform.tfvars.example",
            "app/.env.example",
            "src/openapi.yaml",
        ],
    )
    assert allowed_errors == []

    blocked_errors = check_pr_governance.validate_phase_paths(
        4,
        [
            "specs/capabilities/demo.md",
            "infra/envs/prod/terraform.tfvars.example",
            "infra/envs/prod/main.tf",
            "app/main.py",
        ],
    )
    assert len(blocked_errors) == 1
    assert "infra/envs/prod/main.tf" in blocked_errors[0]
    assert "app/main.py" in blocked_errors[0]
    assert "terraform.tfvars.example" not in blocked_errors[0]


def test_pr_governance_workflow_executes_trusted_base_branch_script() -> None:
    wf = (REPO_ROOT / ".github" / "workflows" / "pr-governance.yml").read_text(encoding="utf-8")
    assert "persist-credentials: false" in wf
    assert "BASE_REF: ${{ github.event.pull_request.base.ref }}" in wf
    assert "contents/scripts/check_pr_governance.py?ref=${BASE_REF}" in wf
    assert "python3 /tmp/check_pr_governance.py" in wf
    assert "python3 scripts/check_pr_governance.py" not in wf


def test_phase4_accepts_architecture_doc() -> None:
    assert check_pr_governance.is_phase4_baseline_file("docs/ARCHITECTURE.md")
    assert (REPO_ROOT / "docs" / "ARCHITECTURE.md").is_file()
    assert "docs/ARCHITECTURE.md" in (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "docs/ARCHITECTURE.md" in (
        REPO_ROOT / ".github" / "pull_request_template.md"
    ).read_text(encoding="utf-8")
    errors = check_pr_governance.validate_phase_paths(4, ["docs/ARCHITECTURE.md"])
    assert errors == []


def test_local_preflight_phase_mode_validates_paths_and_portability(tmp_path: Path, capsys) -> None:
    app_file = tmp_path / "app" / "main.py"
    app_file.parent.mkdir(parents=True)
    app_file.write_text("VALUE = 'clean'\n", encoding="utf-8")

    rc_ok = check_pr_governance.main(
        ["--phase", "2", "--repo-root", str(tmp_path), "--changed-file", "app/main.py"]
    )
    assert rc_ok == 0
    assert "[PASS] Local PR governance pre-flight succeeded." in capsys.readouterr().out

    # Phase 2 must reject tests/integration/ files in pre-flight mode
    rc_bad_phase = check_pr_governance.main(
        [
            "--phase",
            "2",
            "--repo-root",
            str(tmp_path),
            "--changed-file",
            "tests/integration/test_demo_e2e.py",
        ]
    )
    assert rc_bad_phase == 1
    assert "tests/integration/test_demo_e2e.py" in capsys.readouterr().err

    # Rule 6 portability denylist is still enforced in local pre-flight mode
    app_file.write_text("OWNER = 'forbidden-corp-handle'\n", encoding="utf-8")
    rc_bad_portability = check_pr_governance.main(
        [
            "--phase",
            "2",
            "--repo-root",
            str(tmp_path),
            "--changed-file",
            "app/main.py",
            "--denylist",
            "forbidden-corp-handle",
        ]
    )
    assert rc_bad_portability == 1
    assert "Portability violation (Rule 6)" in capsys.readouterr().err


def test_discover_changed_files_from_git_fails_closed_on_invalid_ref(tmp_path: Path) -> None:
    rc = check_pr_governance.main(
        ["--phase", "2", "--repo-root", str(tmp_path), "--git-diff-base", "nonexistent-ref"]
    )
    assert rc == 1




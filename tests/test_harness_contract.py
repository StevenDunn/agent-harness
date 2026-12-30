"""Unit tests for the root engineering contract, PR template, Copier config, and verify.py helpers."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_verify_module():
    spec = importlib.util.spec_from_file_location("verify", REPO_ROOT / "scripts" / "verify.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_agents_contract_rules_and_symlinks() -> None:
    agents_path = REPO_ROOT / "AGENTS.md"
    assert agents_path.is_file()
    text = agents_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    assert len(lines) < 150, f"AGENTS.md exceeds 150-line budget ({len(lines)} lines)"

    for expected in (
        "1. **Plan Before Edit:**",
        "2. **Spec & ADR Discipline:**",
        "3. **Fail-Closed Verification:**",
        "4. **Least Privilege, Tagging & Safety:**",
        "5. **Draft Pull Requests:**",
        "6. **Portability & No Hardcoded Personal Identity:**",
        "7. **Vertical Slices Only (Parallel by Default):**",
        "concurrently by default",
        "8. **Phased, Gated PR Cadence:**",
        "PR 1 — Preamble:",
        "Why / Motivation",
        "PR 2 — Implementation + File/Function-Scoped Tests:",
        "PR 3 — Higher-Scope Tests:",
        "PR 4 — Contracts & Living Baseline:",
        "docs/SECURITY_CONTROLS.md",
        "specs/capabilities/<slice>.md",
        "specs/changes/archive/",
    ):
        assert expected in text, f"Missing expected contract section: {expected}"

    for link_name in ("CLAUDE.md", "GEMINI.md"):
        link_path = REPO_ROOT / link_name
        assert link_path.is_symlink(), f"{link_name} must be a symlink"
        assert link_path.readlink() == Path("AGENTS.md")


def test_pr_template_declares_all_four_phases() -> None:
    template_path = REPO_ROOT / ".github" / "pull_request_template.md"
    assert template_path.is_file()
    text = template_path.read_text(encoding="utf-8")

    for required in (
        "## Why / Motivation",
        "Gating PR",
        "Phase 1 — Preamble:",
        "Phase 2 — Implementation + File/Function-Scoped Tests:",
        "Phase 3 — Higher-Scope Tests:",
        "Phase 4 — Contracts & Living Baseline:",
        "specs/changes/archive/",
        "docs/SECURITY_CONTROLS.md",
        "python3 scripts/verify.py",
    ):
        assert required in text, f"PR template missing: {required}"


def _load_check_command_module():
    spec = importlib.util.spec_from_file_location("check_command", REPO_ROOT / "scripts" / "check_command.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_agent_hooks_json_and_command_parity() -> None:
    gemini = json.loads((REPO_ROOT / ".gemini" / "hooks.json").read_text(encoding="utf-8"))
    claude = json.loads((REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))

    gemini_cmd = gemini["hooks"]["PreToolUse"][0]["command"]
    claude_cmd = claude["hooks"]["PreToolUse"][0]["hooks"][0]["command"]

    assert gemini_cmd == "python3 scripts/check_command.py --gemini"
    assert claude_cmd == "python3 scripts/check_command.py --claude"

    gemini_post = gemini["hooks"]["PostToolUse"][0]["command"]
    claude_post = claude["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
    assert gemini_post == "python3 scripts/verify.py --scope hook"
    assert claude_post == "python3 scripts/verify.py --scope hook"

    deny_rules = claude["permissions"]["deny"]
    for prefix in (
        "Bash(terraform apply -auto-approve*)",
        "Bash(terraform destroy -auto-approve*)",
        "Bash(aws iam create-access-key*)",
        "Bash(aws organizations close-account*)",
        "Bash(rm -rf /*)",
        "Bash(gh *rule-7-approved*)",
    ):
        assert prefix in deny_rules


def test_check_command_blocks_regex_variants_and_allows_safe_commands() -> None:
    checker = _load_check_command_module()

    blocked = [
        "terraform apply -auto-approve",
        "terraform destroy -auto-approve",
        "terraform -chdir=infra/envs/dev apply -auto-approve",
        "terraform -chdir=infra/envs/prod destroy --auto-approve=true",
        "terraform apply \\\n  -auto-approve",
        "tofu -chdir=infra/envs/dev apply -auto-approve",
        'TF_CLI_ARGS_apply="-auto-approve" terraform apply',
        "TF_CLI_ARGS_destroy=-auto-approve terraform destroy",
        "TF_CLI_ARGS=--auto-approve terraform apply",
        "rm -rf /",
        "rm -fr /",
        "rm -rf /*",
        "rm -rf / --no-preserve-root",
        "aws iam create-access-key",
        "aws --profile prod iam create-access-key --user-name bot",
        "aws iam \\\n  create-access-key",
        "aws organizations close-account --account-id 123456789012",
        "aws --region us-east-1 organizations close-account",
        "gh pr edit 42 --add-label rule-7-approved",
        "gh pr edit 42 \\\n  --add-label rule-7-approved",
        "gh pr edit 42 --add-label 'docs,rule-7-approved'",
        "gh pr create --draft --label rule-7-approved",
        "gh issue edit 42 --add-label rule-7-approved",
        "gh api repos/org/repo/issues/42/labels -f labels[]=rule-7-approved",
    ]
    for cmd in blocked:
        assert checker.find_violation(cmd) is not None, f"Expected command to be blocked: {cmd}"

    allowed = [
        "terraform plan -out=tfplan",
        "terraform -chdir=infra/envs/dev apply tfplan",
        "tofu validate",
        "rm -rf /tmp/scratch",
        "rm -rf ./build",
        "aws iam list-access-keys",
        "aws organizations list-accounts",
        "python3 scripts/verify.py --scope all",
        "gh pr edit 42 --add-label documentation",
        "gh pr list --label rule-7-approved",
    ]
    for cmd in allowed:
        assert checker.find_violation(cmd) is None, f"Expected safe command to be allowed: {cmd}"

    assert checker.extract_command("gemini", {"TOOL_INPUT": "echo hi"}, "") == "echo hi"
    assert checker.extract_command("claude", {}, '{"tool_input": {"command": "echo hi"}}') == "echo hi"
    assert checker.extract_command("claude", {}, "") == ""


def test_verify_blocks_dockerfile_root_group_and_github_token_prefixes(tmp_path: Path, monkeypatch) -> None:
    verify_mod = _load_verify_module()
    monkeypatch.chdir(tmp_path)
    digest = "a" * 64
    (tmp_path / ".dockerignore").write_text(".git\n", encoding="utf-8")

    for bad_user in ("USER root:root", "USER root # comment", "USER 0:0 # root"):
        (tmp_path / "Dockerfile").write_text(
            f"FROM gcr.io/distroless/python3-debian12@sha256:{digest}\n{bad_user}\n",
            encoding="utf-8",
        )
        errors = verify_mod.validate_dockerfile()
        assert any("must not run as root" in err for err in errors), (
            f"Expected {bad_user!r} to be rejected, got {errors}"
        )

    # Verify all GitHub token prefixes (ghp_, gho_, ghu_, ghs_, ghr_) trigger scan_secrets
    (tmp_path / "Dockerfile").unlink()
    for prefix in ("ghp_", "gho_", "ghu_", "ghs_", "ghr_"):
        token_file = tmp_path / f"{prefix}sample.txt"
        token_file.write_text(f"TOKEN={prefix}{'A' * 36}\n", encoding="utf-8")
        secret_errors = verify_mod.scan_secrets()
        assert any(f"{prefix}sample.txt:1" in err for err in secret_errors), (
            f"Expected {prefix} token to be detected"
        )
        token_file.unlink()


def test_copier_configuration_exclusions_and_templates() -> None:
    copier_text = (REPO_ROOT / "copier.yaml").read_text(encoding="utf-8")
    for expected in (
        "_preserve_symlinks: true",
        '"copier.yaml"',
        '"/specs/changes/"',
        '"/specs/capabilities/"',
        '"/tests/"',
        '"/docs/ARCHITECTURE.md"',
        '"/docs/adr/ADR-*.md"',
        '"!/docs/adr/ADR-0001-harness.md"',
        '".gitignore"',
        '"README.md"',
        '"docs/adr/INDEX.md"',
        '"docs/SECURITY_CONTROLS.md"',
        '".github/workflows/higher-scope-tests.yml"',
    ):
        assert expected in copier_text, f"copier.yaml missing setting: {expected}"

    answers_tpl = REPO_ROOT / "{{_copier_conf.answers_file}}.jinja"
    assert answers_tpl.is_file()
    assert "{{ _copier_answers|to_nice_yaml -}}" in answers_tpl.read_text(encoding="utf-8")

    adr_index_tpl = REPO_ROOT / "docs" / "adr" / "INDEX.md.jinja"
    assert adr_index_tpl.is_file()
    adr_index_text = adr_index_tpl.read_text(encoding="utf-8")
    assert "ADR-0001-harness.md" in adr_index_text
    assert "ADR-0002" not in adr_index_text
    assert "ADR-0004" not in adr_index_text


def test_starter_gitignore_ignores_secrets_and_caches_but_keeps_examples() -> None:
    assert (REPO_ROOT / ".gitignore").is_file()

    must_ignore = [
        ".env",
        ".env.local",
        "terraform.tfvars",
        "infra/envs/dev/terraform.tfvars",
        "terraform.tfstate",
        ".terraform/providers",
        "tfplan",
        ".pytest_cache/v/cache/nodeids",
        "scripts/__pycache__/verify.cpython-312.pyc",
        ".venv/bin/python",
        "trivy.sarif",
        "sbom.cdx.json",
        ".DS_Store",
    ]
    for path in must_ignore:
        rc = subprocess.run(
            ["git", "check-ignore", "--no-index", "-q", path],
            cwd=REPO_ROOT,
        ).returncode
        assert rc == 0, f"Expected .gitignore to ignore {path}"

    must_track = [
        ".env.example",
        "terraform.tfvars.example",
        "infra/envs/dev/terraform.tfvars.example",
    ]
    for path in must_track:
        rc = subprocess.run(
            ["git", "check-ignore", "--no-index", "-q", path],
            cwd=REPO_ROOT,
        ).returncode
        assert rc == 1, f"Expected .gitignore NOT to ignore {path}"


def test_higher_scope_workflow_invokes_integration_scope() -> None:
    wf_path = REPO_ROOT / ".github" / "workflows" / "higher-scope-tests.yml"
    assert wf_path.is_file()
    text = wf_path.read_text(encoding="utf-8")
    assert "python3 scripts/verify.py --scope integration" in text
    assert "contents: read" in text


def test_template_test_workflow_contract() -> None:
    wf_path = REPO_ROOT / ".github" / "workflows" / "template-test.yml"
    assert wf_path.is_file()
    text = wf_path.read_text(encoding="utf-8")
    assert "contents: read" in text
    assert "fetch-depth: 0" in text
    assert "copier==9." in text
    assert "pytest -v -m copier tests/integration/" in text

    copier_text = (REPO_ROOT / "copier.yaml").read_text(encoding="utf-8")
    assert '".github/workflows/template-test.yml"' in copier_text


def test_gitleaks_gate_and_ci_installation() -> None:
    verify_text = (REPO_ROOT / "scripts" / "verify.py").read_text(encoding="utf-8")
    for token in (
        'shutil.which("gitleaks")',
        '"Gitleaks Secret Scan"',
        '"--no-banner"',
        '"--redact"',
        '"--exit-code"',
    ):
        assert token in verify_text, f"scripts/verify.py missing Gitleaks setting: {token}"

    wf_text = (REPO_ROOT / ".github" / "workflows" / "verify.yml").read_text(encoding="utf-8")
    assert "gitleaks_8.30.1_linux_x64.tar.gz" in wf_text
    assert "/usr/local/bin/gitleaks" in wf_text


def test_parse_args_scope_modes() -> None:
    verify = _load_verify_module()
    assert verify.parse_args([]).scope == "unit"
    assert verify.parse_args(["--scope", "hook"]).scope == "hook"
    assert verify.parse_args(["--scope", "unit"]).scope == "unit"
    assert verify.parse_args(["--scope", "integration"]).scope == "integration"
    assert verify.parse_args(["--scope", "all"]).scope == "all"


def test_discover_unit_and_higher_scope_tests(tmp_path: Path) -> None:
    verify = _load_verify_module()
    tests_dir = tmp_path / "tests"
    (tests_dir / "unit").mkdir(parents=True)
    (tests_dir / "integration").mkdir(parents=True)
    (tests_dir / "e2e").mkdir(parents=True)
    (tests_dir / "security").mkdir(parents=True)

    (tests_dir / "test_root.py").write_text("", encoding="utf-8")
    (tests_dir / "unit" / "helper_test.py").write_text("", encoding="utf-8")
    (tests_dir / "conftest.py").write_text("", encoding="utf-8")
    (tests_dir / "integration" / "test_api.py").write_text("", encoding="utf-8")
    (tests_dir / "e2e" / "helpers.py").write_text("", encoding="utf-8")  # not a test file
    (tests_dir / "security" / "auth_test.py").write_text("", encoding="utf-8")

    unit_files = verify.discover_unit_tests(tests_dir)
    assert unit_files == [
        tests_dir / "test_root.py",
        tests_dir / "unit" / "helper_test.py",
    ]

    higher_dirs = verify.discover_higher_scope_dirs(tests_dir)
    assert higher_dirs == [
        tests_dir / "integration",
        tests_dir / "security",
    ]


def test_scan_secrets_detects_synthetic_tokens(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    verify = _load_verify_module()
    monkeypatch.chdir(tmp_path)

    (tmp_path / "clean.txt").write_text("safe configuration\n", encoding="utf-8")
    assert verify.scan_secrets() == []

    synthetic_aws_key = "AKIA" + "0123456789ABCDEF"
    synthetic_gh_pat = "ghp_" + "a" * 36
    (tmp_path / "leak.env").write_text(f"KEY={synthetic_aws_key}\nTOKEN={synthetic_gh_pat}\n", encoding="utf-8")

    hits = verify.scan_secrets()
    assert len(hits) == 2


def test_validate_json_configs_checks_syntax(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    verify = _load_verify_module()
    monkeypatch.chdir(tmp_path)

    # Missing config files are skipped cleanly
    assert verify.validate_json_configs() == []

    (tmp_path / ".gemini").mkdir()
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".gemini" / "hooks.json").write_text('{"hooks": {}}\n', encoding="utf-8")
    (tmp_path / ".claude" / "settings.json").write_text('{"hooks": {}}\n', encoding="utf-8")
    assert verify.validate_json_configs() == []

    (tmp_path / ".gemini" / "hooks.json").write_text("i{}\n", encoding="utf-8")
    errors = verify.validate_json_configs()
    assert len(errors) == 1
    assert ".gemini/hooks.json" in errors[0]


def test_validate_dockerfile_enforces_hardening(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    verify = _load_verify_module()
    monkeypatch.chdir(tmp_path)

    # No Dockerfile -> no errors
    assert verify.validate_dockerfile() == []

    # Missing .dockerignore and missing USER -> fails closed
    (tmp_path / "Dockerfile").write_text("FROM python:3.12-slim\nCMD [\"python\"]\n", encoding="utf-8")
    errors = verify.validate_dockerfile()
    assert any(".dockerignore" in err for err in errors)
    assert any("non-root USER" in err for err in errors)

    # Explicit root user -> fails closed
    (tmp_path / ".dockerignore").write_text(".git\n", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text("FROM python:3.12-slim\nUSER root\n", encoding="utf-8")
    errors = verify.validate_dockerfile()
    assert any("must not run as root" in err for err in errors)

    # Multi-stage Dockerfile with @sha256-pinned images and non-root final stage -> passes
    digest = "0" * 64
    (tmp_path / "Dockerfile").write_text(
        f"FROM python:3.12-slim@sha256:{digest} AS builder\nUSER root\n"
        f"FROM gcr.io/distroless/python3-debian12@sha256:{digest}\nUSER 65532:65532\n",
        encoding="utf-8",
    )
    assert verify.validate_dockerfile() == []


def test_run_cmd_handles_missing_binary_and_strict_tools_env(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    verify = _load_verify_module()

    assert verify.run_cmd("Missing CLI", ["definitely-not-a-real-binary-xyz"]) is False
    captured = capsys.readouterr()
    assert "required binary 'definitely-not-a-real-binary-xyz' not found on PATH" in captured.err

    monkeypatch.delenv("VERIFY_STRICT_TOOLS", raising=False)
    assert verify.is_strict_tools() is False
    monkeypatch.setenv("VERIFY_STRICT_TOOLS", "true")
    assert verify.is_strict_tools() is True

    wf_text = (REPO_ROOT / ".github" / "workflows" / "verify.yml").read_text(encoding="utf-8")
    assert 'VERIFY_STRICT_TOOLS: "true"' in wf_text


def test_discover_terraform_roots_includes_bootstrap_and_envs_excludes_modules(
    tmp_path: Path,
) -> None:
    verify = _load_verify_module()

    infra = tmp_path / "infra"
    for rel in (
        "bootstrap/main.tf",
        "envs/dev/main.tf",
        "envs/prod/main.tf",
        "modules/github_repository/main.tf",
    ):
        target = infra / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('terraform { required_version = ">= 1.5.0" }\n', encoding="utf-8")

    roots = [p.relative_to(tmp_path).as_posix() for p in verify.discover_terraform_roots(infra)]
    assert roots == ["infra/bootstrap", "infra/envs/dev", "infra/envs/prod"]

    # Flat infra/*.tf layout is also discovered
    flat = tmp_path / "flat_infra"
    flat.mkdir()
    (flat / "main.tf").write_text('terraform { required_version = ">= 1.5.0" }\n', encoding="utf-8")
    assert [p.relative_to(tmp_path).as_posix() for p in verify.discover_terraform_roots(flat)] == [
        "flat_infra"
    ]


def test_readme_documents_harness_toml_and_skip_if_exists_parity() -> None:
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "### Customizing Verification (`.harness.toml`)" in readme
    assert "[[verify.extra_gates]]" in readme
    for expected in (".harness.toml", ".github/workflows/terraform.yml"):
        assert f"`{expected}`" in readme, f"README.md missing _skip_if_exists entry: {expected}"


def test_readme_quick_start_precedes_structure_and_markdown_links_resolve() -> None:
    import re

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "## Quick Start" in readme
    assert "## Repository Structure" in readme
    assert readme.index("## Quick Start") < readme.index("## Repository Structure")

    link_re = re.compile(r"\[[^\]]+\]\(([^)#\s]+)")
    broken: list[str] = []
    for md in sorted(REPO_ROOT.rglob("*.md")):
        if any(part in {".git", "archive"} for part in md.parts):
            continue
        for match in link_re.finditer(md.read_text(encoding="utf-8")):
            target = match.group(1)
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            if not (md.parent / target).resolve().exists():
                broken.append(f"{md.relative_to(REPO_ROOT).as_posix()} -> {target}")
    assert broken == [], f"Broken relative Markdown link(s): {broken}"


def test_verify_workflow_smart_terraform_path_skip_contract() -> None:
    wf = (REPO_ROOT / ".github" / "workflows" / "verify.yml").read_text(encoding="utf-8")
    # Must NOT use on.pull_request.paths: (would leave required check pending on docs-only PRs)
    assert "\n    paths:" not in wf
    assert "fetch-depth: ${{ github.event_name == 'pull_request' && 0 || 1 }}" in wf
    assert 'git diff --name-only "${{ github.event.pull_request.base.sha }}...HEAD"' in wf
    assert "python3 scripts/verify.py --skip-terraform" in wf
    assert "path: ~/.tflint.d/plugins" in wf
    assert "GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}" in wf





"""Higher-scope E2E smoke tests exercising real `copier copy` and `copier update` against this template."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

pytestmark = [
    pytest.mark.copier,
    pytest.mark.skipif(
        shutil.which("copier") is None,
        reason="copier CLI not installed on PATH (enforced in .github/workflows/template-test.yml)",
    ),
]


def _run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    assert proc.returncode == 0, (
        f"Command failed ({proc.returncode}): {' '.join(cmd)}\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    return proc


def test_copier_copy_with_terraform_enabled(tmp_path: Path) -> None:
    dst = tmp_path / "smoke-tf"
    _run(
        [
            "copier",
            "copy",
            "--defaults",
            "--vcs-ref=HEAD",
            "-d",
            "project_name=smoke-tf",
            "-d",
            "include_terraform=true",
            str(REPO_ROOT),
            str(dst),
        ],
        cwd=tmp_path,
    )

    # Required rendered & copied files
    answers = (dst / ".copier-answers.yml").read_text(encoding="utf-8")
    assert "project_name: smoke-tf" in answers

    assert (dst / "AGENTS.md").is_file()
    assert "Parallel by Default" in (dst / "AGENTS.md").read_text(encoding="utf-8")
    for link_name in ("CLAUDE.md", "GEMINI.md"):
        link_path = dst / link_name
        assert link_path.is_symlink(), f"{link_name} must remain a symlink"
        assert link_path.readlink() == Path("AGENTS.md")

    for required in (
        ".gitignore",
        ".gemini/hooks.json",
        ".claude/settings.json",
        ".githooks/pre-commit",
        ".githooks/pre-push",
        ".devcontainer/devcontainer.json",
        ".github/pull_request_template.md",
        ".github/dependabot.yml",
        ".github/CODEOWNERS",
        ".github/workflows/verify.yml",
        ".github/workflows/higher-scope-tests.yml",
        ".github/workflows/pr-governance.yml",
        ".github/workflows/terraform.yml",
        "mise.toml",
        "ruff.toml",
        ".harness.toml",
        "scripts/_harness_constants.py",
        "scripts/check_command.py",
        "scripts/check_pr_governance.py",
        "scripts/scaffold.py",
        "scripts/verify.py",
        "docs/adr/ADR-0001-harness.md",
        "docs/contracts/github-main-ruleset.json",
        "skills/terraform-guardrails/SKILL.md",
        "skills/python-fastapi-guardrails/SKILL.md",
        "skills/container-supply-chain-guardrails/SKILL.md",
    ):
        assert (dst / required).is_file(), f"Missing expected copied file: {required}"

    assert (dst / "scripts" / "scaffold.py").stat().st_mode & 0o111, (
        "Copied scripts/scaffold.py must be executable"
    )

    for hook_name in ("pre-commit", "pre-push"):
        assert (dst / ".githooks" / hook_name).stat().st_mode & 0o111, (
            f"Copied Git hook must be executable: .githooks/{hook_name}"
        )

    dependabot_lines = [
        line.strip()
        for line in (dst / ".github" / "dependabot.yml").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert '- package-ecosystem: "github-actions"' in dependabot_lines
    assert not any('package-ecosystem: "pip"' in line for line in dependabot_lines)

    # Rendered sibling .jinja files
    adr_index = (dst / "docs" / "adr" / "INDEX.md").read_text(encoding="utf-8")
    assert "ADR-0001-harness.md" in adr_index
    assert "ADR-0002" not in adr_index
    assert "ADR-0004" not in adr_index

    sec_controls = (dst / "docs" / "SECURITY_CONTROLS.md").read_text(encoding="utf-8")
    assert "smoke-tf" in sec_controls

    mise_tf = tomllib.loads((dst / "mise.toml").read_text(encoding="utf-8"))
    assert "terraform" in mise_tf["tools"]
    assert "tflint" in mise_tf["tools"]
    for task_name in ("doctor", "new-slice", "new-adr", "check-pr"):
        assert task_name in mise_tf["tasks"]

    dev_tf = json.loads((dst / ".devcontainer" / "devcontainer.json").read_text(encoding="utf-8"))
    assert dev_tf["name"] == "smoke-tf"
    assert dev_tf["remoteUser"] == "vscode"
    assert "hashicorp.terraform" in dev_tf["customizations"]["vscode"]["extensions"]

    tf_wf = (dst / ".github" / "workflows" / "terraform.yml").read_text(encoding="utf-8")
    assert "vars.AWS_PLAN_ROLE_ARN" in tf_wf
    assert "vars.AWS_APPLY_ROLE_ARN" in tf_wf
    assert "smoke-tf/prod/terraform.tfstate" in tf_wf
    assert "us-east-2" in tf_wf

    readme_tf = (dst / "README.md").read_text(encoding="utf-8")
    assert "# smoke-tf" in readme_tf
    assert "## Terraform (`infra/`)" in readme_tf
    assert "`us-east-2`" in readme_tf
    assert "fleet-sync.yml" not in readme_tf

    # Excluded template-only files must not leak
    for forbidden_file in (
        "copier.yaml",
        "pytest.ini",
        "README.md.jinja",
        ".github/workflows/template-test.yml",
        ".github/workflows/fleet-sync.yml",
        ".github/workflows/terraform.yml.jinja",
        "scripts/fleet_sync.py",
        "docs/ARCHITECTURE.md",
        "docs/runbooks/fleet-copier-sync.md",
        "docs/adr/ADR-0002-copier-template-sync.md",
        "docs/adr/ADR-0003-python-docker-security-guardrails.md",
        "docs/adr/ADR-0004-vertical-slices-and-pr-cadence.md",
        "docs/adr/ADR-0005-decoupled-test-scopes.md",
        "docs/adr/ADR-0006-pr-governance-ci.md",
        "docs/adr/ADR-0007-fleet-copier-sync.md",
        "docs/adr/ADR-0008-pinned-toolchain-mise-devcontainer.md",
        "docs/adr/ADR-0009-fast-hook-verification-scope.md",
        "docs/adr/ADR-0010-ci-supply-chain-pinning.md",
        "docs/adr/ADR-0011-editor-agnostic-git-hooks.md",
        "docs/adr/ADR-0012-github-repository-governance-blueprint.md",
        "docs/adr/ADR-0013-parallel-vertical-slices.md",
        "docs/adr/ADR-0014-oidc-plan-apply-role-split.md",
        "docs/adr/ADR-0015-stdlib-only-control-plane.md",
        "docs/adr/ADR-0016-harness-toml-downstream-config.md",
        "docs/adr/INDEX.md.jinja",
        "docs/SECURITY_CONTROLS.md.jinja",
        "mise.toml.jinja",
        ".devcontainer/devcontainer.json.jinja",
        "{{_copier_conf.answers_file}}.jinja",
    ):
        assert not (dst / forbidden_file).exists(), f"Template-only file leaked into generated repo: {forbidden_file}"

    for excluded_dir in ("specs/changes", "specs/capabilities", "tests"):
        target = dst / excluded_dir
        if target.exists():
            leaked = [p.relative_to(dst).as_posix() for p in target.rglob("*") if p.is_file()]
            assert leaked == [], f"Template-only files leaked under {excluded_dir}: {leaked}"

    # Generated project must pass scripts/verify.py (--scope hook and default --scope unit) out of the box
    _run([sys.executable, "scripts/verify.py", "--scope", "hook"], cwd=dst)
    _run([sys.executable, "scripts/verify.py"], cwd=dst)


def test_copier_copy_with_terraform_disabled(tmp_path: Path) -> None:
    dst = tmp_path / "smoke-notf"
    _run(
        [
            "copier",
            "copy",
            "--defaults",
            "--vcs-ref=HEAD",
            "-d",
            "project_name=smoke-notf",
            "-d",
            "include_terraform=false",
            str(REPO_ROOT),
            str(dst),
        ],
        cwd=tmp_path,
    )

    tf_skill_dir = dst / "skills" / "terraform-guardrails"
    if tf_skill_dir.exists():
        assert [p for p in tf_skill_dir.rglob("*") if p.is_file()] == []
    assert not (dst / ".github" / "workflows" / "terraform.yml").exists()
    assert (dst / "skills" / "python-fastapi-guardrails" / "SKILL.md").is_file()
    assert (dst / "skills" / "container-supply-chain-guardrails" / "SKILL.md").is_file()

    readme_notf = (dst / "README.md").read_text(encoding="utf-8")
    assert "# smoke-notf" in readme_notf
    assert "## Terraform" not in readme_notf

    mise_notf = tomllib.loads((dst / "mise.toml").read_text(encoding="utf-8"))
    assert "python" in mise_notf["tools"]
    assert "terraform" not in mise_notf["tools"]
    assert "tflint" not in mise_notf["tools"]

    dev_notf = json.loads((dst / ".devcontainer" / "devcontainer.json").read_text(encoding="utf-8"))
    assert dev_notf["name"] == "smoke-notf"
    assert "hashicorp.terraform" not in dev_notf["customizations"]["vscode"]["extensions"]

    _run([sys.executable, "scripts/verify.py"], cwd=dst)


def test_copier_update_preserves_skip_if_exists_files(tmp_path: Path) -> None:
    dst = tmp_path / "smoke-update"
    _run(
        [
            "copier",
            "copy",
            "--defaults",
            "--vcs-ref=v0.3.0",
            "-d",
            "project_name=smoke-update",
            "-d",
            "include_terraform=true",
            str(REPO_ROOT),
            str(dst),
        ],
        cwd=tmp_path,
    )

    # Initialize git and customize every _skip_if_exists file
    _run(["git", "init"], cwd=dst)
    _run(["git", "config", "user.name", "Smoke Test"], cwd=dst)
    _run(["git", "config", "user.email", "smoke@example.invalid"], cwd=dst)

    custom_readme = "# smoke-update\n\nCustom project README.\n"
    custom_gitignore = "# custom ignore\ncustom.local\n"
    custom_adr_row = "| [ADR-0002](ADR-0002-custom.md) | Accepted | Custom Decision | 2026-12-23 |\n"
    custom_sec_row = "| CUSTOM-01 | App | Custom control | Code | Unit |\n"
    custom_wf_comment = "# custom-cadence-marker\n"
    custom_tf_wf = "name: Custom Terraform Workflow\n"
    custom_mise = '[tools]\npython = "3.12"\nnode = "22"\n'
    custom_devcontainer = '{"name": "smoke-update-custom", "remoteUser": "vscode"}\n'
    custom_ruff = 'target-version = "py312"\nline-length = 100\n'
    custom_harness = '[verify]\nextra_skip_dirs = ["custom_vendor"]\n'
    custom_dependabot = 'version: 2\nupdates:\n  - package-ecosystem: "terraform"\n    directory: "/infra"\n'
    custom_codeowners = "* @example-org/platform-team\n"

    (dst / "README.md").write_text(custom_readme, encoding="utf-8")
    (dst / ".gitignore").write_text(custom_gitignore, encoding="utf-8")
    with (dst / "docs" / "adr" / "INDEX.md").open("a", encoding="utf-8") as fh:
        fh.write(custom_adr_row)
    with (dst / "docs" / "SECURITY_CONTROLS.md").open("a", encoding="utf-8") as fh:
        fh.write(custom_sec_row)
    wf_path = dst / ".github" / "workflows" / "higher-scope-tests.yml"
    wf_path.write_text(custom_wf_comment + wf_path.read_text(encoding="utf-8"), encoding="utf-8")
    (dst / ".github" / "workflows" / "terraform.yml").write_text(custom_tf_wf, encoding="utf-8")
    (dst / ".github" / "dependabot.yml").write_text(custom_dependabot, encoding="utf-8")
    (dst / ".github" / "CODEOWNERS").write_text(custom_codeowners, encoding="utf-8")
    (dst / "mise.toml").write_text(custom_mise, encoding="utf-8")
    (dst / ".devcontainer").mkdir(exist_ok=True)
    (dst / ".devcontainer" / "devcontainer.json").write_text(custom_devcontainer, encoding="utf-8")
    (dst / "ruff.toml").write_text(custom_ruff, encoding="utf-8")
    (dst / ".harness.toml").write_text(custom_harness, encoding="utf-8")

    _run(["git", "add", "-A"], cwd=dst)
    _run(["git", "commit", "-m", "initial commit with downstream customizations"], cwd=dst)

    # Update from v0.3.0 to HEAD
    _run(
        [
            "copier",
            "update",
            "--defaults",
            "--skip-answered",
            "--vcs-ref=HEAD",
            str(dst),
        ],
        cwd=dst,
    )

    # All project-owned customizations must survive copier update intact
    assert (dst / "README.md").read_text(encoding="utf-8") == custom_readme
    assert (dst / ".gitignore").read_text(encoding="utf-8") == custom_gitignore
    assert custom_adr_row in (dst / "docs" / "adr" / "INDEX.md").read_text(encoding="utf-8")
    assert custom_sec_row in (dst / "docs" / "SECURITY_CONTROLS.md").read_text(encoding="utf-8")
    assert custom_wf_comment in wf_path.read_text(encoding="utf-8")
    assert (dst / ".github" / "workflows" / "terraform.yml").read_text(encoding="utf-8") == custom_tf_wf
    assert (dst / ".github" / "dependabot.yml").read_text(encoding="utf-8") == custom_dependabot
    assert (dst / ".github" / "CODEOWNERS").read_text(encoding="utf-8") == custom_codeowners
    assert (dst / "mise.toml").read_text(encoding="utf-8") == custom_mise
    assert (dst / ".devcontainer" / "devcontainer.json").read_text(encoding="utf-8") == custom_devcontainer
    assert (dst / "ruff.toml").read_text(encoding="utf-8") == custom_ruff
    assert (dst / ".harness.toml").read_text(encoding="utf-8") == custom_harness

    # Symlinks preserved & template-only files still excluded
    for link_name in ("CLAUDE.md", "GEMINI.md"):
        assert (dst / link_name).is_symlink()
        assert (dst / link_name).readlink() == Path("AGENTS.md")
    assert (dst / "scripts" / "_harness_constants.py").is_file()
    assert not (dst / ".github" / "workflows" / "template-test.yml").exists()
    assert not (dst / ".github" / "workflows" / "fleet-sync.yml").exists()
    assert not (dst / "scripts" / "fleet_sync.py").exists()
    assert not (dst / "docs" / "ARCHITECTURE.md").exists()
    tests_dir = dst / "tests"
    if tests_dir.exists():
        assert [p for p in tests_dir.rglob("*") if p.is_file()] == []

    _run([sys.executable, "scripts/verify.py"], cwd=dst)

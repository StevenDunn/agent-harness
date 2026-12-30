"""Unit contract tests for the opt-in starter .github/workflows/terraform.yml.jinja template."""

from __future__ import annotations

from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = REPO_ROOT / ".github" / "workflows" / "terraform.yml.jinja"
COPIER = REPO_ROOT / "copier.yaml"

SHA_USES_RE = re.compile(r"^\s*uses:\s*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)?)@([0-9a-f]{40})\b")
ANY_USES_RE = re.compile(r"^\s*uses:\s*\S+")


def test_starter_terraform_workflow_has_sha_pins_timeouts_split_oidc_and_detect_only_drift() -> None:
    text = TEMPLATE.read_text(encoding="utf-8")

    # Every uses: reference must be pinned to a 40-char lowercase hex commit SHA
    uses_lines = [line for line in text.splitlines() if ANY_USES_RE.match(line)]
    assert uses_lines, "Expected uses: references in terraform.yml.jinja"
    for line in uses_lines:
        assert SHA_USES_RE.match(line), f"Action not pinned to 40-char SHA: {line.strip()}"

    # 10-minute timeouts on all 4 jobs + PR cancel-in-progress concurrency + plugin caching
    assert text.count("timeout-minutes: 10") == 4
    assert "cancel-in-progress: ${{ github.event_name == 'pull_request' }}" in text
    assert "TF_PLUGIN_CACHE_DIR" in text
    assert "actions/cache@" in text

    # Split read-only Plan vs write Apply OIDC roles (ADR-0014)
    assert "vars.AWS_PLAN_ROLE_ARN" in text
    assert "vars.AWS_APPLY_ROLE_ARN" in text
    assert "AWS_ACCESS_KEY_ID" not in text
    assert "AWS_SECRET_ACCESS_KEY" not in text

    # Sticky PR plan comment + detect-only drift without apply
    assert "<!-- agent-harness:terraform-plan -->" in text
    drift_section = text.split("  drift:", 1)[1]
    assert "vars.AWS_PLAN_ROLE_ARN" in drift_section
    assert "vars.AWS_APPLY_ROLE_ARN" not in drift_section
    assert " apply " not in drift_section


def test_starter_terraform_workflow_infracost_opt_in_and_hard_cap() -> None:
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "  infracost:" in text
    infracost_section = text.split("  infracost:", 1)[1].split("  apply:", 1)[0]

    assert "vars.ENABLE_INFRACOST == 'true'" in infracost_section
    assert "timeout-minutes: 10" in infracost_section
    assert "infracost/actions/setup@57439dfedd082925ec2ea437469312b772518f17" in infracost_section
    assert "secrets.INFRACOST_API_KEY" in infracost_section
    assert "--behavior=update" in infracost_section
    assert "vars.INFRACOST_MAX_MONTHLY_DIFF" in infracost_section
    assert "diffTotalMonthlyCost" in infracost_section
    assert "aws-actions/configure-aws-credentials" not in infracost_section


def test_starter_terraform_workflow_prod_environment_and_configurable_working_dir() -> None:
    text = TEMPLATE.read_text(encoding="utf-8")

    # Workflow-level env must not hardcode TF_WORKING_DIR or reference vars.*
    workflow_env = text.split("env:", 1)[1].split("jobs:", 1)[0]
    assert "TF_WORKING_DIR" not in workflow_env
    assert "vars." not in workflow_env

    # All 4 jobs declare configurable job-level TF_WORKING_DIR
    assert text.count("TF_WORKING_DIR: ${{ vars.TF_WORKING_DIR || 'infra/envs/prod' }}") == 4

    # Broad infra/** path trigger supports non-envs/ TF_WORKING_DIR roots
    assert text.count('- "infra/**"') == 2
    assert "infra/envs/**" not in text

    # Apply job targets protected GitHub Environment 'prod' (ADR-0014) and writes step summary
    apply_section = text.split("  apply:", 1)[1].split("  drift:", 1)[0]
    assert "environment: prod" in apply_section
    assert "GITHUB_STEP_SUMMARY" in apply_section


def test_copier_yaml_gates_and_protects_starter_terraform_workflow() -> None:
    copier = COPIER.read_text(encoding="utf-8")
    assert (
        "{% if not include_terraform or not include_starter_terraform_workflow %}"
        "/.github/workflows/terraform.yml*{% endif %}"
    ) in copier
    assert "include_starter_terraform_workflow:" in copier
    assert 'when: "{{ include_terraform }}"' in copier
    assert '".github/workflows/terraform.yml"' in copier

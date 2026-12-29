"""Higher-scope E2E tests verifying split Plan/Apply OIDC role contract propagation."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_oidc_split_role_contract_propagates_across_agent_symlinks_and_starter_workflow() -> None:
    # Symlinked agent contracts (CLAUDE.md, GEMINI.md -> AGENTS.md) must expose split OIDC roles
    for contract_name in ("AGENTS.md", "CLAUDE.md", "GEMINI.md"):
        text = (REPO_ROOT / contract_name).read_text(encoding="utf-8")
        assert "AWS_PLAN_ROLE_ARN" in text, f"{contract_name} missing AWS_PLAN_ROLE_ARN"
        assert "AWS_APPLY_ROLE_ARN" in text, f"{contract_name} missing AWS_APPLY_ROLE_ARN"

    # Terraform skill and opt-in starter workflow must stay aligned on split roles and valid claims
    skill = (REPO_ROOT / "skills" / "terraform-guardrails" / "SKILL.md").read_text(encoding="utf-8")
    starter_wf = (REPO_ROOT / ".github" / "workflows" / "terraform.yml.jinja").read_text(encoding="utf-8")
    assert "AWS_PLAN_ROLE_ARN" in skill and "vars.AWS_PLAN_ROLE_ARN" in starter_wf
    assert "AWS_APPLY_ROLE_ARN" in skill and "vars.AWS_APPLY_ROLE_ARN" in starter_wf
    assert "@ORG_ID" not in skill and "@REPO_ID" not in skill
    assert "ReadOnlyAccess" in skill
    assert "explicit `Deny`" in skill
    assert "secretsmanager:GetSecretValue" in skill
    assert "ssm:GetParameter*" in skill
    assert "kms:Decrypt" in skill

    # Subprocess verification gate must succeed cleanly
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "verify.py"), "--scope", "hook"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "[PASS] All deterministic gates succeeded." in proc.stdout

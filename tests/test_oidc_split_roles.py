"""Unit contract tests enforcing split Plan/Apply OIDC roles and valid GitHub OIDC claim docs."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_agents_md_and_skill_codify_split_plan_apply_oidc_roles() -> None:
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "AWS_PLAN_ROLE_ARN" in agents
    assert "AWS_APPLY_ROLE_ARN" in agents

    skill = (REPO_ROOT / "skills" / "terraform-guardrails" / "SKILL.md").read_text(encoding="utf-8")
    assert "AWS_PLAN_ROLE_ARN" in skill
    assert "AWS_APPLY_ROLE_ARN" in skill
    assert "repo:<owner>/<repo>:pull_request" in skill
    assert "repo:<owner>/<repo>:ref:refs/heads/main" in skill
    assert "repo:<owner>/<repo>:environment:<env>" in skill

    # Invalid OIDC sub claim syntax must never reappear
    assert "@ORG_ID" not in skill
    assert "@REPO_ID" not in skill


def test_skill_denies_dataplane_secret_reads_on_plan_role() -> None:
    skill = (REPO_ROOT / "skills" / "terraform-guardrails" / "SKILL.md").read_text(encoding="utf-8")
    assert "ReadOnlyAccess" in skill
    assert "explicit `Deny`" in skill
    assert "secretsmanager:GetSecretValue" in skill
    assert "ssm:GetParameter*" in skill
    assert "kms:Decrypt" in skill


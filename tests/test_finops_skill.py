"""Unit contract tests for FinOps & Cost Hygiene guidance in skills/terraform-guardrails/SKILL.md."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_MD = REPO_ROOT / "skills" / "terraform-guardrails" / "SKILL.md"


def test_terraform_skill_documents_finops_design_phase1_and_account_baseline() -> None:
    text = SKILL_MD.read_text(encoding="utf-8")

    assert "## FinOps & Cost Hygiene" in text
    assert "Gateway VPC Endpoints" in text
    assert "Graviton" in text
    assert "gp3" in text
    assert "retention_in_days" in text
    assert "## Cost Impact" in text
    assert "AWS Budgets" in text
    assert "50%" in text and "80%" in text and "100%" in text
    assert "AWS Cost Anomaly Detection" in text
    assert "Cost Allocation Tags" in text

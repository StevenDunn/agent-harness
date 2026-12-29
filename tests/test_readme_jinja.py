"""Unit tests for the downstream starter README.md.jinja Copier template."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_readme_jinja_exists_and_uses_expected_copier_variables() -> None:
    template = REPO_ROOT / "README.md.jinja"
    assert template.is_file(), "README.md.jinja must exist at repository root"
    text = template.read_text(encoding="utf-8")

    assert "# {{ project_name }}" in text
    assert "{% if include_terraform %}" in text
    assert "{{ aws_region }}" in text
    assert "{% endif %}" in text
    assert "mise install" in text
    assert "mise run setup-hooks" in text
    assert "mise run doctor" in text
    assert "mise run new-slice" in text
    assert "mise run new-adr" in text
    assert "mise run check-pr" in text
    assert "python3 scripts/verify.py" in text
    assert ".harness.toml" in text


def test_readme_jinja_excludes_template_internal_references_and_is_skip_if_exists() -> None:
    text = (REPO_ROOT / "README.md.jinja").read_text(encoding="utf-8")
    for forbidden in (
        "fleet-sync.yml",
        "template-test.yml",
        "scripts/fleet_sync.py",
        "copier.yaml",
        "ADR-0002",
    ):
        assert forbidden not in text, f"README.md.jinja must not leak template-internal reference: {forbidden}"

    copier_text = (REPO_ROOT / "copier.yaml").read_text(encoding="utf-8")
    assert '- "README.md"' in copier_text

"""Unit contract tests enforcing CI workflow hygiene across all GitHub Actions workflows."""

from __future__ import annotations

from pathlib import Path
import re
import tomllib

from _yaml_helpers import load_workflow_yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"


def test_every_workflow_has_10_minute_timeout_and_concurrency() -> None:
    workflows = sorted(WORKFLOWS_DIR.glob("*.yml"))
    assert workflows, "Expected workflow YAML files under .github/workflows/"

    for wf in workflows:
        data = load_workflow_yaml(wf)
        jobs = data.get("jobs") or {}
        assert jobs, f"{wf.name} has no jobs"
        for job_id, job_cfg in jobs.items():
            assert job_cfg.get("timeout-minutes") == 10, (
                f"{wf.name} (job {job_id}) missing timeout-minutes: 10"
            )
        concurrency = data.get("concurrency")
        assert isinstance(concurrency, dict), f"{wf.name} missing concurrency block"
        assert "cancel-in-progress" in concurrency, f"{wf.name} missing cancel-in-progress setting"
        if wf.name != "fleet-sync.yml":
            assert concurrency["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}", (
                f"{wf.name} must cancel superseded PR runs without canceling main pushes"
            )


def test_verify_workflow_pins_tflint_in_lockstep_with_mise_and_caches_plugins() -> None:
    verify_wf = (WORKFLOWS_DIR / "verify.yml").read_text(encoding="utf-8")
    mise = tomllib.loads((REPO_ROOT / "mise.toml").read_text(encoding="utf-8"))
    mise_jinja = (REPO_ROOT / "mise.toml.jinja").read_text(encoding="utf-8")

    tflint_match = re.search(r'tflint_version:\s*"v?([0-9]+\.[0-9]+\.[0-9]+)"', verify_wf)
    assert tflint_match is not None, "verify.yml must explicitly pin tflint_version"
    pinned_tflint = tflint_match.group(1)

    assert mise["tools"]["tflint"] == pinned_tflint
    assert f'tflint = "{pinned_tflint}"' in mise_jinja

    # Pip and Terraform plugin caching must use SHA-pinned actions/cache
    assert "actions/cache@" in verify_wf
    assert "~/.cache/pip" in verify_wf
    assert "TF_PLUGIN_CACHE_DIR" in verify_wf
    assert 'mkdir -p "$TF_PLUGIN_CACHE_DIR"' in verify_wf
    assert "runner.temp" not in verify_wf

    higher_wf = (WORKFLOWS_DIR / "higher-scope-tests.yml").read_text(encoding="utf-8")
    assert "actions/cache@" in higher_wf
    assert "~/.cache/pip" in higher_wf


def test_higher_scope_and_template_workflows_fail_closed() -> None:
    higher = load_workflow_yaml(WORKFLOWS_DIR / "higher-scope-tests.yml")
    higher_steps = higher["jobs"]["higher-scope-tests"]["steps"]
    verify_step = next(s for s in higher_steps if "verify.py --scope integration" in str(s.get("run", "")))
    assert (verify_step.get("env") or {}).get("VERIFY_STRICT_TOOLS") == "true", (
        "higher-scope-tests.yml must set VERIFY_STRICT_TOOLS: 'true' to fail closed in CI"
    )

    template = load_workflow_yaml(WORKFLOWS_DIR / "template-test.yml")
    template_steps = template["jobs"]["template-test"]["steps"]
    install_step = next(s for s in template_steps if "pip install" in str(s.get("run", "")))
    assert "pyyaml==6.0.2" in install_step["run"]
    smoke_step = next(s for s in template_steps if "pytest" in str(s.get("run", "")) and "pip install" not in str(s.get("run", "")))
    assert "[skip]" not in smoke_step["run"], "template-test.yml must fail closed without a skip guard"
    assert "-m copier" in smoke_step["run"]
    assert "tests/integration/" in smoke_step["run"]

    template_text = (WORKFLOWS_DIR / "template-test.yml").read_text(encoding="utf-8")
    assert "actions/cache@" in template_text
    assert "~/.cache/pip" in template_text


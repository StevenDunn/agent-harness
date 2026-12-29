"""Higher-scope E2E tests verifying downstream-propagated CI workflow hygiene invariants."""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys
import tomllib

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"


def test_downstream_propagated_workflows_enforce_ci_hygiene_end_to_end() -> None:
    downstream_workflows = [
        WORKFLOWS_DIR / "verify.yml",
        WORKFLOWS_DIR / "pr-governance.yml",
        WORKFLOWS_DIR / "higher-scope-tests.yml",
        WORKFLOWS_DIR / "terraform.yml.jinja",
    ]
    for wf_path in downstream_workflows:
        text = wf_path.read_text(encoding="utf-8")
        assert "timeout-minutes: 10" in text, f"{wf_path.name} missing timeout-minutes: 10"
        assert "cancel-in-progress: ${{ github.event_name == 'pull_request' }}" in text, (
            f"{wf_path.name} missing PR cancel-in-progress concurrency"
        )
        assert "runner.temp" not in text, (
            f"{wf_path.name} must not use runner.temp in workflow/job env blocks"
        )
        checkout_count = len(re.findall(r"uses:\s*actions/checkout@", text))
        no_persist_count = len(re.findall(r"persist-credentials:\s*false", text))
        assert checkout_count >= 1
        assert no_persist_count == checkout_count, (
            f"{wf_path.name} has {checkout_count} actions/checkout steps but only "
            f"{no_persist_count} 'persist-credentials: false' settings"
        )

    # Verify TFLint lockstep between verify.yml, mise.toml, and mise.toml.jinja
    verify_text = (WORKFLOWS_DIR / "verify.yml").read_text(encoding="utf-8")
    tflint_match = re.search(r'tflint_version:\s*"v?([0-9]+\.[0-9]+\.[0-9]+)"', verify_text)
    assert tflint_match is not None
    pinned = tflint_match.group(1)

    mise_data = tomllib.loads((REPO_ROOT / "mise.toml").read_text(encoding="utf-8"))
    assert mise_data["tools"]["tflint"] == pinned
    assert f'tflint = "{pinned}"' in (REPO_ROOT / "mise.toml.jinja").read_text(encoding="utf-8")

    # Verify higher-scope-tests.yml caches ~/.cache/pip with SHA-pinned actions/cache
    higher_text = (WORKFLOWS_DIR / "higher-scope-tests.yml").read_text(encoding="utf-8")
    assert "actions/cache@" in higher_text
    assert "~/.cache/pip" in higher_text

    # Verify scripts/verify.py --scope hook passes cleanly as a subprocess
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "verify.py"), "--scope", "hook"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "[PASS] All deterministic gates succeeded." in proc.stdout

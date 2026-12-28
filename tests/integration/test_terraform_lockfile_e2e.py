"""Higher-scope black-box subprocess E2E tests for Terraform .terraform.lock.hcl guardrail."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
VERIFY_SCRIPT = REPO_ROOT / "scripts" / "verify.py"


def _seed_repo(root: Path) -> Path:
    (root / "docs" / "adr").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "adr" / "INDEX.md").write_text("# ADRs\n", encoding="utf-8")
    (root / ".gemini").mkdir(exist_ok=True)
    (root / ".claude").mkdir(exist_ok=True)
    (root / ".gemini" / "hooks.json").write_text(
        (REPO_ROOT / ".gemini" / "hooks.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (root / ".claude" / "settings.json").write_text(
        (REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    isolated_bin = root / "isolated-bin"
    isolated_bin.mkdir(exist_ok=True)
    if not (isolated_bin / "python3").exists():
        os.symlink(sys.executable, isolated_bin / "python3")
    return isolated_bin


def _run_verify(cwd: Path, isolated_bin: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PATH"] = str(isolated_bin)
    env["VERIFY_STRICT_TOOLS"] = "false"
    env["GITHUB_ACTIONS"] = "true"
    return subprocess.run(
        [sys.executable, str(VERIFY_SCRIPT)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )


def test_verify_e2e_enforces_terraform_lockfile_on_roots_and_forbids_modules(
    tmp_path: Path,
) -> None:
    isolated_bin = _seed_repo(tmp_path)
    prod = tmp_path / "infra" / "envs" / "prod"
    prod.mkdir(parents=True)
    (prod / "versions.tf").write_text(
        'terraform {\n  required_providers {\n    aws = { source = "hashicorp/aws" }\n  }\n}\n',
        encoding="utf-8",
    )

    # 1) Missing root .terraform.lock.hcl -> fails closed with GHA annotation
    missing = _run_verify(tmp_path, isolated_bin)
    assert missing.returncode == 1
    assert "Terraform lockfile validation failed" in missing.stderr
    assert "missing .terraform.lock.hcl" in missing.stderr
    assert "::error title=Verification Gate Failed::Terraform lockfile validation failed" in missing.stdout

    # 2) Present root .terraform.lock.hcl -> passes
    (prod / ".terraform.lock.hcl").write_text("# lockfile\n", encoding="utf-8")
    valid = _run_verify(tmp_path, isolated_bin)
    assert valid.returncode == 0, valid.stderr
    assert "[PASS] All deterministic gates succeeded." in valid.stdout

    # 3) Forbidden .terraform.lock.hcl under infra/modules/ -> fails closed
    mod = tmp_path / "infra" / "modules" / "demo"
    mod.mkdir(parents=True)
    (mod / "main.tf").write_text('terraform { required_version = ">= 1.5.0" }\n', encoding="utf-8")
    (mod / ".terraform.lock.hcl").write_text("# forbidden\n", encoding="utf-8")
    forbidden = _run_verify(tmp_path, isolated_bin)
    assert forbidden.returncode == 1
    assert "infra/modules/" in forbidden.stderr

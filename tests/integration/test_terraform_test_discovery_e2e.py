"""Black-box subprocess E2E tests for native terraform test (*.tftest.hcl) auto-discovery."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
VERIFY_SCRIPT = REPO_ROOT / "scripts" / "verify.py"


def _write_fake_terraform(bin_dir: Path, log_file: Path, fail_on_test: bool = False) -> None:
    script = bin_dir / "terraform"
    fail_snippet = 'if [ "$2" = "test" ]; then echo "test failed" >&2; exit 1; fi\n' if fail_on_test else ""
    script.write_text(
        f"#!/usr/bin/env sh\necho \"$@\" >> \"{log_file.as_posix()}\"\n{fail_snippet}exit 0\n",
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def test_verify_autodiscovers_and_runs_terraform_test_for_roots_and_modules(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    (repo / "docs" / "adr").mkdir(parents=True)
    (repo / "docs" / "adr" / "INDEX.md").write_text("# ADR Index\n", encoding="utf-8")
    (repo / "scripts").mkdir(parents=True)
    shutil.copy2(VERIFY_SCRIPT, repo / "scripts" / "verify.py")
    shutil.copy2(REPO_ROOT / "scripts" / "_harness_constants.py", repo / "scripts" / "_harness_constants.py")
    shutil.copy2(REPO_ROOT / "ruff.toml", repo / "ruff.toml")

    # Root with tests/ subdir
    prod_tests = repo / "infra" / "envs" / "prod" / "tests"
    prod_tests.mkdir(parents=True)
    (repo / "infra" / "envs" / "prod" / "main.tf").write_text(
        'terraform { required_version = ">= 1.10" }\n', encoding="utf-8"
    )
    (prod_tests / "prod.tftest.hcl").write_text('run "ok" {}\n', encoding="utf-8")

    # Reusable module with tests/ subdir (must be init'd before test)
    mod_tests = repo / "infra" / "modules" / "vpc" / "tests"
    mod_tests.mkdir(parents=True)
    (repo / "infra" / "modules" / "vpc" / "main.tf").write_text(
        'variable "cidr" { type = string }\n', encoding="utf-8"
    )
    (mod_tests / "vpc.tftest.hcl").write_text('run "ok" {}\n', encoding="utf-8")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log_file = tmp_path / "tf.log"
    _write_fake_terraform(bin_dir, log_file, fail_on_test=False)

    env = os.environ.copy()
    env.pop("VERIFY_STRICT_TOOLS", None)
    env["PATH"] = f"{bin_dir.as_posix()}:{env.get('PATH', '')}"

    pass_proc = subprocess.run(
        [sys.executable, "scripts/verify.py"],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert pass_proc.returncode == 0, f"stdout={pass_proc.stdout}\nstderr={pass_proc.stderr}"
    calls = log_file.read_text(encoding="utf-8").splitlines()
    assert "-chdir=infra/envs/prod test" in calls
    assert "-chdir=infra/modules/vpc init -backend=false -input=false" in calls
    assert "-chdir=infra/modules/vpc test" in calls

    # Fail closed when terraform test returns non-zero
    _write_fake_terraform(bin_dir, log_file, fail_on_test=True)
    fail_proc = subprocess.run(
        [sys.executable, "scripts/verify.py"],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert fail_proc.returncode == 1
    assert "Gate failed: Terraform Test (infra/envs/prod)" in fail_proc.stderr

"""Higher-scope E2E tests for parallel Terraform validate/test and --skip-terraform (ADR-0017)."""

from __future__ import annotations

import os
from pathlib import Path

from _e2e_helpers import run_verify, seed_minimal_repo


def _write_fake_terraform(bin_dir: Path, log_file: Path, *, fail_target: str = "") -> None:
    stub = bin_dir / "terraform"
    stub.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "from pathlib import Path\n"
        f"log_path = Path({str(log_file)!r})\n"
        "args = sys.argv[1:]\n"
        "with log_path.open('a', encoding='utf-8') as fh:\n"
        "    fh.write(' '.join(args) + '\\n')\n"
        f"fail_target = {fail_target!r}\n"
        "if fail_target and fail_target in ' '.join(args):\n"
        "    print(f'simulated failure on {fail_target}', file=sys.stderr)\n"
        "    sys.exit(1)\n"
        "sys.exit(0)\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)


def test_verify_runs_init_sequentially_before_parallel_validate_and_test_e2e(tmp_path: Path) -> None:
    repo = seed_minimal_repo(tmp_path / "repo", copy_scripts=True)

    # Seed two Terraform roots and one reusable module with a *.tftest.hcl suite
    for env_name in ("dev", "prod"):
        env_dir = repo / "infra" / "envs" / env_name
        env_dir.mkdir(parents=True)
        (env_dir / "main.tf").write_text('terraform { required_version = ">= 1.10" }\n', encoding="utf-8")

    mod_tests = repo / "infra" / "modules" / "vpc" / "tests"
    mod_tests.mkdir(parents=True)
    (repo / "infra" / "modules" / "vpc" / "main.tf").write_text('variable "cidr" {}\n', encoding="utf-8")
    (mod_tests / "vpc.tftest.hcl").write_text('run "ok" {}\n', encoding="utf-8")

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log_file = tmp_path / "tf.log"
    _write_fake_terraform(bin_dir, log_file)
    path_env = f"{bin_dir.as_posix()}{os.pathsep}{os.environ.get('PATH', '')}"

    pass_proc = run_verify(
        repo,
        script_path=repo / "scripts" / "verify.py",
        env_overrides={"PATH": path_env},
    )
    assert pass_proc.returncode == 0, f"stdout={pass_proc.stdout}\nstderr={pass_proc.stderr}"
    assert "Completed 3 parallel gate(s)" in pass_proc.stdout

    logged = log_file.read_text(encoding="utf-8").splitlines()
    init_indices = [i for i, line in enumerate(logged) if " init " in line]
    parallel_indices = [i for i, line in enumerate(logged) if (" validate" in line or " test" in line)]
    assert len(init_indices) == 3, f"Expected 3 init calls, got: {logged}"
    assert len(parallel_indices) == 3, f"Expected 3 parallel validate/test calls, got: {logged}"
    assert max(init_indices) < min(parallel_indices), (
        f"All terraform init calls must finish before parallel validate/test calls: {logged}"
    )

    # Failure in one parallel target must fail closed with exit code 1
    _write_fake_terraform(bin_dir, log_file, fail_target="-chdir=infra/modules/vpc test")
    fail_proc = run_verify(
        repo,
        script_path=repo / "scripts" / "verify.py",
        env_overrides={"PATH": path_env},
    )
    assert fail_proc.returncode == 1
    assert "Gate failed: Terraform Test (infra/modules/vpc)" in fail_proc.stderr


def test_verify_skip_terraform_skips_tf_but_still_enforces_core_gates_e2e(tmp_path: Path) -> None:
    repo = seed_minimal_repo(tmp_path / "repo", copy_scripts=True)
    env_dir = repo / "infra" / "envs" / "prod"
    env_dir.mkdir(parents=True)
    # Intentionally omit lockfile & FinOps retention to prove --skip-terraform skips TF gates
    (env_dir / "main.tf").write_text(
        'terraform { required_providers { aws = { source = "hashicorp/aws" } } }\n',
        encoding="utf-8",
    )

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log_file = tmp_path / "tf.log"
    _write_fake_terraform(bin_dir, log_file, fail_target="terraform")
    path_env = f"{bin_dir.as_posix()}{os.pathsep}{os.environ.get('PATH', '')}"

    ok_proc = run_verify(
        repo,
        "--skip-terraform",
        script_path=repo / "scripts" / "verify.py",
        env_overrides={"PATH": path_env},
    )
    assert ok_proc.returncode == 0, f"stdout={ok_proc.stdout}\nstderr={ok_proc.stderr}"
    assert "skipped via --skip-terraform" in ok_proc.stdout
    assert not log_file.exists(), "terraform must not be invoked when --skip-terraform is set"

    # Core security gate (secret scan) must STILL fail closed when --skip-terraform is set
    (repo / "leak.txt").write_text("AWS_ACCESS_KEY_ID=" + "AKIA" + "0123456789ABCDEF\n", encoding="utf-8")
    secret_proc = run_verify(
        repo,
        "--skip-terraform",
        script_path=repo / "scripts" / "verify.py",
        env_overrides={"PATH": path_env},
    )
    assert secret_proc.returncode == 1
    assert "Secret scan failed" in secret_proc.stderr

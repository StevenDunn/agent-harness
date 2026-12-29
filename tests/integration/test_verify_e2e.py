"""Higher-scope end-to-end tests invoking scripts/verify.py and agent hooks as subprocesses."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
VERIFY_SCRIPT = REPO_ROOT / "scripts" / "verify.py"


def _seed_minimal_repo(root: Path) -> None:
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


def _run_verify(
    cwd: Path,
    extra_env: dict[str, str] | None = None,
    extra_args: list[str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    cmd = [sys.executable, str(VERIFY_SCRIPT), *(extra_args or [])]
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
    )


def test_verify_e2e_passes_on_minimal_repo(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    proc = _run_verify(tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "[PASS] All deterministic gates succeeded." in proc.stdout


def test_verify_e2e_fails_closed_on_malformed_json(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / ".gemini" / "hooks.json").write_text("i{}\n", encoding="utf-8")
    proc = _run_verify(tmp_path)
    assert proc.returncode == 1
    assert "JSON config validation failed" in proc.stderr


def test_verify_e2e_fails_closed_on_hardcoded_secret(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    synthetic_token = "github_pat_" + "A" * 24
    (tmp_path / "config.env").write_text(f"TOKEN={synthetic_token}\n", encoding="utf-8")
    proc = _run_verify(tmp_path)
    assert proc.returncode == 1
    assert "Secret scan failed" in proc.stderr


def test_verify_e2e_fails_closed_on_missing_adr_index_with_gha_annotation(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / "docs" / "adr" / "INDEX.md").unlink()
    proc = _run_verify(tmp_path, extra_env={"GITHUB_ACTIONS": "true"})
    assert proc.returncode == 1
    assert "Gate failed: ADR Index Check" in proc.stderr
    assert "::error title=Verification Gate Failed::Gate failed: ADR Index Check" in proc.stdout


def test_verify_e2e_enforces_dockerfile_hardening(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / "Dockerfile").write_text("FROM python:3.12.8-slim\nUSER root\n", encoding="utf-8")
    proc_bad = _run_verify(tmp_path)
    assert proc_bad.returncode == 1
    assert "Dockerfile hardening validation failed" in proc_bad.stderr

    (tmp_path / ".dockerignore").write_text(".git\n__pycache__\n", encoding="utf-8")
    digest = "0" * 64
    (tmp_path / "Dockerfile").write_text(
        f"FROM gcr.io/distroless/python3-debian12:nonroot@sha256:{digest}\nUSER 65532:65532\n",
        encoding="utf-8",
    )
    proc_ok = _run_verify(tmp_path)
    assert proc_ok.returncode == 0, proc_ok.stderr


def test_verify_e2e_runs_pytest_without_infra_for_suffix_pattern(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "sample_test.py").write_text(
        "def test_passing():\n    assert 1 + 1 == 2\n",
        encoding="utf-8",
    )
    proc_ok = _run_verify(tmp_path)
    assert proc_ok.returncode == 0, proc_ok.stderr
    assert "[gate] Pytest Suite: pytest -q" in proc_ok.stdout

    (tmp_path / "tests" / "sample_test.py").write_text(
        "def test_failing():\n    assert False\n",
        encoding="utf-8",
    )
    proc_fail = _run_verify(tmp_path)
    assert proc_fail.returncode == 1
    assert "Gate failed: Pytest Suite" in proc_fail.stderr


def test_verify_e2e_skips_empty_infra_dir(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / "infra").mkdir()
    proc = _run_verify(tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "[skip] Terraform & Checkov: no .tf files found in infra/" in proc.stdout


@pytest.mark.parametrize(
    "command,expected_exit",
    [
        ("terraform apply -auto-approve", 2),
        ("terraform destroy -auto-approve", 2),
        ("terraform -chdir=infra/envs/dev apply -auto-approve", 2),
        ("tofu -chdir=infra/envs/prod destroy --auto-approve", 2),
        ('TF_CLI_ARGS_apply="-auto-approve" terraform apply', 2),
        ("rm -rf /", 2),
        ("rm -fr /", 2),
        ("rm -rf /*", 2),
        ("aws iam create-access-key", 2),
        ("aws --profile prod iam create-access-key --user-name bot", 2),
        ("aws organizations close-account", 2),
        ("aws --region us-east-1 organizations close-account --account-id 123456789012", 2),
        ("terraform plan -out=tfplan", 0),
        ("terraform -chdir=infra/envs/dev apply tfplan", 0),
        ("rm -rf /tmp/scratch", 0),
        ("python3 scripts/verify.py", 0),
    ],
)
def test_pre_tool_use_hooks_enforce_command_blocking_e2e(command: str, expected_exit: int) -> None:
    gemini = json.loads((REPO_ROOT / ".gemini" / "hooks.json").read_text(encoding="utf-8"))
    claude = json.loads((REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))

    gemini_hook = gemini["hooks"]["PreToolUse"][0]["command"]
    claude_hook = claude["hooks"]["PreToolUse"][0]["hooks"][0]["command"]

    gemini_env = {**os.environ, "TOOL_INPUT": command}
    gemini_proc = subprocess.run(gemini_hook, shell=True, env=gemini_env, capture_output=True, text=True)
    assert gemini_proc.returncode == expected_exit

    claude_payload = json.dumps({"tool_input": {"command": command}})
    claude_proc = subprocess.run(
        claude_hook,
        shell=True,
        input=claude_payload,
        capture_output=True,
        text=True,
    )
    assert claude_proc.returncode == expected_exit


def test_verify_e2e_unit_scope_ignores_decoupled_higher_scope_dirs(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / "tests" / "integration").mkdir(parents=True)
    (tmp_path / "tests" / "e2e").mkdir(parents=True)
    (tmp_path / "tests" / "security").mkdir(parents=True)
    (tmp_path / "tests" / "test_unit_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    (tmp_path / "tests" / "integration" / "test_int_fail.py").write_text(
        "def test_fail():\n    assert False\n", encoding="utf-8"
    )
    (tmp_path / "tests" / "e2e" / "test_e2e_fail.py").write_text(
        "def test_fail():\n    assert False\n", encoding="utf-8"
    )
    (tmp_path / "tests" / "security" / "sec_test.py").write_text(
        "def test_fail():\n    assert False\n", encoding="utf-8"
    )

    proc = _run_verify(tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "[skip] Higher-Scope Pytest (tests/integration, tests/e2e, tests/security)" in proc.stdout


def test_verify_e2e_integration_scope_runs_only_decoupled_suites(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / "tests" / "integration").mkdir(parents=True)
    (tmp_path / "tests" / "security").mkdir(parents=True)
    # Failing unit test must not block --scope integration
    (tmp_path / "tests" / "test_unit_fail.py").write_text("def test_fail():\n    assert False\n", encoding="utf-8")
    (tmp_path / "tests" / "integration" / "test_int_ok.py").write_text(
        "def test_ok():\n    assert True\n", encoding="utf-8"
    )
    (tmp_path / "tests" / "security" / "sec_test.py").write_text(
        "def test_ok():\n    assert True\n", encoding="utf-8"
    )

    proc_ok = _run_verify(tmp_path, extra_args=["--scope", "integration"])
    assert proc_ok.returncode == 0, proc_ok.stderr
    assert "[gate] Higher-Scope Pytest Suite: pytest -q tests/integration tests/security" in proc_ok.stdout

    (tmp_path / "tests" / "security" / "sec_test.py").write_text(
        "def test_fail():\n    assert False\n", encoding="utf-8"
    )
    proc_fail = _run_verify(tmp_path, extra_args=["--scope", "integration"])
    assert proc_fail.returncode == 1
    assert "Gate failed: Higher-Scope Pytest Suite" in proc_fail.stderr


def test_verify_e2e_integration_scope_skips_when_absent(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    proc = _run_verify(tmp_path, extra_args=["--scope", "integration"])
    assert proc.returncode == 0, proc.stderr
    assert "[skip] Higher-Scope Pytest Suite" in proc.stdout


def test_verify_e2e_all_scope_runs_unit_and_higher_scope_suites(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / "tests" / "integration").mkdir(parents=True)
    (tmp_path / "tests" / "test_unit_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    (tmp_path / "tests" / "integration" / "test_int_ok.py").write_text(
        "def test_ok():\n    assert True\n", encoding="utf-8"
    )

    proc_ok = _run_verify(tmp_path, extra_args=["--scope", "all"])
    assert proc_ok.returncode == 0, proc_ok.stderr
    assert "[gate] Pytest Suite:" in proc_ok.stdout
    assert "[gate] Higher-Scope Pytest Suite: pytest -q tests/integration" in proc_ok.stdout

    (tmp_path / "tests" / "integration" / "test_int_ok.py").write_text(
        "def test_fail():\n    assert False\n", encoding="utf-8"
    )
    proc_fail = _run_verify(tmp_path, extra_args=["--scope", "all"])
    assert proc_fail.returncode == 1
    assert "Gate failed: Higher-Scope Pytest Suite" in proc_fail.stderr


def test_verify_e2e_gitleaks_gate_invoked_and_fails_closed_when_on_path(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    stub = fake_bin / "gitleaks"
    stub.write_text(
        "#!/usr/bin/env python3\n"
        "import os, sys\n"
        "expected = ['dir', '--no-banner', '--redact', '--exit-code', '1', '.']\n"
        "if sys.argv[1:] != expected:\n"
        "    print(f'unexpected args: {sys.argv[1:]}', file=sys.stderr)\n"
        "    sys.exit(2)\n"
        "sys.exit(int(os.environ.get('STUB_GITLEAKS_EXIT', '0')))\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)

    path_with_stub = f"{fake_bin}{os.pathsep}{os.environ.get('PATH', '')}"
    proc_ok = _run_verify(tmp_path, extra_env={"PATH": path_with_stub, "STUB_GITLEAKS_EXIT": "0"})
    assert proc_ok.returncode == 0, proc_ok.stderr
    assert "[gate] Gitleaks Secret Scan: gitleaks dir --no-banner --redact --exit-code 1 ." in proc_ok.stdout

    proc_fail = _run_verify(tmp_path, extra_env={"PATH": path_with_stub, "STUB_GITLEAKS_EXIT": "1"})
    assert proc_fail.returncode == 1
    assert "Gate failed: Gitleaks Secret Scan" in proc_fail.stderr


def test_verify_e2e_gitleaks_skips_gracefully_when_absent_from_path(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    filtered_dirs = [
        d for d in os.environ.get("PATH", "").split(os.pathsep) if d and not (Path(d) / "gitleaks").exists()
    ]
    proc = _run_verify(tmp_path, extra_env={"PATH": os.pathsep.join(filtered_dirs)})
    assert proc.returncode == 0, proc.stderr
    assert "[skip] Gitleaks Secret Scan: gitleaks binary not found on PATH (enforced in CI)" in proc.stdout


def test_verify_e2e_fails_closed_on_malformed_mise_toml_and_passes_valid(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    mise_file = tmp_path / "mise.toml"
    mise_file.write_text('[tools]\npython = "3.12\n', encoding="utf-8")

    proc_fail = _run_verify(tmp_path)
    assert proc_fail.returncode == 1
    assert "TOML config validation failed" in proc_fail.stderr
    assert "mise.toml: invalid TOML" in proc_fail.stderr

    mise_file.write_text('[tools]\npython = "3.12"\n', encoding="utf-8")
    proc_ok = _run_verify(tmp_path)
    assert proc_ok.returncode == 0, proc_ok.stderr


def test_verify_e2e_fails_closed_on_malformed_devcontainer_json_and_passes_valid(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    dev_dir = tmp_path / ".devcontainer"
    dev_dir.mkdir()
    dev_file = dev_dir / "devcontainer.json"
    dev_file.write_text('{"name": "broken",}\n', encoding="utf-8")

    proc_fail = _run_verify(tmp_path)
    assert proc_fail.returncode == 1
    assert "JSON config validation failed" in proc_fail.stderr
    assert ".devcontainer/devcontainer.json: invalid JSON" in proc_fail.stderr

    dev_file.write_text('{"name": "ok", "remoteUser": "vscode"}\n', encoding="utf-8")
    proc_ok = _run_verify(tmp_path)
    assert proc_ok.returncode == 0, proc_ok.stderr


def test_verify_e2e_hook_scope_defers_heavy_scanners_and_pytest(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    # Plant a failing pytest test and a failing gitleaks stub on PATH
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_slow_fail.py").write_text("def test_fail(): assert False\n", encoding="utf-8")

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    gitleaks_stub = fake_bin / "gitleaks"
    gitleaks_stub.write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8")
    gitleaks_stub.chmod(0o755)
    path_with_stub = f"{fake_bin}{os.pathsep}{os.environ.get('PATH', '')}"

    proc = _run_verify(
        tmp_path,
        extra_env={"PATH": path_with_stub},
        extra_args=["--scope", "hook"],
    )
    assert proc.returncode == 0, proc.stderr
    assert "deferred in --scope hook" in proc.stdout
    assert "Gitleaks Secret Scan" not in proc.stdout
    assert "Pytest Suite" not in proc.stdout


def test_verify_e2e_hook_scope_still_fails_closed_on_fast_gates(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    secret_file = tmp_path / "notes.txt"
    secret_file.write_text("key=" + "AK" + "IA" + "0123456789ABCDEF\n", encoding="utf-8")

    proc_secret = _run_verify(tmp_path, extra_args=["--scope", "hook"])
    assert proc_secret.returncode == 1
    assert "Secret scan failed" in proc_secret.stderr

    secret_file.unlink()
    (tmp_path / "Dockerfile").write_text("FROM alpine:3.20\nUSER root\n", encoding="utf-8")
    proc_docker = _run_verify(tmp_path, extra_args=["--scope", "hook"])
    assert proc_docker.returncode == 1
    assert "Dockerfile hardening validation failed" in proc_docker.stderr


def test_verify_e2e_ruff_runs_in_hook_and_unit_scopes_and_fails_closed(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / "sample.py").write_text("x = 1\n", encoding="utf-8")

    # Malformed ruff.toml must fail closed
    ruff_toml = tmp_path / "ruff.toml"
    ruff_toml.write_text('target-version = "py312\n', encoding="utf-8")
    proc_bad_toml = _run_verify(tmp_path, extra_args=["--scope", "hook"])
    assert proc_bad_toml.returncode == 1
    assert "TOML config validation failed" in proc_bad_toml.stderr
    assert "ruff.toml: invalid TOML" in proc_bad_toml.stderr
    ruff_toml.write_text('target-version = "py312"\n', encoding="utf-8")

    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    stub = fake_bin / "ruff"
    stub.write_text(
        "#!/usr/bin/env python3\n"
        "import os, sys\n"
        "if sys.argv[1:] != ['check', '.']:\n"
        "    print(f'unexpected args: {sys.argv[1:]}', file=sys.stderr)\n"
        "    sys.exit(2)\n"
        "sys.exit(int(os.environ.get('STUB_RUFF_EXIT', '0')))\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)
    path_with_stub = f"{fake_bin}{os.pathsep}{os.environ.get('PATH', '')}"

    for extra_args in (["--scope", "hook"], []):
        proc_ok = _run_verify(
            tmp_path,
            extra_env={"PATH": path_with_stub, "STUB_RUFF_EXIT": "0"},
            extra_args=extra_args,
        )
        assert proc_ok.returncode == 0, proc_ok.stderr
        assert "[gate] Ruff Python Lint: ruff check ." in proc_ok.stdout

        proc_fail = _run_verify(
            tmp_path,
            extra_env={"PATH": path_with_stub, "STUB_RUFF_EXIT": "1"},
            extra_args=extra_args,
        )
        assert proc_fail.returncode == 1
        assert "Gate failed: Ruff Python Lint" in proc_fail.stderr


def test_verify_e2e_ruff_skips_gracefully_when_absent_from_path(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / "sample.py").write_text("x = 1\n", encoding="utf-8")
    filtered_dirs = [
        d for d in os.environ.get("PATH", "").split(os.pathsep) if d and not (Path(d) / "ruff").exists()
    ]
    proc = _run_verify(tmp_path, extra_env={"PATH": os.pathsep.join(filtered_dirs)})
    assert proc.returncode == 0, proc.stderr
    assert "[skip] Ruff Python Lint: ruff binary not found on PATH (enforced in CI)" in proc.stdout


def test_githooks_pre_commit_blocks_secret_and_allows_clean_commit(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / "scripts").mkdir()
    shutil.copy2(VERIFY_SCRIPT, tmp_path / "scripts" / "verify.py")
    shutil.copy2(REPO_ROOT / "scripts" / "_harness_constants.py", tmp_path / "scripts" / "_harness_constants.py")
    shutil.copy2(REPO_ROOT / "ruff.toml", tmp_path / "ruff.toml")
    (tmp_path / ".githooks").mkdir()
    for hook_name in ("pre-commit", "pre-push"):
        dst_hook = tmp_path / ".githooks" / hook_name
        shutil.copy2(REPO_ROOT / ".githooks" / hook_name, dst_hook)
        dst_hook.chmod(0o755)

    for git_cmd in (
        ["git", "init"],
        ["git", "config", "user.name", "Hook Tester"],
        ["git", "config", "user.email", "hook-tester@example.invalid"],
        ["git", "config", "core.hooksPath", ".githooks"],
    ):
        proc = subprocess.run(git_cmd, cwd=tmp_path, capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr

    # Staging a synthetic AWS key must cause git commit to fail closed via .githooks/pre-commit
    secret_file = tmp_path / "leak.txt"
    secret_file.write_text("AWS_ACCESS_KEY_ID=" + "AKIA" + "0123456789ABCDEF\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    blocked = subprocess.run(
        ["git", "commit", "-m", "should fail pre-commit"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert blocked.returncode != 0
    assert "Secret scan failed" in blocked.stderr

    # Removing the secret allows a clean commit through .githooks/pre-commit
    secret_file.unlink()
    (tmp_path / "README.md").write_text("# Clean Repo\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    clean = subprocess.run(
        ["git", "commit", "-m", "clean commit"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert clean.returncode == 0, clean.stderr


def test_verify_e2e_missing_terraform_and_checkov_skips_locally_and_fails_strict_ci(
    tmp_path: Path,
) -> None:
    _seed_minimal_repo(tmp_path)
    tf_root = tmp_path / "infra" / "envs" / "dev"
    tf_root.mkdir(parents=True)
    (tf_root / "main.tf").write_text('terraform {\n  required_version = ">= 1.5.0"\n}\n', encoding="utf-8")

    # Build an isolated PATH with python3 and a passing gitleaks stub, but no terraform or checkov
    isolated_bin = tmp_path / "isolated-bin"
    isolated_bin.mkdir()
    os.symlink(sys.executable, isolated_bin / "python3")
    gitleaks_stub = isolated_bin / "gitleaks"
    gitleaks_stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    gitleaks_stub.chmod(0o755)

    # 1) Local mode (VERIFY_STRICT_TOOLS unset/false): skips missing optional tools cleanly with exit 0
    local_proc = _run_verify(
        tmp_path,
        extra_env={
            "PATH": str(isolated_bin),
            "VERIFY_STRICT_TOOLS": "false",
            "GITHUB_ACTIONS": "false",
        },
    )
    assert local_proc.returncode == 0, local_proc.stderr
    assert "Traceback" not in local_proc.stderr
    assert "[skip] Terraform Format/Init/Validate: terraform binary not found on PATH (enforced in CI)" in local_proc.stdout
    assert "[skip] Checkov Policy: checkov binary not found on PATH (enforced in CI)" in local_proc.stdout

    # 2) Strict CI mode (VERIFY_STRICT_TOOLS=true): fails closed with clean error and GHA annotation (no traceback)
    strict_proc = _run_verify(
        tmp_path,
        extra_env={
            "PATH": str(isolated_bin),
            "VERIFY_STRICT_TOOLS": "true",
            "GITHUB_ACTIONS": "true",
        },
    )
    assert strict_proc.returncode == 1
    assert "Traceback" not in strict_proc.stderr
    assert "[FAIL] Terraform Format: required binary 'terraform' not found on PATH" in strict_proc.stderr
    assert "::error title=Verification Gate Failed::Gate failed: Terraform Format" in strict_proc.stdout


def test_verify_e2e_validates_bootstrap_and_envs_roots_excluding_modules(
    tmp_path: Path,
) -> None:
    _seed_minimal_repo(tmp_path)
    for rel in (
        "infra/bootstrap/main.tf",
        "infra/envs/prod/main.tf",
        "infra/modules/sample/main.tf",
    ):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('terraform {\n  required_version = ">= 1.5.0"\n}\n', encoding="utf-8")

    isolated_bin = tmp_path / "isolated-bin"
    isolated_bin.mkdir()
    os.symlink(sys.executable, isolated_bin / "python3")

    tf_log = tmp_path / "terraform.log"
    tf_stub = isolated_bin / "terraform"
    tf_stub.write_text(
        f"#!/bin/sh\necho \"$*\" >> {tf_log}\nexit 0\n",
        encoding="utf-8",
    )
    tf_stub.chmod(0o755)

    for tool in ("gitleaks", "checkov"):
        stub = isolated_bin / tool
        stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        stub.chmod(0o755)

    proc = _run_verify(
        tmp_path,
        extra_env={
            "PATH": str(isolated_bin),
            "VERIFY_STRICT_TOOLS": "false",
            "GITHUB_ACTIONS": "false",
        },
    )
    assert proc.returncode == 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    invocations = tf_log.read_text(encoding="utf-8").splitlines()
    assert "fmt -check -recursive infra" in invocations
    assert "-chdir=infra/bootstrap init -backend=false -input=false" in invocations
    assert "-chdir=infra/bootstrap validate" in invocations
    assert "-chdir=infra/envs/prod init -backend=false -input=false" in invocations
    assert "-chdir=infra/envs/prod validate" in invocations
    assert not any("infra/modules" in line for line in invocations)


def test_check_command_e2e_blocks_rule7_approved_self_labeling() -> None:
    check_cmd = REPO_ROOT / "scripts" / "check_command.py"

    # Gemini PreToolUse blocks gh pr edit --add-label rule-7-approved with exit code 2
    env_bad = os.environ.copy()
    env_bad["TOOL_INPUT"] = "gh pr edit 42 --add-label rule-7-approved"
    proc_gemini = subprocess.run(
        [sys.executable, str(check_cmd), "--gemini"],
        capture_output=True,
        text=True,
        env=env_bad,
    )
    assert proc_gemini.returncode == 2
    assert "rule-7-approved" in proc_gemini.stderr

    # Claude PreToolUse blocks gh api .../labels with rule-7-approved with exit code 2
    claude_payload = (
        '{"tool_input": {"command": "gh api repos/org/repo/issues/42/labels -f labels[]=rule-7-approved"}}'
    )
    proc_claude = subprocess.run(
        [sys.executable, str(check_cmd), "--claude"],
        input=claude_payload,
        capture_output=True,
        text=True,
    )
    assert proc_claude.returncode == 2
    assert "rule-7-approved" in proc_claude.stderr

    # Benign label edit passes cleanly
    env_ok = os.environ.copy()
    env_ok["TOOL_INPUT"] = "gh pr edit 42 --add-label documentation"
    proc_ok = subprocess.run(
        [sys.executable, str(check_cmd), "--gemini"],
        capture_output=True,
        text=True,
        env=env_ok,
    )
    assert proc_ok.returncode == 0, proc_ok.stderr


def test_verify_and_check_command_e2e_followup_hardening(tmp_path: Path) -> None:
    check_cmd = REPO_ROOT / "scripts" / "check_command.py"

    # 1) Multiline shell continuation must still be blocked by check_command.py
    for cmd in (
        "terraform apply \\\n  -auto-approve",
        "gh pr edit 42 \\\n  --add-label rule-7-approved",
    ):
        env_cmd = os.environ.copy()
        env_cmd["TOOL_INPUT"] = cmd
        proc = subprocess.run(
            [sys.executable, str(check_cmd), "--gemini"],
            capture_output=True,
            text=True,
            env=env_cmd,
        )
        assert proc.returncode == 2, f"Expected multiline command to be blocked: {cmd}"

    # 2) Dockerfile USER root:root must fail closed in scripts/verify.py --scope hook
    _seed_minimal_repo(tmp_path)
    digest = "b" * 64
    (tmp_path / ".dockerignore").write_text(".git\n", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text(
        f"FROM gcr.io/distroless/python3-debian12@sha256:{digest}\nUSER root:root\n",
        encoding="utf-8",
    )
    proc_docker = _run_verify(tmp_path, extra_args=["--scope", "hook"])
    assert proc_docker.returncode == 1
    assert "must not run as root" in proc_docker.stderr

    # 3) GitHub ghs_ token must fail closed in scripts/verify.py --scope hook
    (tmp_path / "Dockerfile").unlink()
    token_prefix = "ghs_"
    (tmp_path / "leaked.env").write_text(
        f"TOKEN={token_prefix}{'X' * 36}\n", encoding="utf-8"
    )
    proc_secret = _run_verify(tmp_path, extra_args=["--scope", "hook"])
    assert proc_secret.returncode == 1
    assert "leaked.env:1: potential hardcoded secret" in proc_secret.stderr


def test_verify_e2e_aggregates_multiple_static_check_failures(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / ".gemini").mkdir(exist_ok=True)
    (tmp_path / ".gemini" / "hooks.json").write_text("{ invalid json", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text("FROM python:3.12-slim\nUSER root\n", encoding="utf-8")

    env = os.environ.copy()
    env["GITHUB_ACTIONS"] = "true"
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "verify.py"), "--scope", "hook"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 1
    assert "[FAIL] JSON config validation failed:" in proc.stderr
    assert "[FAIL] Dockerfile hardening validation failed:" in proc.stderr
    assert "::error title=Verification Gate Failed::JSON config validation failed" in proc.stdout
    assert "::error title=Verification Gate Failed::Dockerfile hardening validation failed" in proc.stdout


def test_verify_e2e_resolves_shared_constants_from_arbitrary_cwd(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    external_cwd = tmp_path / "external_workdir"
    external_cwd.mkdir()
    (external_cwd / "docs" / "adr").mkdir(parents=True)
    (external_cwd / "docs" / "adr" / "INDEX.md").write_text("# ADR Index\n", encoding="utf-8")

    proc = subprocess.run(
        [sys.executable, str(VERIFY_SCRIPT), "--scope", "hook"],
        cwd=external_cwd,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "[PASS] All deterministic gates succeeded." in proc.stdout


def test_verify_e2e_prints_gate_timing_and_actionable_fix_hints(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    ok_proc = _run_verify(tmp_path, extra_args=["--scope", "hook"])
    assert ok_proc.returncode == 0, ok_proc.stderr
    assert "[PASS] ADR Index Check (" in ok_proc.stdout
    assert "[INFO] Completed " in ok_proc.stdout

    # Trigger Dockerfile failure and confirm actionable Hint is emitted
    (tmp_path / "Dockerfile").write_text("FROM python:3.12-slim\nUSER root\n", encoding="utf-8")
    bad_proc = _run_verify(tmp_path, extra_args=["--scope", "hook"])
    assert bad_proc.returncode == 1
    assert "[FAIL] Dockerfile hardening validation failed:" in bad_proc.stderr
    assert "Hint: Ensure .dockerignore exists" in bad_proc.stderr








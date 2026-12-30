"""Unit tests achieving 100% statement coverage on scripts/verify.py."""

from __future__ import annotations

from collections import namedtuple
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import verify  # noqa: E402

_VersionInfo = namedtuple("VersionInfo", ["major", "minor", "micro"])


def test_harness_config_and_static_helper_edge_cases(monkeypatch, tmp_path: Path) -> None:
    # [verify] not a TOML table
    cfg = tmp_path / ".harness.toml"
    cfg.write_text('verify = "not-a-table"\n', encoding="utf-8")
    _, errs = verify.load_harness_config(cfg)
    assert any("must be a TOML table" in e for e in errs)

    # extra_gates not a list
    cfg.write_text('[verify]\nextra_gates = "bad"\n', encoding="utf-8")
    _, errs = verify.load_harness_config(cfg)
    assert any("must be an array of tables" in e for e in errs)

    # extra_gates entry not a table + invalid command
    cfg.write_text(
        '[verify]\nextra_gates = ["bad", { name = "x", command = [] }]\n',
        encoding="utf-8",
    )
    _, errs = verify.load_harness_config(cfg)
    assert any("must be a TOML table" in e for e in errs)
    assert any("'command' must be a non-empty list" in e for e in errs)

    # append_extra_gates early return when VERIFY_SKIP_EXTRA_GATES=true
    monkeypatch.setenv("VERIFY_SKIP_EXTRA_GATES", "true")
    gates: list[tuple[str, list[str]]] = []
    verify.append_extra_gates(
        gates,
        verify.HarnessConfig(extra_gates=(verify.ExtraGate("g", ("echo", "1")),)),
        "unit",
        False,
    )
    assert gates == []
    monkeypatch.delenv("VERIFY_SKIP_EXTRA_GATES", raising=False)

    # has_python_files True and False
    monkeypatch.chdir(tmp_path)
    assert verify.has_python_files() is False
    (tmp_path / "demo.py").write_text("x = 1\n", encoding="utf-8")
    assert verify.has_python_files() is True

    # Missing tests/ dir
    assert verify.discover_higher_scope_dirs(tmp_path / "missing_tests") == []
    assert verify.discover_unit_tests(tmp_path / "missing_tests") == []

    # scan_secrets skips non-UTF-8 binary files and skip-dir entries
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "ignored.txt").write_text("safe", encoding="utf-8")
    (tmp_path / "bin.dat").write_bytes(b"\xff\xfe\x00invalid-utf8")
    assert verify.scan_secrets() == []

    # validate_dockerfile with no FROM stage and with valid stage alias
    (tmp_path / ".dockerignore").write_text(".git\n", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text("# comment only\nUSER 65532:65532\n", encoding="utf-8")
    assert any("no valid FROM stage" in e for e in verify.validate_dockerfile())

    digest = "a" * 64
    (tmp_path / "Dockerfile").write_text(
        f"FROM gcr.io/distroless/static@sha256:{digest} AS base\nFROM base\nUSER 65532:65532\n",
        encoding="utf-8",
    )
    assert verify.validate_dockerfile() == []


def test_run_gates_gha_error_and_terraform_helpers(monkeypatch, tmp_path: Path, capsys) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(verify, "run_cmd", lambda _label, _cmd: False)
    assert verify.run_gates([("Ruff Python Lint", ["ruff", "check", "."])]) == 1
    assert "::error title=Verification Gate Failed::" in capsys.readouterr().out
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)

    assert len(verify.build_hook_static_checks(verify.HarnessConfig())) >= 4
    assert verify.discover_terraform_roots(tmp_path / "missing") == []
    assert verify.validate_terraform_lockfiles(tmp_path / "missing") == []
    assert verify.validate_terraform_finops(tmp_path / "missing") == []

    # _strip_hcl_comment with escaped quote inside string
    assert verify._strip_hcl_comment('x = "a\\"b" # comment').strip() == 'x = "a\\"b"'

    # Terraform roots/lockfiles/finops with .terraform skip dir and OSError
    infra = tmp_path / "infra"
    (infra / ".terraform").mkdir(parents=True)
    (infra / ".terraform" / "ignored.tf").write_text('resource "aws_instance" "x" {}\n', encoding="utf-8")
    (infra / "envs" / "prod").mkdir(parents=True)
    bad_tf = infra / "envs" / "prod" / "bad.tf"
    bad_tf.write_text('terraform { required_providers {} }\n', encoding="utf-8")

    orig_read_text = Path.read_text

    def flaky_read_text(self: Path, *a, **kw) -> str:
        if self.name == "bad.tf":
            raise OSError("unreadable")
        return orig_read_text(self, *a, **kw)

    monkeypatch.setattr(Path, "read_text", flaky_read_text)
    assert verify.discover_terraform_roots(infra) == [infra / "envs" / "prod"]
    assert verify.validate_terraform_lockfiles(infra) == []
    assert verify.validate_terraform_finops(infra) == []
    monkeypatch.setattr(Path, "read_text", orig_read_text)


def test_run_doctor_all_branches(monkeypatch, tmp_path: Path, capsys) -> None:
    monkeypatch.chdir(tmp_path)

    # Failure branch: old Python, missing ADR index, invalid mise.toml, unset hooksPath
    monkeypatch.setattr(sys, "version_info", _VersionInfo(3, 11, 9))
    (tmp_path / ".git").mkdir()
    (tmp_path / "mise.toml").write_text("not = [valid\n", encoding="utf-8")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **_kw: subprocess.CompletedProcess(cmd, 0, stdout="\n", stderr=""),
    )
    assert verify.run_doctor() == 1
    err = capsys.readouterr().err
    assert "< 3.12 required" in err
    assert "missing docs/adr/INDEX.md" in err
    assert "invalid TOML" in err

    # Clean ready branch: Python 3.12, ADR index, valid .harness.toml, hooksPath=.githooks, valid mise.toml
    monkeypatch.setattr(sys, "version_info", _VersionInfo(3, 12, 1))
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "adr" / "INDEX.md").write_text("# ADR\n", encoding="utf-8")
    (tmp_path / ".harness.toml").write_text("[verify]\n", encoding="utf-8")
    (tmp_path / "mise.toml").write_text('[tools]\npython = "3.12"\n', encoding="utf-8")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **_kw: subprocess.CompletedProcess(cmd, 0, stdout=".githooks\n", stderr=""),
    )
    monkeypatch.setattr(shutil, "which", lambda _tool: "/usr/bin/fake")
    assert verify.run_doctor() == 0
    out = capsys.readouterr().out
    assert "[OK] Harness Config: .harness.toml valid" in out
    assert "[OK] Git Hooks: core.hooksPath is '.githooks'" in out
    assert "[PASS] Doctor: workstation is ready." in out


def test_verify_main_all_scopes_and_branches(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("VERIFY_STRICT_TOOLS", raising=False)

    # --doctor dispatch
    monkeypatch.setattr(verify, "run_doctor", lambda: 0)
    assert verify.main(["--doctor"]) == 0

    # Invalid .harness.toml
    (tmp_path / ".harness.toml").write_text("bad = [toml\n", encoding="utf-8")
    assert verify.main([]) == 1
    (tmp_path / ".harness.toml").unlink()

    # --scope integration: no higher-scope dirs -> 0
    assert verify.main(["--scope", "integration"]) == 0

    # --scope integration: with tests/integration -> pass and fail
    (tmp_path / "tests" / "integration").mkdir(parents=True)
    (tmp_path / "tests" / "integration" / "test_x.py").write_text("def test_x(): pass\n", encoding="utf-8")
    monkeypatch.setattr(verify, "run_gates", lambda _g: 0)
    assert verify.main(["--scope", "integration"]) == 0
    monkeypatch.setattr(verify, "run_gates", lambda _g: 1)
    assert verify.main(["--scope", "integration"]) == 1

    # Hook static checks failing -> 1
    (tmp_path / ".gemini").mkdir()
    (tmp_path / ".gemini" / "hooks.json").write_text("{bad", encoding="utf-8")
    monkeypatch.setattr(verify, "run_gates", lambda _g: 0)
    assert verify.main(["--scope", "hook"]) == 1
    (tmp_path / ".gemini" / "hooks.json").unlink()

    # Seed ADR index + Python file + infra/.tf + app/ + Dockerfile + .tflint.hcl + tests
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "adr" / "INDEX.md").write_text("# ADR\n", encoding="utf-8")
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "main.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / ".dockerignore").write_text(".git\n", encoding="utf-8")
    digest = "b" * 64
    (tmp_path / "Dockerfile").write_text(
        f"FROM gcr.io/distroless/static@sha256:{digest}\nUSER 65532:65532\n", encoding="utf-8"
    )
    (tmp_path / ".tflint.hcl").write_text('config {}\n', encoding="utf-8")

    # --scope hook with tools absent, then present + failing gate
    (tmp_path / "infra" / "envs" / "prod").mkdir(parents=True)
    (tmp_path / "infra" / "envs" / "prod" / "main.tf").write_text(
        'terraform { required_version = ">= 1.10" }\n', encoding="utf-8"
    )
    (tmp_path / "infra" / "modules" / "vpc" / "tests").mkdir(parents=True)
    (tmp_path / "infra" / "modules" / "vpc" / "main.tf").write_text('variable "x" {}\n', encoding="utf-8")
    (tmp_path / "infra" / "modules" / "vpc" / "tests" / "vpc.tftest.hcl").write_text(
        'run "ok" {}\n', encoding="utf-8"
    )

    monkeypatch.setattr(shutil, "which", lambda _tool: None)
    monkeypatch.setattr(verify, "run_gates", lambda _g: 0)
    assert verify.main(["--scope", "hook"]) == 0
    assert verify.main(["--scope", "unit"]) == 0

    monkeypatch.setattr(shutil, "which", lambda _tool: "/usr/bin/fake")
    assert verify.main(["--scope", "hook"]) == 0
    monkeypatch.setattr(verify, "run_gates", lambda _g: 1)
    assert verify.main(["--scope", "hook"]) == 1

    # --scope all with unit tests + higher_dirs + all tools present -> pass & fail
    (tmp_path / "tests" / "test_demo.py").write_text("def test_ok(): pass\n", encoding="utf-8")
    monkeypatch.setattr(verify, "run_gates", lambda _g: 0)
    monkeypatch.setattr(verify, "run_parallel_gates", lambda _g: 0)
    assert verify.main(["--scope", "all"]) == 0
    monkeypatch.setattr(verify, "run_gates", lambda _g: 1)
    assert verify.main(["--scope", "all"]) == 1

    # Terraform static check failure inside main()
    (tmp_path / "infra" / "envs" / "prod" / "bad_finops.tf").write_text(
        'resource "aws_cloudwatch_log_group" "g" { name = "/demo" }\n', encoding="utf-8"
    )
    assert verify.main(["--scope", "unit"]) == 1
    (tmp_path / "infra" / "envs" / "prod" / "bad_finops.tf").unlink()

    # Without .tflint.hcl, and with empty infra/ dir
    (tmp_path / ".tflint.hcl").unlink()
    monkeypatch.setattr(verify, "run_gates", lambda _g: 0)
    assert verify.main(["--scope", "unit"]) == 0

    shutil.rmtree(tmp_path / "infra")
    (tmp_path / "infra").mkdir()
    assert verify.main(["--scope", "unit"]) == 0

    # Cover sys.path bootstrap branch and __main__ entrypoint
    scripts_dir = str(REPO_ROOT / "scripts")
    monkeypatch.setattr(sys, "path", [p for p in sys.path if p != scripts_dir])
    monkeypatch.setattr(sys, "argv", ["verify.py", "--scope", "integration"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(str(REPO_ROOT / "scripts" / "verify.py"), run_name="__main__")
    assert exc.value.code == 0
    assert scripts_dir in sys.path


def test_run_parallel_gates_and_skip_terraform_coverage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Empty list returns 0 immediately
    assert verify.run_parallel_gates([]) == 0

    # Direct helper call (main thread) + all parallel gates pass
    monkeypatch.setattr(verify, "run_cmd", lambda _label, _cmd: True)
    label, ok, elapsed = verify._run_timed_gate("Direct", ["echo", "ok"])
    assert label == "Direct" and ok is True and elapsed >= 0.0
    assert verify.run_parallel_gates([("A", ["echo", "a"]), ("B", ["echo", "b"])]) == 0
    out = capsys.readouterr().out
    assert "[PASS] A" in out and "[PASS] B" in out and "Completed 2 parallel gate(s)" in out

    # Failure with GITHUB_ACTIONS=true emits ::error and returns 1
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(verify, "run_cmd", lambda label, _cmd: label != "Bad")
    assert verify.run_parallel_gates([("Good", ["echo"]), ("Bad", ["false"])]) == 1
    captured = capsys.readouterr()
    assert "[PASS] Good" in captured.out
    assert "::error title=Verification Gate Failed::Gate failed: Bad" in captured.out
    assert "[FAIL] Gate failed: Bad" in captured.err
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)

    # --skip-terraform in hook and unit scopes + parallel_tf_gates failure in main()
    monkeypatch.chdir(tmp_path)
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / "docs" / "adr" / "INDEX.md").write_text("# ADR\n", encoding="utf-8")
    (tmp_path / "infra" / "envs" / "prod").mkdir(parents=True)
    (tmp_path / "infra" / "envs" / "prod" / "main.tf").write_text(
        'terraform { required_version = ">= 1.10" }\n', encoding="utf-8"
    )
    monkeypatch.setattr(verify.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(verify, "run_gates", lambda _g: 0)

    assert verify.main(["--scope", "hook", "--skip-terraform"]) == 0
    assert "skipped via --skip-terraform" in capsys.readouterr().out

    assert verify.main(["--scope", "unit", "--skip-terraform"]) == 0
    assert "skipped via --skip-terraform" in capsys.readouterr().out

    # parallel_tf_gates failure path in main()
    monkeypatch.setattr(verify, "run_parallel_gates", lambda _g: 1)
    assert verify.main(["--scope", "unit"]) == 1


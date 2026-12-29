"""Unit tests for additive-only .harness.toml configuration loading in scripts/verify.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_verify():
    spec = importlib.util.spec_from_file_location("verify_config_mod", REPO_ROOT / "scripts" / "verify.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_load_harness_config_absent_returns_empty_defaults(tmp_path: Path) -> None:
    verify = _load_verify()
    cfg, errors = verify.load_harness_config(tmp_path / ".harness.toml")
    assert errors == []
    assert cfg == verify.HarnessConfig()


def test_load_harness_config_valid_additive_config(tmp_path: Path) -> None:
    verify = _load_verify()
    cfg_file = tmp_path / ".harness.toml"
    cfg_file.write_text(
        """
[verify]
extra_skip_dirs = ["node_modules", "dist"]
extra_json_configs = ["config/app.json"]
extra_toml_configs = ["pyproject.toml"]

[[verify.extra_gates]]
name = "Custom Unit Check"
command = ["python3", "-c", "print('ok')"]

[[verify.extra_gates]]
name = "Go Integration Tests"
command = ["go", "test", "./..."]
scope = "integration"
required_tool = "go"
""",
        encoding="utf-8",
    )
    cfg, errors = verify.load_harness_config(cfg_file)
    assert errors == []
    assert cfg.extra_skip_dirs == ("node_modules", "dist")
    assert cfg.extra_json_configs == (Path("config/app.json"),)
    assert cfg.extra_toml_configs == (Path("pyproject.toml"),)
    assert len(cfg.extra_gates) == 2
    assert cfg.extra_gates[0] == verify.ExtraGate(
        name="Custom Unit Check",
        command=("python3", "-c", "print('ok')"),
        scope="unit",
        required_tool=None,
    )
    assert cfg.extra_gates[1] == verify.ExtraGate(
        name="Go Integration Tests",
        command=("go", "test", "./..."),
        scope="integration",
        required_tool="go",
    )


def test_load_harness_config_rejects_unknown_and_weakening_keys(tmp_path: Path) -> None:
    verify = _load_verify()
    cfg_file = tmp_path / ".harness.toml"
    cfg_file.write_text(
        """
[unknown_section]
foo = "bar"

[verify]
disable_secret_scan = true
extra_skip_dirs = "not-a-list"

[[verify.extra_gates]]
name = ""
command = "echo shell-string-not-allowed"
scope = "invalid"
required_tool = ""
extra_key = true
""",
        encoding="utf-8",
    )
    cfg, errors = verify.load_harness_config(cfg_file)
    assert cfg == verify.HarnessConfig()
    joined = "\n".join(errors)
    assert "unknown top-level section(s): unknown_section" in joined
    assert "unknown key(s) in [verify]: disable_secret_scan" in joined
    assert "'verify.extra_skip_dirs' must be a list of non-empty strings" in joined
    assert "unknown key(s): extra_key" in joined
    assert "'name' must be a non-empty string" in joined
    assert "'command' must be a non-empty list of non-empty strings" in joined
    assert "'scope' must be one of" in joined
    assert "'required_tool' must be a non-empty string" in joined


def test_load_harness_config_rejects_malformed_toml(tmp_path: Path) -> None:
    verify = _load_verify()
    cfg_file = tmp_path / ".harness.toml"
    cfg_file.write_text("[verify\nbroken = [1, 2\n", encoding="utf-8")
    _, errors = verify.load_harness_config(cfg_file)
    assert len(errors) == 1
    assert "invalid TOML" in errors[0]


def test_append_extra_gates_respects_scope_and_required_tool(capsys) -> None:
    verify = _load_verify()
    cfg = verify.HarnessConfig(
        extra_gates=(
            verify.ExtraGate("Hook Gate", ("echo", "hook"), scope="hook"),
            verify.ExtraGate("Unit Gate", ("echo", "unit"), scope="unit"),
            verify.ExtraGate(
                "Missing Tool Gate",
                ("nonexistent_tool_xyz", "--check"),
                scope="unit",
                required_tool="nonexistent_tool_xyz",
            ),
            verify.ExtraGate("Integration Gate", ("echo", "int"), scope="integration"),
        )
    )

    hook_gates: list[tuple[str, list[str]]] = []
    verify.append_extra_gates(hook_gates, cfg, "hook", strict_tools=False)
    assert [name for name, _ in hook_gates] == ["Hook Gate"]

    unit_gates: list[tuple[str, list[str]]] = []
    verify.append_extra_gates(unit_gates, cfg, "unit", strict_tools=False)
    assert [name for name, _ in unit_gates] == ["Hook Gate", "Unit Gate"]
    captured = capsys.readouterr()
    assert "[skip] Missing Tool Gate: nonexistent_tool_xyz binary not found on PATH" in captured.out

    strict_unit_gates: list[tuple[str, list[str]]] = []
    verify.append_extra_gates(strict_unit_gates, cfg, "unit", strict_tools=True)
    assert [name for name, _ in strict_unit_gates] == ["Hook Gate", "Unit Gate", "Missing Tool Gate"]

    int_gates: list[tuple[str, list[str]]] = []
    verify.append_extra_gates(int_gates, cfg, "integration", strict_tools=False)
    assert [name for name, _ in int_gates] == ["Integration Gate"]

    all_gates: list[tuple[str, list[str]]] = []
    verify.append_extra_gates(all_gates, cfg, "all", strict_tools=False)
    assert [name for name, _ in all_gates] == ["Hook Gate", "Unit Gate", "Integration Gate"]


def test_repo_starter_harness_toml_valid_and_skip_if_exists() -> None:
    verify = _load_verify()
    starter = REPO_ROOT / ".harness.toml"
    assert starter.is_file(), "starter .harness.toml must exist at repo root"
    cfg, errors = verify.load_harness_config(starter)
    assert errors == []
    assert cfg == verify.HarnessConfig()

    copier_text = (REPO_ROOT / "copier.yaml").read_text(encoding="utf-8")
    assert '- ".harness.toml"' in copier_text


def test_load_harness_config_rejects_path_traversal_and_skip_dir_separators(tmp_path: Path) -> None:
    verify = _load_verify()
    cfg_file = tmp_path / ".harness.toml"
    cfg_file.write_text(
        """
[verify]
extra_skip_dirs = [".", "..", "nested/dir"]
extra_json_configs = ["/etc/passwd", "../../escape.json"]
extra_toml_configs = ["../outside.toml"]
""",
        encoding="utf-8",
    )
    cfg, errors = verify.load_harness_config(cfg_file)
    assert cfg == verify.HarnessConfig()
    joined = "\n".join(errors)
    assert "entry '.' must be a single directory name" in joined
    assert "entry '..' must be a single directory name" in joined
    assert "entry 'nested/dir' must be a single directory name" in joined
    assert "entry '/etc/passwd' must be a repository-relative path" in joined
    assert "entry '../../escape.json' must be a repository-relative path" in joined
    assert "entry '../outside.toml' must be a repository-relative path" in joined


def test_append_extra_gates_honors_verify_skip_extra_gates_env(monkeypatch, capsys) -> None:
    verify = _load_verify()
    monkeypatch.setenv("VERIFY_SKIP_EXTRA_GATES", "true")
    cfg = verify.HarnessConfig(
        extra_gates=(verify.ExtraGate("Hook Gate", ("echo", "hook"), scope="hook"),)
    )
    gates: list[tuple[str, list[str]]] = []
    verify.append_extra_gates(gates, cfg, "hook", strict_tools=True)
    assert gates == []
    captured = capsys.readouterr()
    assert "disabled via VERIFY_SKIP_EXTRA_GATES=true" in captured.out


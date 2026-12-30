#!/usr/bin/env python3
"""Deterministic fail-closed verification gate for agentic edits."""

import argparse
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import tomllib

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _harness_constants import (  # noqa: E402
    ADR_INDEX_PATH,
    DECOUPLED_TEST_DIRS,
    HARNESS_CONFIG_PATH,
    HOOK_SCOPE,
    REQUIRED_AWS_DEFAULT_TAGS,
    SKIP_DIRS,
    VERIFY_SCOPES,
)

SECRET_PATTERNS = [
    re.compile(r"(?:AKIA|ASIA)[0-9A-Z]{16}"),
    re.compile(r"(?i)aws_secret_access_key\s*=\s*['\"][^'\"]+['\"]"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b"),
    re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"),
]

JSON_CONFIG_FILES = [
    Path(".gemini/hooks.json"),
    Path(".claude/settings.json"),
    Path(".devcontainer/devcontainer.json"),
    Path("docs/contracts/github-main-ruleset.json"),
]

TOML_CONFIG_FILES = [
    Path("mise.toml"),
    Path("ruff.toml"),
    HARNESS_CONFIG_PATH,
]

EXTRA_GATE_SCOPES = frozenset({"hook", "unit", "integration"})
ALLOWED_TOP_LEVEL_KEYS = frozenset({"verify"})
ALLOWED_VERIFY_KEYS = frozenset(
    {"extra_skip_dirs", "extra_json_configs", "extra_toml_configs", "extra_gates"}
)
ALLOWED_EXTRA_GATE_KEYS = frozenset({"name", "command", "scope", "required_tool"})


@dataclass(frozen=True)
class ExtraGate:
    """Declarative additive verification gate loaded from ``.harness.toml``."""

    name: str
    command: tuple[str, ...]
    scope: str = "unit"
    required_tool: str | None = None


@dataclass(frozen=True)
class HarnessConfig:
    """Additive-only repository configuration loaded from ``.harness.toml``."""

    extra_skip_dirs: tuple[str, ...] = ()
    extra_json_configs: tuple[Path, ...] = ()
    extra_toml_configs: tuple[Path, ...] = ()
    extra_gates: tuple[ExtraGate, ...] = ()


def _parse_non_empty_str_list(
    raw: object,
    field_name: str,
    config_path: Path,
    errors: list[str],
) -> tuple[str, ...]:
    if not isinstance(raw, list) or not all(isinstance(item, str) and item.strip() for item in raw):
        errors.append(f"{config_path}: '{field_name}' must be a list of non-empty strings")
        return ()
    return tuple(item.strip() for item in raw)


def load_harness_config(config_path: Path = HARNESS_CONFIG_PATH) -> tuple[HarnessConfig, list[str]]:
    """Load and fail-closed validate optional additive-only ``.harness.toml`` config."""
    if not config_path.exists():
        return HarnessConfig(), []

    try:
        data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        return HarnessConfig(), [f"{config_path}: invalid TOML ({exc})"]

    errors: list[str] = []
    unknown_top = sorted(set(data.keys()) - ALLOWED_TOP_LEVEL_KEYS)
    if unknown_top:
        errors.append(
            f"{config_path}: unknown top-level section(s): {', '.join(unknown_top)} "
            "(only [verify] is supported)"
        )

    verify_section = data.get("verify", {})
    if not isinstance(verify_section, dict):
        errors.append(f"{config_path}: '[verify]' must be a TOML table")
        return HarnessConfig(), errors

    unknown_verify = sorted(set(verify_section.keys()) - ALLOWED_VERIFY_KEYS)
    if unknown_verify:
        errors.append(
            f"{config_path}: unknown key(s) in [verify]: {', '.join(unknown_verify)}"
        )

    extra_skip_dirs: tuple[str, ...] = ()
    if "extra_skip_dirs" in verify_section:
        parsed_skips = _parse_non_empty_str_list(
            verify_section["extra_skip_dirs"], "verify.extra_skip_dirs", config_path, errors
        )
        valid_skips: list[str] = []
        for entry in parsed_skips:
            if entry in {".", ".."} or "/" in entry or "\\" in entry:
                errors.append(
                    f"{config_path}: 'verify.extra_skip_dirs' entry '{entry}' must be a single "
                    "directory name without path separators or '.'/'..'"
                )
            else:
                valid_skips.append(entry)
        extra_skip_dirs = tuple(valid_skips)

    def _validate_relative_paths(raw_list: object, field_name: str) -> tuple[Path, ...]:
        parsed = _parse_non_empty_str_list(raw_list, field_name, config_path, errors)
        valid_paths: list[Path] = []
        for raw_p in parsed:
            p = Path(raw_p)
            if p.is_absolute() or "\\" in raw_p or ".." in p.parts:
                errors.append(
                    f"{config_path}: '{field_name}' entry '{raw_p}' must be a repository-relative "
                    "path without '..' traversal"
                )
            else:
                valid_paths.append(p)
        return tuple(valid_paths)

    extra_json_configs: tuple[Path, ...] = ()
    if "extra_json_configs" in verify_section:
        extra_json_configs = _validate_relative_paths(
            verify_section["extra_json_configs"], "verify.extra_json_configs"
        )

    extra_toml_configs: tuple[Path, ...] = ()
    if "extra_toml_configs" in verify_section:
        extra_toml_configs = _validate_relative_paths(
            verify_section["extra_toml_configs"], "verify.extra_toml_configs"
        )

    extra_gates: list[ExtraGate] = []
    if "extra_gates" in verify_section:
        raw_gates = verify_section["extra_gates"]
        if not isinstance(raw_gates, list):
            errors.append(f"{config_path}: 'verify.extra_gates' must be an array of tables")
        else:
            for idx, entry in enumerate(raw_gates, start=1):
                prefix = f"{config_path}: verify.extra_gates[{idx}]"
                if not isinstance(entry, dict):
                    errors.append(f"{prefix} must be a TOML table")
                    continue
                unknown_gate_keys = sorted(set(entry.keys()) - ALLOWED_EXTRA_GATE_KEYS)
                if unknown_gate_keys:
                    errors.append(
                        f"{prefix}: unknown key(s): {', '.join(unknown_gate_keys)}"
                    )
                name = entry.get("name")
                if not isinstance(name, str) or not name.strip():
                    errors.append(f"{prefix}: 'name' must be a non-empty string")
                cmd = entry.get("command")
                if (
                    not isinstance(cmd, list)
                    or not cmd
                    or not all(isinstance(arg, str) and arg.strip() for arg in cmd)
                ):
                    errors.append(
                        f"{prefix}: 'command' must be a non-empty list of non-empty strings (argv array)"
                    )
                scope = entry.get("scope", "unit")
                if not isinstance(scope, str) or scope not in EXTRA_GATE_SCOPES:
                    errors.append(
                        f"{prefix}: 'scope' must be one of {sorted(EXTRA_GATE_SCOPES)}"
                    )
                required_tool = entry.get("required_tool")
                if required_tool is not None and (
                    not isinstance(required_tool, str) or not required_tool.strip()
                ):
                    errors.append(f"{prefix}: 'required_tool' must be a non-empty string")

                if not errors:
                    extra_gates.append(
                        ExtraGate(
                            name=name.strip(),
                            command=tuple(cmd),
                            scope=scope,
                            required_tool=required_tool.strip() if required_tool else None,
                        )
                    )

    if errors:
        return HarnessConfig(), errors

    return (
        HarnessConfig(
            extra_skip_dirs=extra_skip_dirs,
            extra_json_configs=extra_json_configs,
            extra_toml_configs=extra_toml_configs,
            extra_gates=tuple(extra_gates),
        ),
        [],
    )


def is_skip_extra_gates() -> bool:
    return os.getenv("VERIFY_SKIP_EXTRA_GATES", "").strip().lower() in {"1", "true", "yes"}


def append_extra_gates(
    gates: list[tuple[str, list[str]]],
    config: HarnessConfig,
    scope: str,
    strict_tools: bool,
) -> None:
    """Append matching additive ``[[verify.extra_gates]]`` entries for the active scope."""
    allowed_scopes = {
        "hook": {"hook"},
        "unit": {"hook", "unit"},
        "integration": {"integration"},
        "all": {"hook", "unit", "integration"},
    }[scope]

    matching = [gate for gate in config.extra_gates if gate.scope in allowed_scopes]
    if not matching:
        return

    if is_skip_extra_gates():
        print("[skip] Extra gates from .harness.toml: disabled via VERIFY_SKIP_EXTRA_GATES=true")
        return

    for gate in matching:
        if gate.required_tool and not (shutil.which(gate.required_tool) or strict_tools):
            print(
                f"[skip] {gate.name}: {gate.required_tool} binary not found on PATH "
                "(enforced in CI)"
            )
            continue
        gates.append((gate.name, list(gate.command)))


ROOT_USER_RE = re.compile(r"(?im)^\s*USER\s+(?:root|0)(?::\S*)?(?:\s+#.*)?$")
NONROOT_USER_RE = re.compile(r"(?im)^\s*USER\s+\S+")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deterministic fail-closed verification gate.")
    parser.add_argument(
        "--scope",
        choices=VERIFY_SCOPES,
        default="unit",
        help=(
            "Test execution scope: 'hook' (sub-second PostToolUse checks only), "
            "'unit' (default, file/function-scoped gates), "
            "'integration' (decoupled integration/e2e/security suites only), or 'all'."
        ),
    )
    parser.add_argument(
        "--doctor",
        action="store_true",
        help="Run read-only workstation readiness diagnostics and print remediation hints.",
    )
    parser.add_argument(
        "--skip-terraform",
        action="store_true",
        help=(
            "Skip Terraform, TFLint, and Checkov gates (used by CI when a PR has no "
            "infra/ or verification-harness changes while still reporting the required check)."
        ),
    )
    return parser.parse_args(argv)


def has_python_files() -> bool:
    for path in Path(".").rglob("*.py"):
        if not any(part in SKIP_DIRS for part in path.parts) and path.is_file():
            return True
    return False


def is_test_file(path: Path) -> bool:
    return (
        path.is_file()
        and path.suffix == ".py"
        and (path.name.startswith("test_") or path.name.endswith("_test.py"))
    )


def discover_higher_scope_dirs(tests_dir: Path) -> list[Path]:
    if not tests_dir.is_dir():
        return []
    found: list[Path] = []
    for name in DECOUPLED_TEST_DIRS:
        candidate = tests_dir / name
        if candidate.is_dir() and any(is_test_file(p) for p in candidate.rglob("*.py")):
            found.append(candidate)
    return found


def discover_unit_tests(tests_dir: Path) -> list[Path]:
    if not tests_dir.is_dir():
        return []
    decoupled = set(DECOUPLED_TEST_DIRS)
    unit_files: list[Path] = []
    for path in sorted(tests_dir.rglob("*.py")):
        if not is_test_file(path):
            continue
        rel_parts = path.relative_to(tests_dir).parts
        if rel_parts and rel_parts[0] in decoupled:
            continue
        unit_files.append(path)
    return unit_files


def scan_secrets(extra_skip_dirs: tuple[str, ...] = ()) -> list[str]:
    errors: list[str] = []
    skip_dirs = SKIP_DIRS | frozenset(extra_skip_dirs)
    for path in Path(".").rglob("*"):
        if any(part in skip_dirs for part in path.parts) or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for idx, line in enumerate(text.splitlines(), start=1):
            for pat in SECRET_PATTERNS:
                if pat.search(line):
                    errors.append(f"{path}:{idx}: potential hardcoded secret")
    return errors


def validate_json_configs(extra_paths: tuple[Path, ...] = ()) -> list[str]:
    errors: list[str] = []
    for path in (*JSON_CONFIG_FILES, *extra_paths):
        if not path.exists():
            continue
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{path}: invalid JSON ({exc})")
    return errors


def validate_toml_configs(extra_paths: tuple[Path, ...] = ()) -> list[str]:
    errors: list[str] = []
    for path in (*TOML_CONFIG_FILES, *extra_paths):
        if not path.exists():
            continue
        try:
            tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            errors.append(f"{path}: invalid TOML ({exc})")
    return errors


FROM_LINE_RE = re.compile(r"(?i)^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+(\S+))?\s*$")
SHA256_DIGEST_RE = re.compile(r"@sha256:[0-9a-f]{64}$")


def validate_dockerfile() -> list[str]:
    dockerfile = Path("Dockerfile")
    if not dockerfile.exists():
        return []

    errors: list[str] = []
    if not Path(".dockerignore").exists():
        errors.append("Dockerfile exists without a companion .dockerignore file")

    text = dockerfile.read_text(encoding="utf-8")
    declared_stages: set[str] = set()
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        match = FROM_LINE_RE.match(raw_line)
        if not match:
            continue
        image = match.group(1)
        stage = match.group(2)
        image_lower = image.lower()
        if (
            image_lower != "scratch"
            and image_lower not in declared_stages
            and not SHA256_DIGEST_RE.search(image)
        ):
            errors.append(
                f"Dockerfile:{line_no}: base image '{image}' must be pinned to an immutable "
                "@sha256:<64-hex> digest"
            )
        if stage:
            declared_stages.add(stage.lower())

    stages = re.split(r"(?im)^\s*FROM\s+", text)
    if len(stages) < 2:
        errors.append("Dockerfile has no valid FROM stage")
        return errors

    final_stage = stages[-1]
    if ROOT_USER_RE.search(final_stage):
        errors.append("Dockerfile final stage must not run as root (USER root / USER 0)")
    elif not NONROOT_USER_RE.search(final_stage):
        errors.append("Dockerfile final stage must declare an explicit non-root USER")

    return errors


def is_strict_tools() -> bool:
    return os.getenv("VERIFY_STRICT_TOOLS", "").strip().lower() == "true"


def run_cmd(label: str, cmd: list[str]) -> bool:
    print(f"[gate] {label}: {' '.join(cmd)}")
    try:
        proc = subprocess.run(cmd, text=True)
    except FileNotFoundError:
        print(f"[FAIL] {label}: required binary '{cmd[0]}' not found on PATH", file=sys.stderr)
        return False
    return proc.returncode == 0


GATE_FIX_HINTS: dict[str, str] = {
    "Ruff Python Lint": "Run 'ruff check --fix .' to auto-fix lint issues.",
    "Terraform Format": "Run 'terraform fmt -recursive infra' to format Terraform files.",
    "ADR Index Check": "Create docs/adr/INDEX.md or run 'python3 scripts/scaffold.py adr <slug>'.",
    "Gitleaks Secret Scan": "Remove hardcoded secrets, rotate exposed credentials, and use env vars or a secrets manager.",
}


def run_gates(gates: list[tuple[str, list[str]]]) -> int:
    total_start = time.monotonic()
    for label, cmd in gates:
        gate_start = time.monotonic()
        ok = run_cmd(label, cmd)
        elapsed = time.monotonic() - gate_start
        if not ok:
            msg = f"Gate failed: {label}"
            print(f"[FAIL] {msg} ({elapsed:.2f}s)", file=sys.stderr)
            hint = GATE_FIX_HINTS.get(label)
            if hint:
                print(f"  Hint: {hint}", file=sys.stderr)
            if os.getenv("GITHUB_ACTIONS") == "true":
                print(f"::error title=Verification Gate Failed::{msg}")
            return 1
        print(f"[PASS] {label} ({elapsed:.2f}s)")
    total_elapsed = time.monotonic() - total_start
    if gates:
        print(f"[INFO] Completed {len(gates)} gate(s) in {total_elapsed:.2f}s")
    return 0


def _run_timed_gate(label: str, cmd: list[str]) -> tuple[str, bool, float]:
    start = time.monotonic()
    ok = run_cmd(label, cmd)
    return label, ok, time.monotonic() - start


def run_parallel_gates(gates: list[tuple[str, list[str]]], max_workers: int = 4) -> int:
    """Execute independent read-only gates concurrently and report results in deterministic order."""
    if not gates:
        return 0
    total_start = time.monotonic()
    workers = min(max_workers, len(gates))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(_run_timed_gate, label, cmd) for label, cmd in gates]
        results = [future.result() for future in futures]

    failed = False
    for label, ok, elapsed in results:
        if not ok:
            failed = True
            msg = f"Gate failed: {label}"
            print(f"[FAIL] {msg} ({elapsed:.2f}s)", file=sys.stderr)
            if os.getenv("GITHUB_ACTIONS") == "true":
                print(f"::error title=Verification Gate Failed::{msg}")
        else:
            print(f"[PASS] {label} ({elapsed:.2f}s)")

    if failed:
        return 1
    total_elapsed = time.monotonic() - total_start
    print(f"[INFO] Completed {len(gates)} parallel gate(s) in {total_elapsed:.2f}s")
    return 0


@dataclass(frozen=True)
class StaticCheck:
    """Declarative offline static check executed by ``run_static_checks``."""

    label: str
    check_fn: Callable[[], list[str]]
    hint: str | None = None


_SECRET_HINT = "Remove hardcoded credentials/keys and move secrets to environment variables or a secrets manager."
_JSON_HINT = "Fix JSON syntax errors (verify with 'python3 -m json.tool <file>')."
_TOML_HINT = "Fix TOML syntax errors (verify with Python tomllib)."
_DOCKER_HINT = "Ensure .dockerignore exists, pin external FROM images to @sha256:<64-hex>, and set a non-root USER."

HOOK_STATIC_CHECKS: list[StaticCheck] = [
    StaticCheck("Secret scan failed", scan_secrets, hint=_SECRET_HINT),
    StaticCheck("JSON config validation failed", validate_json_configs, hint=_JSON_HINT),
    StaticCheck("TOML config validation failed", validate_toml_configs, hint=_TOML_HINT),
    StaticCheck("Dockerfile hardening validation failed", validate_dockerfile, hint=_DOCKER_HINT),
]


def build_hook_static_checks(config: HarnessConfig) -> list[StaticCheck]:
    """Build the hook-tier static checks incorporating additive ``.harness.toml`` settings."""
    return [
        StaticCheck("Secret scan failed", lambda: scan_secrets(config.extra_skip_dirs), hint=_SECRET_HINT),
        StaticCheck(
            "JSON config validation failed",
            lambda: validate_json_configs(config.extra_json_configs),
            hint=_JSON_HINT,
        ),
        StaticCheck(
            "TOML config validation failed",
            lambda: validate_toml_configs(config.extra_toml_configs),
            hint=_TOML_HINT,
        ),
        StaticCheck("Dockerfile hardening validation failed", validate_dockerfile, hint=_DOCKER_HINT),
    ]


def run_static_checks(checks: list[StaticCheck]) -> int:
    """Execute all static checks, aggregate all failures, and emit uniform CI annotations."""
    failed = False
    for check in checks:
        errors = check.check_fn()
        if errors:
            failed = True
            print(f"[FAIL] {check.label}:", file=sys.stderr)
            for err in errors:
                print(f"  - {err}", file=sys.stderr)
            if check.hint:
                print(f"  Hint: {check.hint}", file=sys.stderr)
            if os.getenv("GITHUB_ACTIONS") == "true":
                print(f"::error title=Verification Gate Failed::{check.label}")
    return 1 if failed else 0


def discover_terraform_roots(infra_dir: Path) -> list[Path]:
    """Discover standalone Terraform root directories under ``infra/`` (excluding ``modules/``)."""
    if not infra_dir.exists():
        return []

    roots: list[Path] = []
    if any(infra_dir.glob("*.tf")):
        roots.append(infra_dir)

    envs_dir = infra_dir / "envs"
    if envs_dir.is_dir():
        for env_dir in sorted(envs_dir.iterdir()):
            if env_dir.is_dir() and not env_dir.name.startswith(".") and any(env_dir.glob("*.tf")):
                roots.append(env_dir)

    for child in sorted(infra_dir.iterdir()):
        if (
            child.is_dir()
            and child.name not in {"envs", "modules"}
            and not child.name.startswith(".")
            and any(child.glob("*.tf"))
        ):
            roots.append(child)

    return sorted(set(roots), key=lambda p: p.as_posix())


def discover_terraform_test_dirs(infra_dir: Path) -> list[Path]:
    """Discover Terraform root or module directories under ``infra/`` containing ``*.tftest.hcl`` suites."""
    if not infra_dir.exists():
        return []

    test_dirs: set[Path] = set()
    for tf_test in sorted(infra_dir.rglob("*.tftest.hcl")):
        if any(part in SKIP_DIRS for part in tf_test.parts) or not tf_test.is_file():
            continue
        parent = tf_test.parent
        target = parent.parent if parent.name == "tests" and parent != infra_dir else parent
        test_dirs.add(target)

    return sorted(test_dirs, key=lambda p: p.as_posix())


def validate_terraform_lockfiles(infra_dir: Path) -> list[str]:
    """Enforce .terraform.lock.hcl hygiene: required on roots with required_providers, forbidden in modules/."""
    if not infra_dir.exists():
        return []

    errors: list[str] = []
    modules_dir = infra_dir / "modules"
    if modules_dir.is_dir():
        for lockfile in sorted(modules_dir.rglob(".terraform.lock.hcl")):
            errors.append(
                f"{lockfile.as_posix()}: reusable modules under infra/modules/ must not commit .terraform.lock.hcl"
            )

    for root in discover_terraform_roots(infra_dir):
        declares_providers = False
        for tf_file in sorted(root.glob("*.tf")):
            try:
                content = tf_file.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if re.search(r"\brequired_providers\b", content):
                declares_providers = True
                break
        if declares_providers and not (root / ".terraform.lock.hcl").is_file():
            errors.append(
                f"{root.as_posix()}: missing .terraform.lock.hcl for Terraform root declaring required_providers "
                f"(run: terraform -chdir={root.as_posix()} providers lock -platform=linux_amd64 -platform=darwin_arm64)"
            )

    return errors


PROVIDER_AWS_RE = re.compile(r'^\s*provider\s+"aws"\s*\{')
CW_LOG_GROUP_RE = re.compile(r'^\s*resource\s+"aws_cloudwatch_log_group"\s+"[^"]+"\s*\{')
GP2_VOLUME_RE = re.compile(r'\b(?:volume_type|storage_type)\s*=\s*"gp2"')
LEGACY_INSTANCE_RE = re.compile(r'\b(?:instance_type|instance_class)\s*=\s*"((?:db\.)?(?:t2|m4|c4|r4)\.[^"]+)"')
FINOPS_IGNORE_RETENTION_RE = re.compile(r"(?i)#\s*finops:ignore=retention\b")


def _strip_hcl_comment(line: str) -> str:
    """Strip # or // comments outside quoted strings."""
    in_quote = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_quote:
            escaped = True
            continue
        if ch == '"':
            in_quote = not in_quote
            continue
        if not in_quote:
            if ch == "#":
                return line[:idx]
            if ch == "/" and idx + 1 < len(line) and line[idx + 1] == "/":
                return line[:idx]
    return line


def _extract_hcl_blocks(text: str, header_re: re.Pattern[str]) -> list[tuple[int, str, str]]:
    """Extract brace-balanced HCL blocks matching ``header_re`` as ``(line_no, prev_line, block_text)``."""
    lines = text.splitlines()
    blocks: list[tuple[int, str, str]] = []
    idx = 0
    while idx < len(lines):
        if header_re.match(lines[idx]):
            start_line = idx + 1
            prev_line = lines[idx - 1] if idx > 0 else ""
            depth = 0
            collected: list[str] = []
            while idx < len(lines):
                line = lines[idx]
                collected.append(line)
                code = _strip_hcl_comment(line)
                depth += code.count("{") - code.count("}")
                idx += 1
                if depth <= 0:
                    break
            blocks.append((start_line, prev_line, "\n".join(collected)))
        else:
            idx += 1
    return blocks


def validate_terraform_finops(infra_dir: Path) -> list[str]:
    """Enforce offline fail-closed Terraform FinOps cost-hygiene guardrails under ``infra/``."""
    if not infra_dir.exists():
        return []

    errors: list[str] = []
    for tf_file in sorted(infra_dir.rglob("*.tf")):
        if any(part in SKIP_DIRS for part in tf_file.parts) or not tf_file.is_file():
            continue
        try:
            text = tf_file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        rel = tf_file.as_posix()

        # 1. provider "aws" must declare default_tags with Project, Environment, ManagedBy, Owner
        for line_no, _prev, block in _extract_hcl_blocks(text, PROVIDER_AWS_RE):
            dt_blocks = _extract_hcl_blocks(block, re.compile(r"^\s*default_tags\s*\{"))
            if not dt_blocks:
                errors.append(
                    f"{rel}:{line_no}: provider \"aws\" must declare default_tags with "
                    f"{', '.join(REQUIRED_AWS_DEFAULT_TAGS)} (Rule 4)"
                )
            else:
                dt_body = "\n".join(b[2] for b in dt_blocks)
                missing = [
                    key
                    for key in REQUIRED_AWS_DEFAULT_TAGS
                    if not re.search(rf'(?:^|[\s{{,])"?{key}"?\s*=', dt_body, flags=re.MULTILINE)
                ]
                if missing:
                    errors.append(
                        f"{rel}:{line_no}: provider \"aws\" default_tags missing required keys: "
                        f"{', '.join(missing)} (Rule 4)"
                    )

        # 2. aws_cloudwatch_log_group must set explicit retention_in_days (unless # finops:ignore=retention)
        for line_no, prev_line, block in _extract_hcl_blocks(text, CW_LOG_GROUP_RE):
            if FINOPS_IGNORE_RETENTION_RE.search(prev_line) or FINOPS_IGNORE_RETENTION_RE.search(block):
                continue
            code_lines = "\n".join(_strip_hcl_comment(ln) for ln in block.splitlines())
            if not re.search(r"\bretention_in_days\s*=", code_lines):
                errors.append(
                    f"{rel}:{line_no}: aws_cloudwatch_log_group must set explicit retention_in_days "
                    "(or annotate with '# finops:ignore=retention' if indefinite retention is required)"
                )

        # 3 & 4. Block legacy gp2 storage and previous-generation EC2/RDS instance families
        for line_no, raw_line in enumerate(text.splitlines(), start=1):
            code = _strip_hcl_comment(raw_line)
            if GP2_VOLUME_RE.search(code):
                errors.append(
                    f"{rel}:{line_no}: legacy gp2 volume/storage type detected; use gp3 instead"
                )
            inst_match = LEGACY_INSTANCE_RE.search(code)
            if inst_match:
                errors.append(
                    f"{rel}:{line_no}: legacy instance type '{inst_match.group(1)}' detected; "
                    "use current-generation families (e.g., t3/t4g, m6i/m7g, c7g, r7g)"
                )

    return errors


def run_doctor() -> int:
    """Run read-only workstation readiness checks and print actionable remediation hints."""
    failed = False
    warnings = 0

    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    if (sys.version_info.major, sys.version_info.minor) >= (3, 12):
        print(f"[OK] Python: {py_ver} (>= 3.12)")
    else:
        failed = True
        print(
            f"[FAIL] Python: {py_ver} (< 3.12 required) -> run 'mise install'",
            file=sys.stderr,
        )

    if ADR_INDEX_PATH.exists():
        print(f"[OK] ADR Index: {ADR_INDEX_PATH.as_posix()} present")
    else:
        failed = True
        print(f"[FAIL] ADR Index: missing {ADR_INDEX_PATH.as_posix()}", file=sys.stderr)

    _, config_errors = load_harness_config()
    if config_errors:
        failed = True
        print("[FAIL] Harness Config:", file=sys.stderr)
        for err in config_errors:
            print(f"  - {err}", file=sys.stderr)
    elif HARNESS_CONFIG_PATH.exists():
        print(f"[OK] Harness Config: {HARNESS_CONFIG_PATH.as_posix()} valid")
    else:
        print("[OK] Harness Config: not present (using defaults)")

    if Path(".git").exists() and shutil.which("git"):
        proc = subprocess.run(
            ["git", "config", "--get", "core.hooksPath"],
            capture_output=True,
            text=True,
            check=False,
        )
        hooks_path = proc.stdout.strip()
        if hooks_path == ".githooks":
            print("[OK] Git Hooks: core.hooksPath is '.githooks'")
        else:
            warnings += 1
            current = hooks_path or "<unset>"
            print(
                f"[WARN] Git Hooks: core.hooksPath is {current} -> "
                "run 'mise run setup-hooks' (or 'git config core.hooksPath .githooks')"
            )

    mise_path = Path("mise.toml")
    if mise_path.exists():
        try:
            mise_data = tomllib.loads(mise_path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            failed = True
            print(f"[FAIL] mise.toml: invalid TOML ({exc})", file=sys.stderr)
        else:
            tools = mise_data.get("tools", {})
            if isinstance(tools, dict):
                for tool_name, version in tools.items():
                    binary = "python3" if tool_name == "python" and not shutil.which("python") else tool_name
                    resolved = shutil.which(binary)
                    if resolved:
                        print(f"[OK] Tool '{tool_name}' (pinned {version}): {resolved}")
                    else:
                        warnings += 1
                        print(
                            f"[WARN] Tool '{tool_name}' (pinned {version}): "
                            "not found on PATH -> run 'mise install'"
                        )

    if failed:
        print("[FAIL] Doctor found blocking issues above.", file=sys.stderr)
        return 1
    if warnings:
        print(f"[PASS] Doctor completed with {warnings} warning(s).")
    else:
        print("[PASS] Doctor: workstation is ready.")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.doctor:
        return run_doctor()
    tests_dir = Path("tests")
    strict_tools = is_strict_tools()

    harness_config, config_errors = load_harness_config()
    if config_errors:
        run_static_checks(
            [StaticCheck("Harness config validation failed", lambda: config_errors)]
        )
        return 1

    if args.scope == "integration":
        higher_dirs = discover_higher_scope_dirs(tests_dir)
        integration_gates: list[tuple[str, list[str]]] = []
        if higher_dirs:
            integration_gates.append(
                (
                    "Higher-Scope Pytest Suite",
                    ["pytest", "-q", *[d.as_posix() for d in higher_dirs]],
                )
            )
        else:
            print(
                "[skip] Higher-Scope Pytest Suite: no tests found under "
                "tests/integration, tests/e2e, or tests/security"
            )
        append_extra_gates(integration_gates, harness_config, "integration", strict_tools)
        if not integration_gates:
            print("[PASS] All deterministic gates succeeded.")
            return 0
        rc = run_gates(integration_gates)
        if rc != 0:
            return rc
        print("[PASS] All deterministic gates succeeded.")
        return 0

    if run_static_checks(build_hook_static_checks(harness_config)) != 0:
        return 1

    gates: list[tuple[str, list[str]]] = [
        ("ADR Index Check", ["python3", "-c", f"assert __import__('pathlib').Path({ADR_INDEX_PATH.as_posix()!r}).exists()"]),
    ]

    if has_python_files():
        if shutil.which("ruff") or strict_tools:
            gates.append(("Ruff Python Lint", ["ruff", "check", "."]))
        else:
            print("[skip] Ruff Python Lint: ruff binary not found on PATH (enforced in CI)")

    if args.scope == HOOK_SCOPE:
        infra_dir = Path("infra")
        if args.skip_terraform:
            print("[skip] Terraform Format: skipped via --skip-terraform")
        elif infra_dir.exists() and any(infra_dir.rglob("*.tf")):
            if shutil.which("terraform") or strict_tools:
                gates.append(("Terraform Format", ["terraform", "fmt", "-check", "-recursive", "infra"]))
            else:
                print("[skip] Terraform Format: terraform binary not found on PATH")
        append_extra_gates(gates, harness_config, HOOK_SCOPE, strict_tools)
        print(
            "[skip] Heavyweight gates (Gitleaks, Pytest, Semgrep, Trivy, Terraform Init/Validate, "
            "TFLint, Checkov): deferred in --scope hook (run python3 scripts/verify.py before commit/push)"
        )
        rc = run_gates(gates)
        if rc != 0:
            return rc
        print("[PASS] All deterministic gates succeeded.")
        return 0

    if shutil.which("gitleaks") or strict_tools:
        gates.append(
            (
                "Gitleaks Secret Scan",
                ["gitleaks", "dir", "--no-banner", "--redact", "--exit-code", "1", "."],
            )
        )
    else:
        print("[skip] Gitleaks Secret Scan: gitleaks binary not found on PATH (enforced in CI)")

    if tests_dir.exists():
        unit_tests = discover_unit_tests(tests_dir)
        higher_dirs = discover_higher_scope_dirs(tests_dir)
        ignore_flags = [
            f"--ignore={(tests_dir / name).as_posix()}"
            for name in DECOUPLED_TEST_DIRS
            if (tests_dir / name).exists()
        ]
        if unit_tests:
            gates.append(("Pytest Suite", ["pytest", "-q", *ignore_flags]))
        elif args.scope == "unit" or not higher_dirs:
            print("[skip] Pytest Suite: no test_*.py or *_test.py files found in tests/")

        if higher_dirs:
            if args.scope == "all":
                gates.append(
                    (
                        "Higher-Scope Pytest Suite",
                        ["pytest", "-q", *[d.as_posix() for d in higher_dirs]],
                    )
                )
            else:
                listed = ", ".join(d.as_posix() for d in higher_dirs)
                print(
                    f"[skip] Higher-Scope Pytest ({listed}): excluded in --scope unit "
                    "(run with --scope integration or --scope all)"
                )

    python_app_dirs = [
        str(d)
        for d in (Path("app"), Path("src"))
        if d.exists() and any(d.rglob("*.py"))
    ]
    if python_app_dirs:
        if shutil.which("semgrep") or strict_tools:
            gates.append(
                (
                    "Semgrep SAST",
                    [
                        "semgrep",
                        "--config",
                        "p/python",
                        "--config",
                        "p/owasp-top-ten",
                        "--error",
                        "--quiet",
                        *python_app_dirs,
                    ],
                )
            )
        else:
            print("[skip] Semgrep SAST: semgrep binary not found on PATH (enforced in CI)")

    if Path("Dockerfile").exists():
        if shutil.which("trivy") or strict_tools:
            gates.append(
                (
                    "Trivy Config",
                    ["trivy", "config", "--severity", "CRITICAL,HIGH", "--exit-code", "1", "Dockerfile"],
                )
            )
        else:
            print("[skip] Trivy Config: trivy binary not found on PATH (enforced in CI)")

    parallel_tf_gates: list[tuple[str, list[str]]] = []
    infra_dir = Path("infra")
    if args.skip_terraform:
        print("[skip] Terraform, TFLint & Checkov: skipped via --skip-terraform")
    elif infra_dir.exists() and any(infra_dir.rglob("*.tf")):
        terraform_static_checks = [
            StaticCheck(
                "Terraform lockfile validation failed",
                lambda: validate_terraform_lockfiles(infra_dir),
            ),
            StaticCheck(
                "Terraform FinOps static validation failed",
                lambda: validate_terraform_finops(infra_dir),
            ),
        ]
        if run_static_checks(terraform_static_checks) != 0:
            return 1

        if shutil.which("terraform") or strict_tools:
            gates.append(("Terraform Format", ["terraform", "fmt", "-check", "-recursive", "infra"]))

            tf_roots = discover_terraform_roots(infra_dir)
            for root in tf_roots:
                gates.append(
                    (
                        f"Terraform Init ({root})",
                        ["terraform", f"-chdir={root}", "init", "-backend=false", "-input=false"],
                    )
                )
                parallel_tf_gates.append(
                    (f"Terraform Validate ({root})", ["terraform", f"-chdir={root}", "validate"])
                )

            initialized_roots = {r.as_posix() for r in tf_roots}
            for test_dir in discover_terraform_test_dirs(infra_dir):
                if test_dir.as_posix() not in initialized_roots:
                    gates.append(
                        (
                            f"Terraform Init ({test_dir})",
                            ["terraform", f"-chdir={test_dir}", "init", "-backend=false", "-input=false"],
                        )
                    )
                parallel_tf_gates.append(
                    (f"Terraform Test ({test_dir})", ["terraform", f"-chdir={test_dir}", "test"])
                )
        else:
            print("[skip] Terraform Format/Init/Validate: terraform binary not found on PATH (enforced in CI)")

        if Path(".tflint.hcl").exists():
            if shutil.which("tflint") or strict_tools:
                gates.append(("TFLint Init", ["tflint", "--init"]))
                gates.append(("TFLint Recursive", ["tflint", "--recursive"]))
            else:
                print("[skip] TFLint: tflint binary not found on PATH (enforced in CI)")
        else:
            print("[skip] TFLint: no .tflint.hcl found at repo root")

        if shutil.which("checkov") or strict_tools:
            gates.append(("Checkov Policy", ["checkov", "-d", "infra", "--framework", "terraform", "--compact", "--quiet"]))
        else:
            print("[skip] Checkov Policy: checkov binary not found on PATH (enforced in CI)")
    elif infra_dir.exists():
        print("[skip] Terraform & Checkov: no .tf files found in infra/")

    append_extra_gates(gates, harness_config, args.scope, strict_tools)

    rc = run_gates(gates)
    if rc != 0:
        return rc
    if parallel_tf_gates:
        rc = run_parallel_gates(parallel_tf_gates)
        if rc != 0:
            return rc

    print("[PASS] All deterministic gates succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

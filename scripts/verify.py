#!/usr/bin/env python3
"""Deterministic fail-closed verification gate for agentic edits."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tomllib

SECRET_PATTERNS = [
    re.compile(r"(?:AKIA|ASIA)[0-9A-Z]{16}"),
    re.compile(r"(?i)aws_secret_access_key\s*=\s*['\"][^'\"]+['\"]"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b"),
    re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"),
]

SKIP_DIRS = {".git", ".terraform", "__pycache__", ".venv"}

JSON_CONFIG_FILES = [
    Path(".gemini/hooks.json"),
    Path(".claude/settings.json"),
    Path(".devcontainer/devcontainer.json"),
    Path("docs/contracts/github-main-ruleset.json"),
]

TOML_CONFIG_FILES = [
    Path("mise.toml"),
    Path("ruff.toml"),
]

DECOUPLED_TEST_DIRS = ("integration", "e2e", "security")

ROOT_USER_RE = re.compile(r"(?im)^\s*USER\s+(?:root|0)(?::\S*)?(?:\s+#.*)?$")
NONROOT_USER_RE = re.compile(r"(?im)^\s*USER\s+\S+")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deterministic fail-closed verification gate.")
    parser.add_argument(
        "--scope",
        choices=("hook", "unit", "integration", "all"),
        default="unit",
        help=(
            "Test execution scope: 'hook' (sub-second PostToolUse checks only), "
            "'unit' (default, file/function-scoped gates), "
            "'integration' (decoupled integration/e2e/security suites only), or 'all'."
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


def scan_secrets() -> list[str]:
    errors: list[str] = []
    for path in Path(".").rglob("*"):
        if any(part in SKIP_DIRS for part in path.parts) or not path.is_file():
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


def validate_json_configs() -> list[str]:
    errors: list[str] = []
    for path in JSON_CONFIG_FILES:
        if not path.exists():
            continue
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{path}: invalid JSON ({exc})")
    return errors


def validate_toml_configs() -> list[str]:
    errors: list[str] = []
    for path in TOML_CONFIG_FILES:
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


def run_gates(gates: list[tuple[str, list[str]]]) -> int:
    for label, cmd in gates:
        if not run_cmd(label, cmd):
            msg = f"Gate failed: {label}"
            print(f"[FAIL] {msg}", file=sys.stderr)
            if os.getenv("GITHUB_ACTIONS") == "true":
                print(f"::error title=Verification Gate Failed::{msg}")
            return 1
    return 0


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


REQUIRED_AWS_DEFAULT_TAGS = ("Project", "Environment", "ManagedBy", "Owner")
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


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    tests_dir = Path("tests")
    strict_tools = is_strict_tools()

    if args.scope == "integration":
        higher_dirs = discover_higher_scope_dirs(tests_dir)
        if not higher_dirs:
            print(
                "[skip] Higher-Scope Pytest Suite: no tests found under "
                "tests/integration, tests/e2e, or tests/security"
            )
            print("[PASS] All deterministic gates succeeded.")
            return 0
        rc = run_gates(
            [
                (
                    "Higher-Scope Pytest Suite",
                    ["pytest", "-q", *[d.as_posix() for d in higher_dirs]],
                )
            ]
        )
        if rc != 0:
            return rc
        print("[PASS] All deterministic gates succeeded.")
        return 0

    secret_hits = scan_secrets()
    if secret_hits:
        print("[FAIL] Secret scan failed:", file=sys.stderr)
        for hit in secret_hits:
            print(f"  - {hit}", file=sys.stderr)
        return 1

    json_errors = validate_json_configs()
    if json_errors:
        print("[FAIL] JSON config validation failed:", file=sys.stderr)
        for err in json_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    toml_errors = validate_toml_configs()
    if toml_errors:
        print("[FAIL] TOML config validation failed:", file=sys.stderr)
        for err in toml_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    docker_errors = validate_dockerfile()
    if docker_errors:
        print("[FAIL] Dockerfile hardening validation failed:", file=sys.stderr)
        for err in docker_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    gates: list[tuple[str, list[str]]] = [
        ("ADR Index Check", ["python3", "-c", "assert __import__('pathlib').Path('docs/adr/INDEX.md').exists()"]),
    ]

    if has_python_files():
        if shutil.which("ruff") or strict_tools:
            gates.append(("Ruff Python Lint", ["ruff", "check", "."]))
        else:
            print("[skip] Ruff Python Lint: ruff binary not found on PATH (enforced in CI)")

    if args.scope == "hook":
        infra_dir = Path("infra")
        if infra_dir.exists() and any(infra_dir.rglob("*.tf")):
            if shutil.which("terraform") or strict_tools:
                gates.append(("Terraform Format", ["terraform", "fmt", "-check", "-recursive", "infra"]))
            else:
                print("[skip] Terraform Format: terraform binary not found on PATH")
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

    infra_dir = Path("infra")
    if infra_dir.exists() and any(infra_dir.rglob("*.tf")):
        lockfile_errors = validate_terraform_lockfiles(infra_dir)
        if lockfile_errors:
            print("[FAIL] Terraform lockfile validation failed:", file=sys.stderr)
            for err in lockfile_errors:
                print(f"  - {err}", file=sys.stderr)
            if os.getenv("GITHUB_ACTIONS") == "true":
                print("::error title=Verification Gate Failed::Terraform lockfile validation failed")
            return 1

        finops_errors = validate_terraform_finops(infra_dir)
        if finops_errors:
            print("[FAIL] Terraform FinOps static validation failed:", file=sys.stderr)
            for err in finops_errors:
                print(f"  - {err}", file=sys.stderr)
            if os.getenv("GITHUB_ACTIONS") == "true":
                print("::error title=Verification Gate Failed::Terraform FinOps static validation failed")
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
                gates.append((f"Terraform Validate ({root})", ["terraform", f"-chdir={root}", "validate"]))

            initialized_roots = {r.as_posix() for r in tf_roots}
            for test_dir in discover_terraform_test_dirs(infra_dir):
                if test_dir.as_posix() not in initialized_roots:
                    gates.append(
                        (
                            f"Terraform Init ({test_dir})",
                            ["terraform", f"-chdir={test_dir}", "init", "-backend=false", "-input=false"],
                        )
                    )
                gates.append((f"Terraform Test ({test_dir})", ["terraform", f"-chdir={test_dir}", "test"]))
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

    rc = run_gates(gates)
    if rc != 0:
        return rc

    print("[PASS] All deterministic gates succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

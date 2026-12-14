#!/usr/bin/env python3
"""Deterministic fail-closed verification gate for agentic edits."""

import json
import re
import subprocess
import sys
from pathlib import Path

SECRET_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"(?i)aws_secret_access_key\s*=\s*['\"][^'\"]+['\"]"),
]

SKIP_DIRS = {".git", ".terraform", "__pycache__", ".venv"}

JSON_CONFIG_FILES = [
    Path(".gemini/hooks.json"),
    Path(".claude/settings.json"),
]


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
                    errors.append(f"{path}:{idx}: potential hardcoded AWS secret")
    return errors


def validate_json_configs() -> list[str]:
    errors: list[str] = []
    for path in JSON_CONFIG_FILES:
        if not path.is_file():
            errors.append(f"{path}: missing required JSON config")
            continue
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            errors.append(f"{path}: invalid JSON ({exc})")
    return errors


def discover_terraform_envs(infra_dir: Path) -> list[Path]:
    envs_dir = infra_dir / "envs"
    if not envs_dir.is_dir():
        return []
    return sorted(
        p
        for p in envs_dir.iterdir()
        if p.is_dir()
        and not p.name.startswith(".")
        and (any(p.glob("*.tf")) or any(p.glob("*.tf.json")))
    )


def run_cmd(label: str, cmd: list[str]) -> bool:
    print(f"[gate] {label}: {' '.join(cmd)}")
    proc = subprocess.run(cmd, text=True)
    return proc.returncode == 0


def main() -> int:
    secret_hits = scan_secrets()
    if secret_hits:
        print("[FAIL] Secret scan failed:", file=sys.stderr)
        for hit in secret_hits:
            print(f"  - {hit}", file=sys.stderr)
        return 1

    print(f"[gate] JSON Syntax Check: {', '.join(str(p) for p in JSON_CONFIG_FILES)}")
    json_errors = validate_json_configs()
    if json_errors:
        print("[FAIL] JSON syntax check failed:", file=sys.stderr)
        for err in json_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    gates: list[tuple[str, list[str]]] = [
        ("ADR Index Check", ["python3", "-c", "assert __import__('pathlib').Path('docs/adr/INDEX.md').exists()"]),
    ]

    tests_dir = Path("tests")
    has_tests = tests_dir.is_dir() and (
        any(tests_dir.rglob("test_*.py")) or any(tests_dir.rglob("*_test.py"))
    )
    if has_tests:
        gates.append(("Pytest Suite", ["pytest", "-q"]))
    else:
        print("[skip] Pytest Suite: no test_*.py or *_test.py files found in tests/")

    infra_dir = Path("infra")
    if infra_dir.is_dir():
        gates.append(("Terraform Format", ["terraform", "fmt", "-check", "-recursive", "infra"]))

        env_dirs = discover_terraform_envs(infra_dir)
        if env_dirs:
            for env_dir in env_dirs:
                gates.extend([
                    (
                        f"Terraform Init ({env_dir.name})",
                        ["terraform", f"-chdir={env_dir.as_posix()}", "init", "-backend=false", "-input=false"],
                    ),
                    (
                        f"Terraform Validate ({env_dir.name})",
                        ["terraform", f"-chdir={env_dir.as_posix()}", "validate"],
                    ),
                ])
        else:
            print("[skip] Terraform Validate: no root environments with *.tf files found under infra/envs/")

        gates.append(("Checkov Policy", ["checkov", "-d", "infra", "--framework", "terraform", "--quiet"]))

    for label, cmd in gates:
        if not run_cmd(label, cmd):
            print(f"[FAIL] Gate failed: {label}", file=sys.stderr)
            return 1

    print("[PASS] All deterministic gates succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Deterministic fail-closed verification gate for agentic edits."""

import re
import subprocess
import sys
from pathlib import Path

SECRET_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"(?i)aws_secret_access_key\s*=\s*['\"][^'\"]+['\"]"),
]

SKIP_DIRS = {".git", ".terraform", "__pycache__", ".venv"}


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

    gates: list[tuple[str, list[str]]] = [
        ("ADR Index Check", ["python3", "-c", "assert __import__('pathlib').Path('docs/adr/INDEX.md').exists()"]),
    ]

    if Path("infra").exists():
        gates.extend([
            ("Terraform Format", ["terraform", "fmt", "-check", "-recursive", "infra"]),
            ("Terraform Validate", ["terraform", "-chdir=infra", "validate"]),
            ("Checkov Policy", ["checkov", "-d", "infra", "--framework", "terraform", "--quiet"]),
        ])

    if Path("tests").exists():
        gates.append(("Pytest Suite", ["pytest", "-q"]))

    for label, cmd in gates:
        if not run_cmd(label, cmd):
            print(f"[FAIL] Gate failed: {label}", file=sys.stderr)
            return 1

    print("[PASS] All deterministic gates succeeded.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

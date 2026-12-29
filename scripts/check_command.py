#!/usr/bin/env python3
"""Regex-based PreToolUse shell command guardrail shared by Gemini CLI and Claude Code."""

from __future__ import annotations

import argparse
from collections.abc import Mapping
import json
import os
import re
import sys

BLOCKED_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "Unapproved Terraform/OpenTofu auto-approve",
        re.compile(r"\b(?:terraform|tofu)\b.*\b(?:apply|destroy)\b.*-{1,2}auto-approve"),
    ),
    (
        "Terraform auto-approve via TF_CLI_ARGS",
        re.compile(r"\bTF_CLI_ARGS(?:_apply|_destroy)?=.*-{1,2}auto-approve"),
    ),
    (
        "Destructive root filesystem deletion",
        re.compile(r"\brm\s+-(?:[a-zA-Z]*r[a-zA-Z]*f|[a-zA-Z]*f[a-zA-Z]*r)[a-zA-Z]*\s+/(?:\*|\s|$)"),
    ),
    (
        "Static AWS IAM access key creation",
        re.compile(r"\baws\b.*\biam\s+create-access-key\b"),
    ),
    (
        "AWS Organizations account closure",
        re.compile(r"\baws\b.*\borganizations\s+close-account\b"),
    ),
    (
        "Unauthorized self-labeling of rule-7-approved",
        re.compile(
            r"\bgh\b.*\b(?:(?:pr|issue)\s+(?:edit|create)|api\b[^\n]*labels)\b.*\brule-7-approved\b",
            re.IGNORECASE,
        ),
    ),
]


def find_violation(command: str) -> str | None:
    normalized = re.sub(r"\\\r?\n", " ", command)
    for reason, pattern in BLOCKED_PATTERNS:
        if pattern.search(normalized):
            return reason
    return None


def extract_command(mode: str, env: Mapping[str, str], stdin_text: str) -> str:
    if mode == "gemini":
        return env.get("TOOL_INPUT", "")
    if mode == "claude":
        if not stdin_text.strip():
            return ""
        try:
            data = json.loads(stdin_text)
        except json.JSONDecodeError:
            return stdin_text
        if isinstance(data, dict):
            tool_input = data.get("tool_input", {})
            if isinstance(tool_input, dict):
                return str(tool_input.get("command", ""))
        return ""
    raise ValueError(f"Unsupported mode: {mode}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PreToolUse shell command guardrail.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--gemini", action="store_true", help="Read command from TOOL_INPUT env var.")
    group.add_argument("--claude", action="store_true", help="Read tool_input.command from stdin JSON.")
    args = parser.parse_args(argv)

    mode = "gemini" if args.gemini else "claude"
    stdin_text = sys.stdin.read() if mode == "claude" else ""
    command = extract_command(mode, os.environ, stdin_text)
    violation = find_violation(command)
    if violation:
        print(f"[BLOCKED] {violation}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

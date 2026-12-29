"""Unit and contract tests for CI supply-chain pinning, binary checksums, and Dependabot."""

from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS_DIR = REPO_ROOT / ".github" / "workflows"

SHA_PINNED_USES_RE = re.compile(
    r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)?@[0-9a-f]{40}(?:\s+#.*)?$"
)
EXACT_PIP_PIN_RE = re.compile(r"^[A-Za-z0-9_.-]+==[0-9]+(?:\.[0-9]+)+$")


def test_all_github_actions_are_pinned_to_40_char_commit_sha() -> None:
    workflow_files = sorted(WORKFLOWS_DIR.glob("*.yml"))
    assert len(workflow_files) >= 5

    checked_uses = 0
    for wf in workflow_files:
        for line_no, line in enumerate(wf.read_text(encoding="utf-8").splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            match = re.match(r"^(?:-\s*)?uses:\s*(.+)$", stripped)
            if not match:
                continue
            target = match.group(1).strip()
            checked_uses += 1
            assert SHA_PINNED_USES_RE.match(target), (
                f"{wf.name}:{line_no} uses mutable or non-SHA Action ref: {target}"
            )
    assert checked_uses >= 10


def test_verify_workflow_verifies_sha256_before_extracting_tarballs() -> None:
    verify_wf = (WORKFLOWS_DIR / "verify.yml").read_text(encoding="utf-8")

    # Never pipe curl directly into tar without verifying checksum first
    assert "| tar " not in verify_wf

    # Both Trivy and Gitleaks downloads must verify a 64-hex SHA-256 digest via sha256sum -c -
    checksum_matches = re.findall(
        r'echo\s+"([0-9a-f]{64})\s+\$[A-Z_]+_TARBALL"\s*\|\s*sha256sum\s+-c\s+-',
        verify_wf,
    )
    assert len(checksum_matches) == 2

    for tool, var in (("Trivy", "TRIVY_TARBALL"), ("Gitleaks", "GITLEAKS_TARBALL")):
        check_idx = verify_wf.find(f'{var}" | sha256sum -c -')
        extract_idx = verify_wf.find(f'tar -xzf "${var}"')
        assert check_idx != -1, f"Missing sha256sum check for {tool}"
        assert extract_idx != -1, f"Missing tar extraction for {tool}"
        assert check_idx < extract_idx, f"{tool} checksum verification must precede tar extraction"


def test_ci_pip_tool_installs_are_exact_pinned() -> None:
    checked_pkgs = 0
    for wf in sorted(WORKFLOWS_DIR.glob("*.yml")):
        for line_no, line in enumerate(wf.read_text(encoding="utf-8").splitlines(), start=1):
            match = re.search(r"pip\s+install\s+(.+)$", line)
            if not match:
                continue
            raw_args = match.group(1).split(";")[0].strip()
            tokens = raw_args.split()
            skip_next = False
            for token in tokens:
                if skip_next:
                    skip_next = False
                    continue
                if token in ("-r", "--requirement", "-c", "--constraint"):
                    skip_next = True
                    continue
                if token.startswith("-"):
                    continue
                cleaned = token.strip("\"'")
                checked_pkgs += 1
                assert EXACT_PIP_PIN_RE.match(cleaned), (
                    f"{wf.name}:{line_no} unpinned pip package: {cleaned}"
                )
    assert checked_pkgs >= 6


def test_dependabot_config_and_copier_protection() -> None:
    dependabot_path = REPO_ROOT / ".github" / "dependabot.yml"
    assert dependabot_path.is_file()
    text = dependabot_path.read_text(encoding="utf-8")
    active_lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert "version: 2" in active_lines
    assert '- package-ecosystem: "github-actions"' in active_lines
    assert 'interval: "weekly"' in active_lines
    # pip must remain commented out by default so repos without requirements.txt/pyproject.toml do not fail Dependabot runs
    assert not any('package-ecosystem: "pip"' in line for line in active_lines)
    assert '# - package-ecosystem: "pip"' in text

    copier_text = (REPO_ROOT / "copier.yaml").read_text(encoding="utf-8")
    assert '  - ".github/dependabot.yml"' in copier_text
    # Ensure it is under _skip_if_exists and not excluded
    skip_section = copier_text.split("_skip_if_exists:")[1]
    exclude_section = copier_text.split("_skip_if_exists:")[0]
    assert '".github/dependabot.yml"' in skip_section
    assert '".github/dependabot.yml"' not in exclude_section


def test_all_checkout_steps_disable_persist_credentials() -> None:
    workflow_files = sorted(WORKFLOWS_DIR.glob("*.yml"))
    jinja_wf = WORKFLOWS_DIR / "terraform.yml.jinja"
    if jinja_wf.is_file():
        workflow_files.append(jinja_wf)

    checked_steps = 0
    for wf in workflow_files:
        lines = wf.read_text(encoding="utf-8").splitlines()
        for idx, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if not re.match(r"^(?:-\s*)?uses:\s*actions/checkout@", stripped):
                continue
            checked_steps += 1
            base_indent = len(line) - len(line.lstrip())
            step_block: list[str] = []
            for follow in lines[idx + 1 :]:
                follow_stripped = follow.strip()
                if not follow_stripped or follow_stripped.startswith("#"):
                    continue
                follow_indent = len(follow) - len(follow.lstrip())
                if follow_indent < base_indent or (
                    follow_indent == base_indent and follow_stripped.startswith("-")
                ):
                    break
                step_block.append(follow_stripped)
            assert "persist-credentials: false" in step_block, (
                f"{wf.name}:{idx + 1} actions/checkout step must set 'persist-credentials: false'"
            )
    assert checked_steps >= 10


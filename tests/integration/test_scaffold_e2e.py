"""Black-box subprocess E2E tests for scripts/scaffold.py slice and ADR scaffolding CLI."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
SCAFFOLD_SCRIPT = REPO_ROOT / "scripts" / "scaffold.py"
VERIFY_SCRIPT = REPO_ROOT / "scripts" / "verify.py"


def test_scaffold_e2e_creates_slice_and_adr_passing_verify_hook(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()

    # 1. Scaffold ADR-0001 and verify docs/adr/INDEX.md is created and populated
    adr_proc = subprocess.run(
        [
            sys.executable,
            str(SCAFFOLD_SCRIPT),
            "--repo-root",
            str(repo),
            "adr",
            "initial-architecture",
            "--title",
            "Initial Architecture",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert adr_proc.returncode == 0, f"stdout={adr_proc.stdout}\nstderr={adr_proc.stderr}"
    assert (repo / "docs" / "adr" / "ADR-0001-initial-architecture.md").is_file()
    index_text = (repo / "docs" / "adr" / "INDEX.md").read_text(encoding="utf-8")
    assert "| [ADR-0001](ADR-0001-initial-architecture.md) | Proposed | Initial Architecture |" in index_text

    # 2. Scaffold a vertical slice plan
    slice_proc = subprocess.run(
        [
            sys.executable,
            str(SCAFFOLD_SCRIPT),
            "--repo-root",
            str(repo),
            "slice",
            "user-auth",
            "--title",
            "User Authentication",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert slice_proc.returncode == 0, f"stdout={slice_proc.stdout}\nstderr={slice_proc.stderr}"
    plan = repo / "specs" / "changes" / "user-auth.md"
    assert plan.is_file()
    assert "# Change Plan: User Authentication" in plan.read_text(encoding="utf-8")

    # 3. Duplicate slice slug must fail closed without overwriting
    dup_proc = subprocess.run(
        [sys.executable, str(SCAFFOLD_SCRIPT), "--repo-root", str(repo), "slice", "user-auth"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert dup_proc.returncode == 1
    assert "already exists" in dup_proc.stderr

    # 4. Generated repository artifacts pass scripts/verify.py --scope hook cleanly
    verify_proc = subprocess.run(
        [sys.executable, str(VERIFY_SCRIPT), "--scope", "hook"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    assert verify_proc.returncode == 0, f"stdout={verify_proc.stdout}\nstderr={verify_proc.stderr}"
    assert "[PASS] All deterministic gates succeeded." in verify_proc.stdout


def test_scaffold_e2e_sanitizes_markdown_pipe_in_adr_title(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    proc = subprocess.run(
        [
            sys.executable,
            str(SCAFFOLD_SCRIPT),
            "--repo-root",
            str(repo),
            "adr",
            "split-roles",
            "--title",
            "Plan | Apply Split",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    index_text = (repo / "docs" / "adr" / "INDEX.md").read_text(encoding="utf-8")
    assert "Plan \\| Apply Split" in index_text
    row_line = next(line for line in index_text.splitlines() if "ADR-0001-split-roles.md" in line)
    assert row_line.replace("\\|", "").count("|") == 5


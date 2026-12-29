"""Unit tests for canonical tests/_e2e_helpers.py."""

from __future__ import annotations

from pathlib import Path

from _e2e_helpers import run_verify, seed_minimal_repo


def test_seed_minimal_repo_creates_adr_index_and_optional_scripts(tmp_path: Path) -> None:
    bare = seed_minimal_repo(tmp_path / "bare")
    assert (bare / "docs" / "adr" / "INDEX.md").is_file()
    assert not (bare / "scripts" / "verify.py").exists()

    full = seed_minimal_repo(tmp_path / "full", copy_scripts=True)
    assert (full / "docs" / "adr" / "INDEX.md").is_file()
    assert (full / "scripts" / "verify.py").is_file()
    assert (full / "scripts" / "_harness_constants.py").is_file()
    assert (full / "ruff.toml").is_file()


def test_seed_minimal_repo_init_git_creates_git_repo(tmp_path: Path) -> None:
    repo = seed_minimal_repo(tmp_path / "git-repo", init_git=True)
    assert (repo / ".git").is_dir()


def test_run_verify_passes_on_seeded_repo_and_honors_env_overrides(tmp_path: Path) -> None:
    repo = seed_minimal_repo(tmp_path / "verify-repo", copy_scripts=True)
    proc = run_verify(
        repo,
        "--scope",
        "hook",
        env_overrides={"VERIFY_STRICT_TOOLS": None, "GITHUB_ACTIONS": "false"},
    )
    assert proc.returncode == 0, proc.stderr
    assert "[PASS] All deterministic gates succeeded." in proc.stdout

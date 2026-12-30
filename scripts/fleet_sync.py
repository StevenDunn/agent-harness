#!/usr/bin/env python3
"""Central fleet Copier drift auditor and sync orchestrator (template-only, Option A)."""

from __future__ import annotations

import argparse
import base64
from collections.abc import Mapping
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _harness_constants import HOOK_SCOPE, SKIP_DIRS  # noqa: E402
from verify import discover_terraform_roots  # noqa: E402

REQUIRED_PROVIDERS_RE = re.compile(r"\brequired_providers\b")
LOCKFILE_PLATFORMS = ("linux_amd64", "darwin_arm64")

SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
COMMIT_LINE_RE = re.compile(r"^\s*_commit:\s*([^\s#]+)")
CONFLICT_MARKER = "<<<<<<<"
DEFAULT_BRANCH_PREFIX = "chore/copier-update-"


@dataclass
class DriftRecord:
    repo: str
    pinned: str | None
    target: str
    status: str
    open_pr: str | None = None
    action: str = ""


def parse_semver(tag: str) -> tuple[int, int, int] | None:
    match = SEMVER_RE.match(tag.strip())
    if not match:
        return None
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def select_latest_semver_tag(tags: list[str]) -> str | None:
    parsed: list[tuple[tuple[int, int, int], str]] = []
    for raw in tags:
        cleaned = raw.strip()
        version = parse_semver(cleaned)
        if version is not None:
            parsed.append((version, cleaned))
    if not parsed:
        return None
    parsed.sort(key=lambda item: item[0])
    return parsed[-1][1]


def detect_latest_tag(repo_root: Path) -> str | None:
    proc = subprocess.run(
        ["git", "tag", "--list", "v*"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    return select_latest_semver_tag(proc.stdout.splitlines())


def parse_copier_commit(content: str) -> str | None:
    for line in content.splitlines():
        match = COMMIT_LINE_RE.match(line)
        if match:
            value = match.group(1).strip().strip("\"'")
            return value if value else None
    return None


def classify_drift(pinned: str | None, target: str) -> str:
    if not pinned:
        return "untracked"
    if pinned == target:
        return "up-to-date"
    pinned_ver = parse_semver(pinned)
    target_ver = parse_semver(target)
    if pinned_ver is not None and target_ver is not None and pinned_ver >= target_ver:
        return "up-to-date"
    return "outdated"


def build_sync_pr_body(
    target: str,
    pinned: str | None,
    template_repo: str,
    verify_ok: bool,
    has_conflicts: bool,
) -> str:
    pinned_label = pinned or "unknown"
    verify_label = "PASSED (`python3 scripts/verify.py`)" if verify_ok else "NEEDS ATTENTION (`python3 scripts/verify.py` failed)"
    conflict_note = (
        "\n> **Action required:** Copier inserted inline merge conflict markers (`<<<<<<<`). "
        "Resolve conflicts before marking this PR ready for review.\n"
        if has_conflicts
        else ""
    )
    return (
        f"<!-- rule-7-exception: Automated Copier harness sync to {target} -->\n"
        "## Automated Harness Sync\n"
        f"- **Template Repository:** `{template_repo}`\n"
        f"- **Version Update:** `{pinned_label}` -> `{target}`\n"
        f"- **Verification Gate:** {verify_label}\n"
        f"{conflict_note}\n"
        "## Summary\n"
        f"Automated `copier update --defaults --skip-answered --conflict inline --vcs-ref {target}` "
        "opened by the central fleet sync orchestrator (`AGENTS.md` Rule 5 draft PR).\n\n"
        "## Review Checklist\n"
        "- [ ] Review diff and confirm project-owned files (`_skip_if_exists`) remained intact\n"
        "- [ ] Confirm CI checks (`verify`, `pr-governance`) pass\n"
        "- [ ] Mark ready for review and merge\n"
    )


def render_drift_ledger(records: list[DriftRecord], target: str) -> str:
    lines = [
        f"## Fleet Copier Drift Ledger (Target: `{target}`)",
        "",
        "| Repository | Pinned | Target | Status | Open Sync PR | Action |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    if not records:
        lines.append("| _No opted-in repositories discovered_ | — | — | — | — | — |")
    else:
        for rec in records:
            pinned = f"`{rec.pinned}`" if rec.pinned else "_none_"
            open_pr = f"[PR]({rec.open_pr})" if rec.open_pr else "—"
            action = rec.action or "—"
            lines.append(
                f"| `{rec.repo}` | {pinned} | `{rec.target}` | `{rec.status}` | {open_pr} | {action} |"
            )
    return "\n".join(lines) + "\n"


def build_git_auth_env(base_env: Mapping[str, str] | None = None) -> dict[str, str]:
    """Return a subprocess env with scoped GitHub credential auth via `gh`."""
    env = dict(os.environ if base_env is None else base_env)
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        count = int(env.get("GIT_CONFIG_COUNT", "0"))
        if count < 0:
            count = 0
    except ValueError:
        count = 0

    entries = [
        ("credential.https://github.com.helper", ""),
        ("credential.https://github.com.helper", "!gh auth git-credential"),
    ]
    for offset, (key, value) in enumerate(entries):
        idx = count + offset
        env[f"GIT_CONFIG_KEY_{idx}"] = key
        env[f"GIT_CONFIG_VALUE_{idx}"] = value
    env["GIT_CONFIG_COUNT"] = str(count + len(entries))
    return env


SCRUBBED_ENV_EXACT = {"GH_TOKEN", "GITHUB_TOKEN"}
SCRUBBED_ENV_PREFIXES = ("GIT_CONFIG_", "FLEET_SYNC_")


def build_scrubbed_verify_env(base_env: Mapping[str, str] | None = None) -> dict[str, str]:
    """Return a subprocess env stripped of cross-repo GitHub/Git/Fleet-Sync credentials."""
    source = os.environ if base_env is None else base_env
    scrubbed = {
        key: value
        for key, value in source.items()
        if key.upper() not in SCRUBBED_ENV_EXACT
        and not key.upper().startswith(SCRUBBED_ENV_PREFIXES)
    }
    scrubbed["VERIFY_SKIP_EXTRA_GATES"] = "true"
    return scrubbed


def _run_cmd(
    cmd: list[str],
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, check=False)


def discover_installation_repos(
    owner: str,
    topic: str,
    exclude_repo: str | None = None,
) -> list[str] | None:
    """Discover opted-in repos via the GitHub App installation endpoint.

    Returns ``None`` when the active token cannot query ``installation/repositories``
    (for example, a personal user token used locally), allowing ``discover_repos``
    to fall back to ``search/repositories``.
    """
    proc = _run_cmd(
        [
            "gh",
            "api",
            "installation/repositories",
            "--paginate",
            "--jq",
            ".repositories[] | {full_name, archived, topics}",
        ]
    )
    if proc.returncode != 0:
        return None

    owner_lower = owner.lower()
    topic_lower = topic.lower()
    excluded = exclude_repo.lower() if exclude_repo else None
    repos: list[str] = []
    for raw_line in proc.stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(entry, dict):
            continue
        if entry.get("archived"):
            continue
        full_name = str(entry.get("full_name") or "").strip()
        if "/" not in full_name:
            continue
        repo_owner = full_name.split("/", 1)[0].lower()
        if repo_owner != owner_lower:
            continue
        topics = entry.get("topics") or []
        if not isinstance(topics, list):
            continue
        if topic_lower not in {str(t).lower() for t in topics}:
            continue
        if excluded and full_name.lower() == excluded:
            continue
        if full_name not in repos:
            repos.append(full_name)
    return sorted(repos)


def discover_repos(owner: str, topic: str, exclude_repo: str | None = None) -> list[str]:
    installed = discover_installation_repos(owner, topic, exclude_repo=exclude_repo)
    if installed is not None:
        return installed

    query = f"user:{owner}+topic:{topic}+archived:false"
    proc = _run_cmd(
        [
            "gh",
            "api",
            f"search/repositories?q={query}&per_page=100",
            "--jq",
            ".items[].full_name",
        ]
    )
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit {proc.returncode}"
        raise RuntimeError(f"Failed to discover repositories for owner={owner}, topic={topic}: {detail}")

    excluded = exclude_repo.lower() if exclude_repo else None
    repos: list[str] = []
    for line in proc.stdout.splitlines():
        name = line.strip()
        if not name:
            continue
        if excluded and name.lower() == excluded:
            continue
        if name not in repos:
            repos.append(name)
    return sorted(repos)


def fetch_copier_answers(repo: str) -> str | None:
    proc = _run_cmd(
        [
            "gh",
            "api",
            f"repos/{repo}/contents/.copier-answers.yml",
            "--jq",
            ".content",
        ]
    )
    if proc.returncode != 0:
        combined = f"{proc.stdout}\n{proc.stderr}"
        if "404" in combined or "Not Found" in combined:
            return None
        raise RuntimeError(f"Failed to read .copier-answers.yml for {repo}: {combined.strip()}")

    encoded = proc.stdout.strip()
    if not encoded:
        return None
    return base64.b64decode(encoded).decode("utf-8", errors="replace")


def find_open_sync_pr(repo: str, branch_prefix: str = DEFAULT_BRANCH_PREFIX) -> str | None:
    proc = _run_cmd(
        [
            "gh",
            "pr",
            "list",
            "--repo",
            repo,
            "--state",
            "open",
            "--json",
            "headRefName,url",
        ]
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    try:
        items = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None
    for item in items:
        head = str(item.get("headRefName", ""))
        if head.startswith(branch_prefix):
            url = item.get("url")
            return str(url) if url else None
    return None


def _has_conflict_markers(workdir: Path) -> bool:
    status = _run_cmd(["git", "status", "--porcelain"], cwd=workdir)
    for line in status.stdout.splitlines():
        if len(line) < 4:
            continue
        rel_path = line[3:].strip().split(" -> ")[-1]
        if any(part in SKIP_DIRS for part in Path(rel_path).parts):
            continue
        file_path = workdir / rel_path
        if file_path.is_file():
            data = file_path.read_bytes()
            if b"\x00" not in data and CONFLICT_MARKER in data.decode("utf-8", errors="ignore"):
                return True
    return False


def ensure_terraform_lockfiles(workdir: Path) -> list[str]:
    """Generate missing cross-platform .terraform.lock.hcl files for roots declaring required_providers."""
    infra_dir = workdir / "infra"
    if not infra_dir.is_dir():
        return []

    missing_roots: list[Path] = []
    for root in discover_terraform_roots(infra_dir):
        if (root / ".terraform.lock.hcl").is_file():
            continue
        if any(
            REQUIRED_PROVIDERS_RE.search(tf.read_text(encoding="utf-8", errors="ignore"))
            for tf in sorted(root.glob("*.tf"))
        ):
            missing_roots.append(root)

    if not missing_roots or shutil.which("terraform") is None:
        return []

    scrubbed_env = build_scrubbed_verify_env()
    platform_flags = [f"-platform={platform}" for platform in LOCKFILE_PLATFORMS]
    errors: list[str] = []
    for root in missing_roots:
        rel = root.relative_to(workdir).as_posix()
        try:
            init_proc = _run_cmd(
                ["terraform", f"-chdir={root}", "init", "-backend=false", "-input=false"],
                cwd=workdir,
                env=scrubbed_env,
            )
            if init_proc.returncode != 0:
                detail = init_proc.stderr.strip() or init_proc.stdout.strip()
                errors.append(f"{rel}: terraform init failed ({detail[:120]})")
                continue

            lock_proc = _run_cmd(
                ["terraform", f"-chdir={root}", "providers", "lock", *platform_flags],
                cwd=workdir,
                env=scrubbed_env,
            )
            if lock_proc.returncode != 0:
                detail = lock_proc.stderr.strip() or lock_proc.stdout.strip()
                errors.append(f"{rel}: terraform providers lock failed ({detail[:120]})")
        finally:
            shutil.rmtree(root / ".terraform", ignore_errors=True)
    return errors


def sync_repository(
    repo: str,
    pinned: str | None,
    target: str,
    template_repo: str,
    dry_run: bool,
) -> tuple[str, str | None]:
    """Return (action_summary, pr_url_or_none)."""
    branch = f"{DEFAULT_BRANCH_PREFIX}{target}"
    if dry_run:
        return f"dry-run: would update to `{target}` on `{branch}` (draft PR)", None

    git_env = build_git_auth_env()
    with tempfile.TemporaryDirectory(prefix="fleet-sync-") as tmp:
        workdir = Path(tmp) / "repo"
        clone = _run_cmd(["gh", "repo", "clone", repo, str(workdir)], env=git_env)
        if clone.returncode != 0:
            detail = clone.stderr.strip() or clone.stdout.strip()
            return f"error: clone failed ({detail})", None

        checkout = _run_cmd(["git", "checkout", "-B", branch], cwd=workdir)
        if checkout.returncode != 0:
            return f"error: branch checkout failed ({checkout.stderr.strip()})", None

        copier_proc = _run_cmd(
            [
                "copier",
                "update",
                "--defaults",
                "--skip-answered",
                "--conflict",
                "inline",
                f"--vcs-ref={target}",
                str(workdir),
            ],
            cwd=workdir,
            env=git_env,
        )
        if copier_proc.returncode != 0:
            detail = copier_proc.stderr.strip() or copier_proc.stdout.strip()
            return f"error: copier update failed ({detail[:120]})", None

        lock_errors = ensure_terraform_lockfiles(workdir)
        if lock_errors:
            return f"error: terraform lockfile generation failed ({'; '.join(lock_errors)})", None

        diff_check = _run_cmd(["git", "status", "--porcelain"], cwd=workdir)
        if not diff_check.stdout.strip():
            return "no-op: no changes produced by copier update", None

        has_conflicts = _has_conflict_markers(workdir)
        verify_ok = True
        if (workdir / "scripts" / "verify.py").is_file():
            verify_proc = _run_cmd(
                [sys.executable, "scripts/verify.py", "--scope", HOOK_SCOPE],
                cwd=workdir,
                env=build_scrubbed_verify_env(),
            )
            verify_ok = verify_proc.returncode == 0

        _run_cmd(["git", "config", "user.name", "agent-harness-bot"], cwd=workdir)
        _run_cmd(
            ["git", "config", "user.email", "agent-harness-bot@users.noreply.github.com"],
            cwd=workdir,
        )
        _run_cmd(["git", "add", "-A"], cwd=workdir)
        commit = _run_cmd(
            ["git", "commit", "--no-verify", "-m", f"chore: sync agent-harness template to {target}"],
            cwd=workdir,
            env=build_scrubbed_verify_env(),
        )
        if commit.returncode != 0:
            return f"error: commit failed ({commit.stderr.strip()})", None

        push = _run_cmd(
            ["git", "push", "--force-with-lease", "-u", "origin", branch],
            cwd=workdir,
            env=git_env,
        )
        if push.returncode != 0:
            return f"error: push failed ({push.stderr.strip()})", None

        pr_body = build_sync_pr_body(
            target=target,
            pinned=pinned,
            template_repo=template_repo,
            verify_ok=verify_ok,
            has_conflicts=has_conflicts,
        )
        existing_pr = find_open_sync_pr(repo, branch_prefix=branch)
        if existing_pr:
            _run_cmd(
                ["gh", "pr", "edit", existing_pr, "--repo", repo, "--body", pr_body],
                cwd=workdir,
            )
            return f"updated draft PR on `{branch}`", existing_pr

        pr_create = _run_cmd(
            [
                "gh",
                "pr",
                "create",
                "--draft",
                "--repo",
                repo,
                "--head",
                branch,
                "--title",
                f"chore: sync agent-harness template to {target}",
                "--body",
                pr_body,
            ],
            cwd=workdir,
        )
        if pr_create.returncode != 0:
            detail = pr_create.stderr.strip() or pr_create.stdout.strip()
            return f"error: draft PR creation failed ({detail})", None
        pr_url = pr_create.stdout.strip().splitlines()[-1]
        return f"opened draft PR on `{branch}`", pr_url


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Central fleet Copier drift auditor and sync orchestrator."
    )
    parser.add_argument(
        "--mode",
        choices=("drift", "sync"),
        default="drift",
        help="Operating mode: 'drift' (read-only ledger) or 'sync' (open/update draft PRs).",
    )
    parser.add_argument(
        "--owner",
        default=os.environ.get("GITHUB_REPOSITORY_OWNER", ""),
        help="GitHub owner/org to search for opted-in repositories.",
    )
    parser.add_argument(
        "--topic",
        default=os.environ.get("FLEET_SYNC_TOPIC", "agent-harness") or "agent-harness",
        help="GitHub topic identifying downstream repositories (default: agent-harness).",
    )
    parser.add_argument(
        "--repos",
        default="",
        help="Optional comma-separated owner/repo list overriding topic discovery.",
    )
    parser.add_argument(
        "--template-repo",
        default=os.environ.get("GITHUB_REPOSITORY", "agent-harness"),
        help="Template repository identifier (excluded from discovery and cited in PRs).",
    )
    parser.add_argument(
        "--target-version",
        default="",
        help="Target SemVer tag (defaults to latest v* git tag in --repo-root).",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path("."),
        help="Local template repository root used to resolve latest SemVer tag.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="In sync mode, plan updates without cloning, pushing, or opening PRs.",
    )
    parser.add_argument(
        "--summary-file",
        type=Path,
        default=None,
        help="Optional path to append the Markdown drift ledger (e.g., $GITHUB_STEP_SUMMARY).",
    )
    args = parser.parse_args(argv)

    target = args.target_version.strip() or detect_latest_tag(args.repo_root)
    if not target:
        print("[FAIL] Unable to determine target SemVer tag; pass --target-version.", file=sys.stderr)
        return 1

    if args.repos.strip():
        repos = [item.strip() for item in args.repos.split(",") if item.strip()]
    else:
        if not args.owner.strip():
            print("[FAIL] --owner (or GITHUB_REPOSITORY_OWNER) is required when --repos is omitted.", file=sys.stderr)
            return 1
        try:
            repos = discover_repos(args.owner.strip(), args.topic.strip(), exclude_repo=args.template_repo)
        except RuntimeError as exc:
            print(f"[FAIL] {exc}", file=sys.stderr)
            return 1

    records: list[DriftRecord] = []
    had_errors = False
    for repo in repos:
        try:
            answers_content = fetch_copier_answers(repo)
            pinned = parse_copier_commit(answers_content) if answers_content else None
            status = classify_drift(pinned, target)
            open_pr = find_open_sync_pr(repo)
            action = ""

            if args.mode == "sync" and status == "outdated":
                action, pr_url = sync_repository(
                    repo=repo,
                    pinned=pinned,
                    target=target,
                    template_repo=args.template_repo,
                    dry_run=args.dry_run,
                )
                if pr_url:
                    open_pr = pr_url
                if action.startswith("error:"):
                    had_errors = True
            elif args.mode == "sync" and status == "up-to-date":
                action = "up-to-date"
            elif args.mode == "sync" and status == "untracked":
                action = "skipped (missing .copier-answers.yml)"

            records.append(
                DriftRecord(
                    repo=repo,
                    pinned=pinned,
                    target=target,
                    status=status,
                    open_pr=open_pr,
                    action=action,
                )
            )
        except RuntimeError as exc:
            had_errors = True
            records.append(
                DriftRecord(
                    repo=repo,
                    pinned=None,
                    target=target,
                    status="error",
                    open_pr=None,
                    action=str(exc),
                )
            )

    ledger = render_drift_ledger(records, target)
    print(ledger)
    if args.summary_file is not None:
        args.summary_file.parent.mkdir(parents=True, exist_ok=True)
        with args.summary_file.open("a", encoding="utf-8") as fh:
            fh.write(ledger)

    return 1 if had_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

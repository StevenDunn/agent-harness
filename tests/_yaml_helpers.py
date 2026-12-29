"""Test-only structured PyYAML helper for parsing GitHub Actions workflows and .yml.jinja templates."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
import re
import sys
from typing import Any

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover - fallback for isolated pipx pytest on Debian/Ubuntu
    _sys_dist = Path("/usr/lib/python3/dist-packages")
    if _sys_dist.is_dir() and str(_sys_dist) not in sys.path:
        sys.path.append(str(_sys_dist))
    import yaml

_JINJA_RAW_TAG_RE = re.compile(r"\{%-?\s*(?:raw|endraw)\s*-?%\}")
_JINJA_EXPR_RE = re.compile(r"(?<!\$)\{\{\s*[^{}]+\s*\}\}")


def load_workflow_yaml(path: Path) -> dict[str, Any]:
    """Parse a GitHub Actions workflow ``.yml`` or ``.yml.jinja`` file via ``yaml.safe_load``."""
    text = path.read_text(encoding="utf-8")
    if path.name.endswith(".jinja"):
        text = _JINJA_RAW_TAG_RE.sub("", text)
        text = _JINJA_EXPR_RE.sub("placeholder", text)
    data = yaml.safe_load(text)
    assert isinstance(data, dict), f"{path.name} did not parse to a YAML mapping"
    return data


def iter_workflow_steps(workflow_data: dict[str, Any]) -> Iterator[tuple[str, dict[str, Any]]]:
    """Yield ``(job_id, step_dict)`` for every step across all jobs in a parsed workflow."""
    jobs = workflow_data.get("jobs") or {}
    assert isinstance(jobs, dict)
    for job_id, job_cfg in jobs.items():
        if not isinstance(job_cfg, dict):
            continue
        for step in job_cfg.get("steps") or []:
            if isinstance(step, dict):
                yield str(job_id), step

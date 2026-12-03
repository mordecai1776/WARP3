# WARP3/warp2/train/projects.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/projects.py
#  Used by   : warp2/train/runner.py, warp2/work/loop.py, callers.
#  Uses      : (stdlib) hashlib, json, pathlib; warp2.util.
#  Description:
#    Failure-driven practice project generator and ground-truth specification
#    validator. When needed tasks fail, generates structured practice projects
#    to train models toward verifiable mastery.
#  User intention (Andrew):
#    When models fail on a needed task, the system creates targeted practice
#    projects to train and repeat until mastery is achieved.
# ============================================================================
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from warp2.util import now_iso


def validate_project_spec(spec: dict[str, Any]) -> dict[str, Any]:
    """Validate that a practice project specification carries required verifiers."""
    required = ("name", "objective", "verification")
    missing = [k for k in required if not spec.get(k)]
    if missing:
        return {
            "valid": False,
            "errors": [f"Missing required field: {k}" for k in missing],
        }

    verification = spec.get("verification", {})
    if not isinstance(verification, dict) or not verification.get("command"):
        return {
            "valid": False,
            "errors": ["Verification must specify an executable command or test."],
        }

    return {"valid": True, "errors": []}


def generate_project_from_failure(
    task_name: str,
    failure_reason: str,
    broken_snippet: str = "",
    target_area: str = "general",
) -> dict[str, Any]:
    """Generate a targeted practice project from a measured failure."""
    h = hashlib.sha256(f"{task_name}:{failure_reason}".encode("utf-8")).hexdigest()[:8]
    project_name = f"practice_{task_name}_{h}"

    spec = {
        "name": project_name,
        "kind": "practice_project",
        "target_area": target_area,
        "source_task": task_name,
        "objective": f"Remediate failure in '{task_name}': {failure_reason}",
        "broken_snippet": broken_snippet,
        "created_at": now_iso(),
        "verification": {
            "command": "pytest",
            "required_consecutive_passes": 5,
        },
    }
    return spec


def create_model_spec(
    name: str,
    base_model: str,
    role: str = "worker",
    kinds=("build", "test", "revise", "connect"),
) -> dict[str, Any]:
    """Create a structured specification for a new trainable model candidate."""
    return {
        "name": str(name),
        "base_model": str(base_model),
        "role": str(role),
        "kinds": list(kinds),
        "how": "direct",
        "created_at": now_iso(),
        "trainable": True,
        "status": "candidate",
    }


def register_candidate_model(
    root: Path | str,
    name: str,
    base_model: str,
    role: str = "worker",
    kinds=("build", "test", "revise", "connect"),
) -> dict[str, Any]:
    """Register a newly created model candidate in models.json."""
    import os as _os
    root_path = Path(root)
    # Intention: DEFECT 41 — THE ROSTER HAS ONE OWNER AND IT IS NOT THIS FILE.
    # This hardcoded the name `models.json`, re-implemented reading it, and
    # wrote it back with a truncating write — so the file everything depends on
    # had two owners with two parsers, and a change to its shape in one was
    # invisible to the other. Imported here rather than at module level because
    # this module is imported by the loop and the roster reaches the model
    # backends; the boundary is worth an inner import.
    from warp2.models.roster import ROSTER, read as read_roster, write_roster

    roster_path = root_path / ROSTER
    existing = read_roster(root_path)

    base_path = Path(_os.environ.get("LOCALAPPDATA", "")) / "hf_dl" / base_model
    entry = {
        "name": str(name),
        "how": "direct",
        "path": str(base_path) if base_path.is_dir() else str(base_model),
        "role": str(role),
        "kinds": list(kinds),
        "trainable": True,
        "base_model": str(base_model),
        "created_at": now_iso(),
    }
    updated = [e for e in existing if e.get("name") != name] + [entry]
    write_roster(roster_path, updated)
    return entry

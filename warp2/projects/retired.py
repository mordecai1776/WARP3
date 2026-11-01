# WARP2/warp2/projects/retired.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/projects/retired.py
#  Used by   : warp2/work/loop.py (the index pass, after adoption),
#              warp2/projects/tests/test_retired_areas.py.
#  Uses      : warp2/store/projects.py (Projects.areas, retire_area),
#              warp2/work/queue.py (open_items, finish), warp2/settings.py;
#              (stdlib) json, pathlib.
#  Description:
#    Reads every archive/*/RETIRED.json and retires the areas whose artifacts
#    it names, so the loop does not build again what a person took out. Open
#    work about those artifacts is set down with the same reason.
#  User intention (Andrew, 2026-09-19):
#    "rip all the eye parts out except for the project". Parts moved to the
#    archive must stay out; the loop's build lane must not bring them back.
#    And 2026-09-18: "when fixing loose ends, build the prevention into the
#    system so they cannot recur."
# ============================================================================
"""Areas taken out on purpose stay out: the archive's manifests, applied."""
from __future__ import annotations

import json
from pathlib import Path

from warp2.settings import number

# Intention: how many areas and work units one pass may retire. Each is a few
# writes to the lane, and writes in a loop are bounded on the writing; the
# rest are retired on the next pass.
RETIRE_PER_PASS = number("WARP2_RETIRE_PER_PASS", 200, minimum=1)

# Intention: the manifest's name, inside any folder under archive/.
MANIFEST = "RETIRED.json"


def manifests(root) -> tuple:
    """(path prefix, why) for every artifact or folder an archive manifest names.

    Intention: a manifest that will not parse is reported by the caller as
    unreadable, never read as "nothing is retired".
    """
    out, unreadable = [], []
    for manifest in sorted((Path(root) / "archive").glob(f"*/{MANIFEST}")):
        try:
            body = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            unreadable.append(manifest.as_posix())
            continue
        why = str(body.get("why") or f"retired by {manifest.parent.name}")
        for path in body.get("paths") or []:
            out.append((str(path).strip("/"), why))
    return out, unreadable


def _covered(artifact: str, rules: list) -> str:
    """Intention: the reason an artifact is retired, if a rule names it or a folder above it."""
    for prefix, why in rules:
        if artifact == prefix or artifact.startswith(prefix + "/"):
            return why
    return ""


class RetiredAreas:
    """Applies the archive's manifests to the projects and the queue."""

    def __init__(self, projects, queue, root) -> None:
        """Intention: the loop's own board and queue, so the writes land with everything else."""
        self.projects, self.queue, self.root = projects, queue, Path(root)

    def sweep(self) -> dict:
        """Retire named areas, set down open work about them; say what was done.

        Intention: asked every index pass and safe to ask again — an area
        already retired is skipped, and a unit already settled is not open.
        """
        rules, unreadable = manifests(self.root)
        report = {"retired": [], "set_down": [], "unreadable": unreadable}
        if not rules:
            return report
        budget = int(RETIRE_PER_PASS)
        for name in self.projects.names():
            for area in self.projects.areas(name):
                why = _covered(str(area["artifact"] or ""), rules)
                if not why or area["state"] == "retired" or budget <= 0:
                    continue
                self.projects.retire_area(area["area"], why)
                report["retired"].append(area["artifact"])
                budget -= 1
        for item in self.queue.open_items():
            why = _covered(str(item.get("target") or ""), rules)
            if not why or budget <= 0:
                continue
            self.queue.finish(item["item"], worked=False, note=f"retired: {why}")
            report["set_down"].append(item["item"])
            budget -= 1
        return report

# WARP3/warp2/work/side/builds.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/builds.py
#  Used by   : warp2/work/side/turns.py (after each pass).
#  Uses      : warp2/train/training_blocks.py (ingest_project_build),
#              warp2/work/side/shared.py.
#  Description:
#    After a pass settles a build, write what the model made and what the gate
#    said as a training block.
#  User intention (Andrew, 2026-09-11):
#    "when a mistake is made it goes into the training weighted to where it
#    needs to be" — a gate refusal is that mistake.
# ============================================================================
from __future__ import annotations


class BuildRecord:
    """Turn each file a pass tried to write into a project-build training block.

    Intention: it reads what the gate said about each write — accepted, or
    refused and why. The hand-made loop in run.py read the unit's settle
    verdict instead, which has no reasons in it, and read the unit id as if
    it were a dict, so it recorded the wrong thing or nothing.
    """

    verb = "record_build_block"

    def __init__(self, shared) -> None:
        """Intention: the same shared ingestor as every other step."""
        self.shared = shared

    def wanted(self, result: dict) -> bool:
        """Intention: only a pass that tried to write a file has a verdict to learn from."""
        return any(isinstance(w, dict) and w.get("path") for w in (result.get("wrote") or []))

    def __call__(self, result: dict) -> dict:
        """Intention: one block per write, with the gate's words when it refused.

        A refused file never reached the disk, so what is there is the OLD
        file. It is not sent as the candidate, because that would teach the
        refusal against bytes the gate never saw.
        """
        recorded = []
        for w in result.get("wrote") or []:
            if not isinstance(w, dict) or not w.get("path"):
                continue
            path = self.relative(str(w["path"]))
            accepted = str(w.get("outcome")) in ("written", "unchanged", "ok")
            from warp2.store.projects import realises
            store = getattr(getattr(self.shared, "loop", None), "store", None)
            verified = bool(store is not None and realises(store, path, base=self.shared.root)[0])
            reasons = [] if accepted else [str(w.get("said") or "")[:400]]
            parts = path.split("/")
            project = parts[1] if len(parts) > 1 and parts[0] == "projects" else "warp2"
            area = "/".join(parts[2:]) if len(parts) > 2 else path
            self.shared.ingestor.ingest_project_build(
                project=project, area=area, target_file=path,
                candidate_code=self.read(path) if accepted else "", gate_accepted=accepted, gate_reasons=reasons, behavior_verified=verified)
            recorded.append({"path": path, "accepted": accepted, "behavior_verified": verified})
        return {"recorded": recorded}

    def relative(self, path: str) -> str:
        """Intention: the same file must give the same block key, absolute or not."""
        from pathlib import Path
        p = Path(path)
        try:
            return p.resolve().relative_to(self.shared.root.resolve()).as_posix()
        except (ValueError, OSError):
            return p.as_posix()

    def read(self, path: str) -> str:
        """Intention: the exact candidate on disk, or nothing."""
        p = self.shared.root / path
        try:
            return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
        except OSError:
            return ""

# WARP3/warp2/work/side/proofs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/proofs.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/work/loop.py (Loop.recheck_proofs, Loop.proof, Loop.store),
#              warp2/parts/reach.py (Reach — proofs a change elsewhere reached),
#              warp2/parts/blame.py (PartBlame — which change broke which part),
#              warp2/work/sources.py (unproven_runtime_components),
#              warp2/work/side/step.py, warp2/work/side/shared.py; json, now_iso.
#  Description:
#    Recheck recorded proofs for drift, then try to prove up to two files that
#    have a test and no proof yet.
#  User intention (Andrew, 2026-09-16):
#    Keep hunting for parts that can be proven, and drop proofs that stopped
#    being true.
#    Andrew, 2026-10-29: "All of the things that have been done should be
#    training. So there should be no lack of that." (BUILD_LOG 936: every
#    check is a training block again, as it was before Codex 665 took the
#    feed out under a rule of its own; the observation file stays too.)
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.util import now_iso

from warp2.work.side.step import Step

# Intention: two proofs a turn keeps one turn small; the cadence decides how
# often turns come.
PER_TURN = 2


class ProofStep(Step):
    """Recheck proofs, then prove a couple of unproven parts."""

    verb = "hunt_proofs"
    target = "store:proofs"
    produced = ("store:facts", "state:proof_observations")

    def body(self) -> dict:
        """Intention: drift first, because a stale proof is worse than a missing one."""
        loop = self.shared.loop
        drift = loop.recheck_proofs(limit=10) or {}
        reached = self.reached()
        checked = []
        for artifact, test, kind in self.candidates()[:PER_TURN]:
            got = loop.proof.check(artifact, test) or {}
            proven = bool(got.get("passed"))
            self.record(artifact, test, kind, proven, str(got.get("said", ""))[:500])
            checked.append({"artifact": artifact, "test": test, "proven": proven})
        return {"drift_checked": int(drift.get("checked", 0)),
                "drift_dropped": int(drift.get("dropped", 0)), "reached": reached, "checked": checked}

    def _teach(self, artifact, kind, proven, said) -> None:
        """Intention: the checked part as a code training block (training_blocks.ingest_code) — its first 2,500
        characters, as the step always gave; a part that cannot be read or taught never stops the hunting."""
        p = self.shared.root / artifact
        try:
            body = p.read_text(encoding="utf-8", errors="replace")[:2500] if p.is_file() else ""
            self.shared.ingestor.ingest_code(concept=Path(artifact).stem, domain=kind, recipe_name=str(artifact),
                                             code=body, proven=bool(proven), test_msg=str(said), time_ms=0.0)
        except Exception as exc:  # noqa: BLE001 — a block that could not be written is not a failed proof
            from warp2.record.swallowed import noted
            noted("warp2/work/side/proofs.py:_teach", exc)

    def reached(self) -> list:
        """Run again the proofs a change elsewhere has reached; a broken one says which change broke it.

        Intention: HOW PARTS ACT IN GROUPS, MEASURED (Andrew, 2026-09-23). A
        proven pair whose code or test uses a file that changed since is run
        again — only those — and when it now fails, the record keeps that
        the changed file broke it (warp2/parts/blame.py `broke`), which the
        part's connection web then shows.
        """
        from warp2.parts.blame import PartBlame
        from warp2.parts.reach import Reach
        loop = self.shared.loop
        reach = Reach(self.shared.root, loop.store, self.shared.state)
        out = []
        for artifact, test, moved in reach.stale()[:PER_TURN]:
            got = loop.proof.check(artifact, test) or {}
            holds = bool(got.get("passed"))
            if not holds:
                blame = PartBlame(self.shared.state)
                for used in moved:
                    blame.broke(used, artifact)
            reach.done(artifact)
            out.append({"artifact": artifact, "test": test, "changed": moved, "holds": holds})
        return out

    def candidates(self) -> list:
        """Files with a test beside them and no `verified_by` yet.

        Intention: interleave projects and runtime parts so runtime components
        under `warp2/` are never starved behind `projects/` backlog. Prioritize
        unproven targets that currently have open work items waiting on proofs.
        """
        from warp2.work import sources
        loop, root = self.shared.loop, self.shared.root
        project_candidates = []
        for p in sorted(root.joinpath("projects").rglob("*.py")):
            rel_p = p.relative_to(root)
            if any(part.startswith(("_retired", "test", "__pycache__", ".")) for part in rel_p.parts):
                continue
            rel = rel_p.as_posix()
            if loop.store.current(subject=rel, attr="verified_by") or len(rel_p.parts) < 2:
                continue
            tests = sorted((root / rel_p.parts[0] / rel_p.parts[1]).rglob(f"test_{p.stem}.py"))
            if tests:
                project_candidates.append((rel, tests[0].relative_to(root).as_posix(), "project"))
            if len(project_candidates) >= 10:
                break

        runtime_candidates = []
        # Intention: the store's warp2:root is where the runtime parts are
        # looked for; the loop states it at start. Passing `root=` here raised
        # TypeError on EVERY turn (2026-09-19) — the detector takes no root —
        # so this step never once checked a proof.
        for u in sources.unproven_runtime_components(loop.store, limit=10):
            target = u.get("target", "")
            tests = sorted(root.joinpath("warp2").rglob(f"test_{Path(target).stem}.py"))
            if tests:
                runtime_candidates.append((target, tests[0].relative_to(root).as_posix(), "runtime"))

        # Find open work targets to prioritize
        open_work_targets = {
            fact.get("subject", "").replace("work:test:", "").replace("work:build:", "").replace("work:revise:", "")
            for fact in loop.store.current(relation="has", attr="state")
            if fact.get("value") == "open"
        }

        # Interleave runtime and project candidates so neither starves
        interleaved = []
        p_idx, r_idx = 0, 0
        while p_idx < len(project_candidates) or r_idx < len(runtime_candidates):
            if r_idx < len(runtime_candidates):
                interleaved.append(runtime_candidates[r_idx])
                r_idx += 1
            if p_idx < len(project_candidates):
                interleaved.append(project_candidates[p_idx])
                p_idx += 1

        # Prioritize components with open work waiting for verification
        return sorted(interleaved, key=lambda item: 0 if item[0] in open_work_targets else 1)

    def record(self, artifact, test, kind, proven, said) -> None:
        """Intention (BUILD_LOG 936): every check is written down (hunter_observations.jsonl) AND is a training block —
        the part's code with whether its test held (the block's weight says which); only a pass is told to Andrew."""
        path = Path(self.shared.state) / "proofs" / "hunter_observations.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        row = {"observed_at": now_iso(), "artifact": str(artifact), "test": str(test),
               "kind": str(kind), "passed": bool(proven), "said": str(said)}
        with path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
        self._teach(artifact, kind, proven, said)
        if proven:
            self.shared.tell(f"Proof Hunter: {artifact} [{kind}] — PROVEN (verified by {test})",
                             artifact=artifact, test=test, outcome="passed")

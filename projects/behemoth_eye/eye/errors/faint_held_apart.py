# WARP2/projects/behemoth_eye/eye/errors/faint_held_apart.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/errors/faint_held_apart.py
#  Used by   : warp2/work/side/true_image_lessons.py (_show: the "faint" reading
#              filed beside every held-apart check), eye/errors/tests/
#              test_faint_held_apart.py.
#  Uses      : eye/errors/nothing_to_see.py (the step's own quarter mark).
#  Description:
#    A reading only, never a bar: at each held-apart check, which of the
#    never-taught frames (the named one and the ones beside it) are FAINT for
#    the current step — under the same quarter mark that "nothing to see"
#    uses to leave a lesson out of the streak — and, among the step's own
#    recent faint lessons, how many the correction helped and how many it
#    made worse. So the record says whether the held-apart judge ever sees a
#    faint case, and what the Eye does to faint pictures, beside every pass.
#  Why (Muse-740, 2026-10-28): the streak no longer counts faint lessons
#    (BUILD_LOG 845); if the held-apart set holds only strong-bend frames it
#    cannot tell whether a pass was eased by leaving them out.
#  User intention (Andrew, 2026-10-27 23:09): "we need to leave some parts
#    unknown so we dont have it feed weird answers at times"; his rulings:
#    temperatures not bars, keep everything. BUILD_LOG 848.
#  BUILD_LOG 855 (Muse-743/746): of_source() — the same faint flags on a
#    fixed set of never-taught pictures of another source (the five Blender
#    pictures), each frame's own numbers kept beside their average.
# ============================================================================
"""Which held-apart frames are faint for the step, and what the correction does to the step's faint lessons."""
from __future__ import annotations

from projects.behemoth_eye.eye.errors.nothing_to_see import RECENT, NothingToSee


class FaintHeldApart:
    """Intention: one reading — does the held-apart judge see faint frames, and how do faint lessons fare?"""

    @staticmethod
    def frames_of(named: dict, beside: dict) -> list:
        """Intention: the held-apart frames measured this check, named one first, each with its off_shown."""
        rows = [{"frame": named.get("frame"), "off_shown": named.get("off_shown"),
                 "off_corrected": named.get("off_corrected")}]
        for row in (beside or {}).get("frames") or []:
            if row.get("had"):
                rows.append({"frame": row.get("frame"), "off_shown": row.get("off_shown"),
                             "off_corrected": row.get("off_corrected")})
        return rows

    @staticmethod
    def taught_faint(results: list, step: dict, mark: float) -> dict:
        """Intention: count improvements, harm and ties separately among the step's recent faint lessons."""
        rows = [r for r in (results or []) if NothingToSee.same_step(r, step)][-RECENT:]
        faint = [r for r in rows if float(r["off_shown"]) < mark
                 and isinstance(r.get("off_corrected"), (int, float))]
        helped = sum(1 for r in faint if r["off_corrected"] < r["off_shown"])
        worse = sum(1 for r in faint if r["off_corrected"] > r["off_shown"])
        unchanged = sum(1 for r in faint if r["off_corrected"] == r["off_shown"])
        return {"of_last": len(rows), "faint": len(faint), "helped": helped,
                "made_worse": worse, "unchanged": unchanged}

    @staticmethod
    def of_source(source: str, measured: dict, mark) -> dict:
        """Intention (BUILD_LOG 855): a fixed set of another source's never-taught frames, each flagged faint under the
        step's mark (None when there is no mark yet), with their average and a plain sentence; labelled by source."""
        frames = [dict(row) for row in (measured or {}).get("frames") or []]
        for row in frames:
            row["faint"] = (None if mark is None or not row.get("had") else float(row["off_shown"]) < float(mark))
        had = [r for r in frames if r.get("had")]
        faint = [r for r in had if r["faint"]]
        out = {"source": source, "frames": frames, "had": len(had), "faint": len(faint),
               "mark": None if mark is None else round(float(mark), 6)}
        for key in ("avg_off_shown", "avg_off_corrected"):
            if key in (measured or {}):
                out[key] = measured[key]
        if not had:
            out["said"] = f"no {source} picture could be had"
            return out
        helped = sum(1 for r in had if r["off_corrected"] < r["off_shown"])
        worse = sum(1 for r in had if r["off_corrected"] > r["off_shown"])
        out["helped"], out["made_worse"] = helped, worse
        out["said"] = (f"{source}: {len(had)} never-taught pictures"
                       + ("" if mark is None else f", {len(faint)} faint (under {out['mark']})")
                       + f"; corrected beat shown on {helped}, made worse {worse}"
                       + ("" if len(had) >= 5 else " (thin: fewer than 5 had)"))
        return out

    def reading(self, results: list, step: dict, named: dict, beside: dict) -> dict:
        """Intention: the mark, each held-apart frame's faint flag, the taught-faint tally, and one plain sentence."""
        mark = NothingToSee().mark(results, step)
        if mark is None:
            return {"mark": None, "said": "too few lessons at this step to say what is faint yet"}
        frames = self.frames_of(named, beside)
        for row in frames:
            row["faint"] = isinstance(row.get("off_shown"), (int, float)) and float(row["off_shown"]) < mark
        held_faint = [r for r in frames if r["faint"]]
        taught = self.taught_faint(results, step, mark)
        out = {"mark": round(float(mark), 6), "frames": frames, "held_apart_faint": len(held_faint),
               "held_apart_frames": len(frames), "taught_faint": taught}
        if held_faint:
            beat = sum(1 for r in held_faint if isinstance(r.get("off_corrected"), (int, float))
                       and r["off_corrected"] < r["off_shown"])
            seen = f"{len(held_faint)} of {len(frames)} held-apart frames are faint; corrected beat shown on {beat} of them"
        else:
            seen = (f"none of the {len(frames)} held-apart frames is faint (all at or over {out['mark']}), "
                    f"so the held-apart word does not judge faint cases")
        out["said"] = (f"{seen}; of the step's last {taught['of_last']} lessons, {taught['faint']} were faint: "
                       f"helped {taught['helped']}, made worse {taught['made_worse']}, unchanged {taught['unchanged']}")
        return out

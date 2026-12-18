# WARP3/warp2/work/side/fresh_pile.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/fresh_pile.py
#  Used by   : warp2/work/side/depth_lessons.py (DepthLessonsStep._show, after FreshHeldRoom);
#              warp2/work/side/tests/test_fresh_looks_pile_up_and_are_counted.py.
#  Uses      : stdlib json, pathlib.
#  Description:
#    BUILD_LOG 3049. Each turn's fresh never-taught room (FreshHeldRoom, BUILD_LOG 3048) is appended, whole and
#    with its scene name, to state/visual_learning/fresh_looks.jsonl - one line per turn, never overwritten - so
#    the fresh rooms add up into a pile a later reader can count. Each shown drawing then carries the pile's counts
#    with their base: rooms read so far, drawn too near / too far so far (sign of signed_m), spread ratio under 1
#    so far. When a scene comes round a second time it is marked: same scene, which visit, and the gaps of its
#    earlier visits beside this one - the only fresh read set against its own first look (Muse 3953).
#    Counts with their base only; no bar, no pass word.
#    BUILD_LOG 3050 (Muse 3955): the pile is also split into deep and shallow rooms (DepthSplit) - counted fresh from
#    the whole file each time, with the middle depth used named beside the four counts, so a total that looks even
#    cannot hide deep rooms drawn one way and shallow rooms the other. Earlier lines are never rewritten.
#    BUILD_LOG 3051 (Muse 3957): the split names its own counting rule (middle_rule) and middle_m is shown exact
#    (4 places: the mean of two 3-place depths), so the four counts can be re-counted from the jsonl alone.
#    BUILD_LOG 3053 (Muse 3959): the turns NOT read are counted on the face too (NotRead), by kind of why, beside
#    the read count and any broken lines, with whether the three close against every line in the file.
#    BUILD_LOG 3054 (Muse 3961): the four known kinds of why always show, in a fixed order, 0 when counted and not
#    happened; their names ride on the face ("kinds"); with no line in the file, it says "not counted", not zeros.
#  User intention (Andrew, 2026-11-22): nothing is thrown away.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path


class FreshPile:
    """Intention: keep every fresh look, in order, and say what the pile holds so far."""

    # Intention: the pile lives in fresh_looks.jsonl in the folder given; no broken line counted yet.
    def __init__(self, folder: Path) -> None:
        self.path = Path(folder) / "fresh_looks.jsonl"
        self.broken = 0

    def _kept(self) -> list:
        """Intention: every fresh look filed before this one; a broken line is skipped, never fatal, and counted
        (BUILD_LOG 3053) so the face's counts close against every line in the file."""
        rows = []
        self.broken = 0
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    self.broken += 1
        return rows

    @staticmethod
    def _scene(frame: str) -> str:
        """Intention: the scene part of a frame name ('ai_004_001 frame 0000' -> 'ai_004_001')."""
        return str(frame).split()[0] if frame else ""

    def added(self, look: dict, taught: int) -> dict:
        """Intention: append this turn's look (read or not) and return the pile's counts and any second visit."""
        before = self._kept()
        row = {"taught": int(taught), **dict(look)}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as out:
            out.write(json.dumps(row, sort_keys=True) + "\n")
        pile = [r for r in before + [row] if r.get("read")]
        said = {"rooms_read": len(pile),
                "drawn_too_near": sum(1 for r in pile if (r.get("signed_m") or 0) < 0),
                "drawn_too_far": sum(1 for r in pile if (r.get("signed_m") or 0) > 0),
                "ratio_under_1": sum(1 for r in pile if r.get("spread_ratio") is not None and r["spread_ratio"] < 1),
                "ratio_read": sum(1 for r in pile if r.get("spread_ratio") is not None),
                "file": str(self.path),
                "is": "counts with their base over every fresh room read so far; a pile, not a line"}
        said["by_depth"] = DepthSplit.of(pile)
        said["not_read"] = NotRead.of(before + [row], len(pile), self.broken)
        scene = self._scene(row.get("frame", ""))
        earlier = [r for r in before if r.get("read") and self._scene(r.get("frame", "")) == scene]
        if row.get("read") and scene and earlier:
            said["second_visit"] = {"scene": scene, "visit": len(earlier) + 1,
                                    "earlier_gaps_m": [r.get("gap_m") for r in earlier], "gap_m": row.get("gap_m")}
        return said


class DepthSplit:
    """Intention (Muse 3955, BUILD_LOG 3050): deep and shallow fresh rooms counted apart, around a named middle."""

    RULE = ("middle_m: median true_mean_m of the read rooms in fresh_looks.jsonl that have one (even count: mean of "
            "the two middle depths, kept exact to 4 places); deep: true_mean_m above middle_m; shallow: at or below "
            "it; too near: signed_m below 0; too far: signed_m above 0; signed_m 0 or missing: neither")

    @staticmethod
    def of(pile: list) -> dict:
        """Intention: four counts with their halves' bases and the middle depth used; rooms with no true depth
        (filed before 3050) are counted as such, never guessed."""
        known = [r for r in pile if r.get("true_mean_m") is not None]
        said = {"rooms_with_depth": len(known), "rooms_without_depth": len(pile) - len(known),
                "is": "counted fresh from the whole pile; the middle moves as rooms are added"}
        if not known:
            said["middle_m"] = None
            return said
        depths = sorted(float(r["true_mean_m"]) for r in known)
        half = len(depths) // 2
        middle = depths[half] if len(depths) % 2 else (depths[half - 1] + depths[half]) / 2
        deep = [r for r in known if float(r["true_mean_m"]) > middle]
        shallow = [r for r in known if float(r["true_mean_m"]) <= middle]
        said.update({"middle_m": round(middle, 4), "middle_rule": DepthSplit.RULE,
                     "deep_rooms": len(deep), "shallow_rooms": len(shallow),
                     "deep_too_near": sum(1 for r in deep if (r.get("signed_m") or 0) < 0),
                     "deep_too_far": sum(1 for r in deep if (r.get("signed_m") or 0) > 0),
                     "shallow_too_near": sum(1 for r in shallow if (r.get("signed_m") or 0) < 0),
                     "shallow_too_far": sum(1 for r in shallow if (r.get("signed_m") or 0) > 0)})
        return said


class NotRead:
    """Intention (Muse 3959, BUILD_LOG 3053): the turns not read are counted on the face with their why, so a reader
    of the face alone can tell "none skipped" from "many skipped"; read + not read + broken lines closes against
    every line in the file, and a gap shows instead of hiding. A zero is shown as a zero."""

    KINDS = ("these frames offer no fresh held room", "no validation scene past the held set", "not had", "size check")
    RULE = ("why grouped by kind: 'size check' (why starts 'size check:'), 'not had' (why holds ': not had ('), "
            "else the why as filed; the four known kinds (named in 'kinds') are always listed, in that order, 0 when "
            "counted and not happened; any other why is listed after them as its own kind; the full why stays on "
            "each line of fresh_looks.jsonl")

    @staticmethod
    def kind(why: str) -> str:
        """Intention: one plain name per kind of why, so two names never stand for one thing."""
        why = str(why or "no why filed")
        if why.startswith("size check:"):
            return "size check"
        if ": not had (" in why:
            return "not had"
        return why

    @staticmethod
    def of(rows: list, read: int, broken: int) -> dict:
        """Intention: turns not read, by kind of why, beside the read count, the broken lines and whether they close.
        Muse 3961 (BUILD_LOG 3054): the four known kinds always show, 0 when not happened, so a stranger can tell
        "did not happen" from "dropped"; with no line in the file at all, nothing was counted, so it says so instead
        of showing zeros."""
        lines = len(rows) + broken
        if lines == 0:
            return {"measured": False, "is": "no line yet in fresh_looks.jsonl - not counted, so no zeros shown",
                    "kinds": list(NotRead.KINDS), "why_rule": NotRead.RULE}
        by_why: dict = {k: 0 for k in NotRead.KINDS}
        for r in rows:
            if not r.get("read"):
                k = NotRead.kind(r.get("why"))
                by_why[k] = by_why.get(k, 0) + 1
        not_read = sum(by_why.values())
        return {"measured": True, "kinds": list(NotRead.KINDS), "turns_seen": lines, "turns_read": read, "turns_not_read": not_read, "by_why": by_why,
                "broken_lines": broken, "closes": read + not_read + broken == lines, "why_rule": NotRead.RULE}

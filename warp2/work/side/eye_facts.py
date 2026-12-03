# WARP3/warp2/work/side/eye_facts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/eye_facts.py
#  Used by   : warp2/work/side/true_image_lessons.py (after each turn),
#              warp2/work/side/tests/test_eye_facts.py.
#  Uses      : the warp's store (store.assert_fact — the KG, written in the
#              tag system); (stdlib) datetime.
#  Description:
#    What the Eye learned, written into the warp's knowledge graph as facts,
#    through the store's own writer and in its own shape — "has" facts only,
#    graded by the tag system's own rules, nothing new added to either:
#      eye:error:<kind>                      steps_passed, lessons, now_on
#      eye:error:<kind>:step:<strength>@1/<k>  of_kind, passed_at, held_apart
#      eye:activation:true image             right_on_bent, right_on_clean,
#                                            lessons_read
#    Writing the same fact again changes nothing (the store keeps a fact once);
#    a store that is missing or refuses never stops the lessons.
#  User intention (Andrew, 2026-10-27): on connecting the Eye's results into the
#    warp's tags — "go on and do both as long as you can do so without altering
#    its form or function". BUILD_LOG 794.
# ============================================================================
"""What the Eye learned, written into the warp's knowledge graph as plain facts."""
from __future__ import annotations

import datetime

# Intention: how many of the newest lessons the activation's rates are read over.
RECENT = 200


class TrueImageFacts:
    """Intention: the true-image stage's results as "has" facts in the warp's KG."""

    def facts(self, progress: dict) -> list:
        """Intention: (subject, attr, value) for every fact the progress holds now — nothing written yet."""
        out = []
        passed = progress.get("steps_passed") or []
        for kind in sorted({str(p.get("kind")) for p in passed if p.get("kind")}):
            out.append((f"eye:error:{kind}", "steps_passed", len([p for p in passed if p.get("kind") == kind])))
        for p in passed:
            subject = f"eye:error:{p.get('kind')}:step:{p.get('strength')}@1/{p.get('smaller_by')}"
            out.append((subject, "of_kind", str(p.get("kind"))))
            out.append((subject, "passed_at", _when(p.get("at"))))
            held = p.get("held_apart") or {}
            if "off_shown" in held and "off_corrected" in held:
                out.append((subject, "held_apart", f"shown {held['off_shown']}, corrected {held['off_corrected']}"))
        rows = [r for r in (progress.get("results") or []) if r.get("why") == "lesson"]
        if rows:
            last = rows[-1]
            kind = str(last.get("kind"))
            out.append((f"eye:error:{kind}", "lessons", int(progress.get("lessons", 0))))
            out.append((f"eye:error:{kind}", "now_on",
                        f"strength {last.get('strength')} shown 1/{last.get('smaller_by')} at size {last.get('size', '1/1')}"))
        read = [r["activation"] for r in rows[-RECENT:] if isinstance(r.get("activation"), dict)]
        if read:
            out.append(("eye:activation:true image", "right_on_bent", round(sum(bool(a.get("right_shown")) for a in read) / len(read), 2)))
            out.append(("eye:activation:true image", "right_on_clean", round(sum(bool(a.get("right_truth")) for a in read) / len(read), 2)))
            out.append(("eye:activation:true image", "lessons_read", len(read)))
        return out

    def write(self, store, progress: dict) -> int:
        """Intention: every fact written through the store's own writer; how many were written (0 with no store)."""
        if store is None or not hasattr(store, "assert_fact"):
            return 0
        written = 0
        for subject, attr, value in self.facts(progress):
            try:
                store.assert_fact(subject, "has", attr=attr, value=value)
                written += 1
            except Exception:
                continue
        return written


def _when(at) -> str:
    """Intention: a stored time (seconds) as an ISO date and time; "" when there is none."""
    try:
        return datetime.datetime.fromtimestamp(float(at), tz=datetime.timezone.utc).isoformat(timespec="seconds")
    except (TypeError, ValueError, OSError):
        return ""

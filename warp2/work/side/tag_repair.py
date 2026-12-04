# WARP3/warp2/work/side/tag_repair.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tag_repair.py
#  Used by   : warp2/work/side/turns.py (ORDER); warp2/room/side_step_jobs.py (BODIES: done in spare memory too);
#              tests.
#  Uses      : warp2/work/side/step.py (Step); warp2/tags/repair.py (repair_thing); the store (things_in_order,
#              name_of); warp2/work/side/kg_notes.py (out_of_turn); warp2/record/kept_file.py.
#  Description:
#    THE DEEP TAG REPAIR, FOR OLDER THINGS. The judge of everything new repairs the tags of the newest things as it
#    reads them (warp2/work/side/turn_judge.py). This step goes over the whole KG behind it: every thing, in the
#    order of its name, from where the last turn stopped, has every fact true of it offered again to the tag types
#    as they stand now (warp2/tags/repair.py). When it reaches the end it begins again, so a tag type made
#    tomorrow reaches everything written before it. The turn stops when its time is up and keeps its place
#    (state/work/tag_repair.json).
#  User intention (Andrew, 2026-12-04 01:17): tag repair on the judge step, "and keep it elsewhere in a deeper way
#    the judge will be for the newest and the other will be for older things". BUILD_LOG 2613.
# ============================================================================
"""The warp's turn that goes over the whole KG repairing tags, a stretch at a time."""
from __future__ import annotations

from pathlib import Path

from warp2.work.side.step import Step

KEPT = ("work", "tag_repair.json")


class TagRepairStep(Step):
    """Intention: the next stretch of the KG's things, each with its tags repaired, while the turn has time."""

    verb = "repair_the_tags"
    sizes_itself = True
    target = "state:store"
    produced = ("state:store",)

    def body(self) -> dict:
        """Intention: from where the last turn stopped; at the end, the next round begins."""
        from warp2.record.kept_file import read_kept, write_kept
        from warp2.tags.repair import repair_thing
        from warp2.work.side.kg_notes import out_of_turn
        store = getattr(getattr(self.shared, "loop", None), "store", None)
        if store is None:
            return {"looked": 0, "why": "no store on the loop"}
        place = Path(self.shared.state).joinpath(*KEPT)
        kept = dict(read_kept(place, dict))
        at, rounds = int(kept.get("at") or 0), int(kept.get("rounds") or 0)
        answer = store.things_in_order("")
        folded, new = answer["numbers"], answer["new"]
        total = len(folded) + len(new)
        if at >= total:
            at, rounds = 0, rounds + 1
        looked, put = 0, 0
        while at < total:
            if looked and out_of_turn():
                break
            name = store.name_of(folded[at]) if at < len(folded) else new[at - len(folded)]
            put += repair_thing(store, str(name))
            at, looked = at + 1, looked + 1
        write_kept(place, {"at": at, "rounds": rounds})
        if put:
            self.shared.tell(f"Tag repair: {looked:,} older things gone over, {put:,} tags put on; "
                             f"{total - at:,} left in this round")
        return {"looked": looked, "tags_put_on": put, "left_in_round": total - at, "round": rounds, "things": total}

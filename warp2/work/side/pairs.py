# WARP3/warp2/work/side/pairs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/pairs.py
#  Used by   : warp2/work/side/turns.py, warp2/work/side/progress.py
#              (PairsStep.level).
#  Uses      : warp2/train/block_pairs.py (BlockPairs.train_step, through
#              Shared.pairs), warp2/work/side/step.py, warp2/work/side/shared.py,
#              warp2/makers/skills.py.
#              Its pair-choosing seconds go on its line as "setup" (BUILD_LOG 2824).
#  Description:
#    One turn of teaching the WARP's Eye from the training blocks: each
#    domain is a part of the Eye (the verb keeps its old name so the record
#    of its turns carries on).
#    Each domain's held-back accuracy also goes into the skills table
#    (warp2/makers/skills.py, BUILD_LOG 1466), where general practice finds it.
#  User intention (Andrew, 2026-09-19):
#    "get the eye in place of the pop network in all places where the master
#    is the entire eye and all the rest are just parts."
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class PairsStep(Step):
    """One turn of block teaching for the Eye's block parts.

    Intention: it is training, so its share follows competence like the rest.
    """

    verb = "train_pairs"
    target = "component:pairs"
    produced = ("state:models",)
    learning = True

    # Intention (Andrew, 2026-11-08 15:39; warp2/work/side/pairs_child.py): what is chosen in the runner, kept for
    # after_child, which notes it once the child has taught it.
    _chosen = None
    # Intention (BUILD_LOG 2824): the seconds the last child() spent choosing pairs, and what that setup was;
    # turns.py puts them on the line and clears them.
    setup_seconds = None
    setup_what = "choosing pairs"

    def child(self):
        """The teaching as a child process runs it, or None to teach here.

        Intention (Andrew, 2026-11-08 15:39: the program must not take the machine's whole memory): measured that
        day, this step ran five hours inside the runner and the runner grew to 10 GB; in a child the Eye's memory ends
        with the child. The blocks are chosen here, where the store is. A stand-in with no state, or
        WARP3_PAIRS_INLINE=1, teaches here.
        """
        import os
        if os.environ.get("WARP3_PAIRS_INLINE") == "1" or getattr(self.shared, "state", None) is None:
            return None
        from warp2.work.side.pairs_child import BlocksInChild
        # Intention (BUILD_LOG 2824; Muse 3400: "inside and named - not inside and buried"): choosing the pairs is
        # work the step needs, so its seconds are kept and go on the step's line, inside its seconds (turns.py).
        import time
        began = time.monotonic()
        chosen, by_domain, walked, of = self.shared.pairs.choose()
        self.setup_seconds = round(time.monotonic() - began, 3)
        if not by_domain:
            return None
        self._chosen = (chosen, by_domain, walked, of)
        return BlocksInChild(self.shared.state, by_domain)

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child's Eye reads the latest work."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's copies dropped (the child's save is newer); the walk and the blocks' tags noted;
        said in the thread."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)
        kept, self._chosen = self._chosen, None
        if kept is None or not isinstance(value, dict) or not value.get("in_child"):
            return
        chosen, by_domain, walked, of = kept
        self._said(self.shared.pairs.note(chosen, by_domain, value.get("checked") or {}, walked, of))

    def body(self) -> dict:
        """Intention: teach, then say how each domain's pair does on what it has not seen."""
        return self._said(self.shared.pairs.train_step())

    def _said(self, got) -> dict:
        """Intention: how each domain's pair does on what it has not seen, in the thread; the turn's receipt."""
        checked = ", ".join(f"{d} {round(100 * c['normal']['accuracy'])}%/{round(100 * c['inverse']['accuracy'])}%"
                            for d, c in got.checked.items())
        # Intention (BUILD_LOG 1466): each domain's held-back accuracy into the skills table, where practice finds it.
        from warp2.makers.skills import note_skill
        state = getattr(self.shared, "state", None)
        for domain, c in (got.checked.items() if state is not None else ()):
            note_skill(state, f"blocks: {domain}", "blocks", (c.get("normal") or {}).get("accuracy"),
                       "held-back right, normal network")
        self.shared.tell(
            f"Eye blocks: taught {got.blocks} blocks ({got.walked_to} of {got.of} walked); "
            f"held-back right, normal/inverse: {checked or 'nothing yet'}",
            blocks=got.blocks, domains=got.domains)
        return got.as_dict()

    def level(self, value) -> float | None:
        """The mean held-back accuracy of the normal networks, or None with nothing checked.

        Intention (2026-10-09, fix 6.1): this is the measure the turn says it
        is for — how the parts do on blocks they were not taught — so its rise
        is this step's learning progress (warp2/work/side/progress.py).
        """
        checked = (value or {}).get("checked") or {}
        right = [float(c["normal"]["accuracy"]) for c in checked.values()
                 if isinstance(c, dict) and isinstance((c.get("normal") or {}).get("accuracy"), (int, float))]
        return sum(right) / len(right) if right else None

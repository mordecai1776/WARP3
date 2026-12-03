# WARP3/warp2/work/side/refine.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/refine.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/refine/refinery.py (Refinery), warp2/refine/block.py
#              (BlockFiles — when the last refinement was), warp2/refine/
#              recipe.py (Recipe — the training path so far), warp2/refine/
#              wants.py (Wants — what to learn next), warp2/refine/combine.py
#              (Combiner — skills worked up into one model), warp2/refine/
#              built.py (Built — datasets made from examples, and which have
#              grown), warp2/work/side/
#              step.py, warp2/work/side/shared.py (tell); stdlib json.
#  Description:
#    One dataset refined a turn. The warp's own work first, whenever it has
#    changed since it was last refined; then a built dataset that has grown,
#    when its growth weighs at least the heaviest new want; otherwise the
#    heaviest thing it knows it lacks (warp2/refine/wants.py: what Andrew listed in
#    state/refine/wanted.json, its open needs, its skills, the files its
#    training path still fails on, topics still teaching), from the hub.
#  User intention (Andrew, 2026-09-23): "It should be able to find and create
#    its own datasets from work use or online search. It should then be able
#    to refine that down to the most useful".
# ============================================================================
from __future__ import annotations

import json

from warp2.work.side.step import Step

# Intention: what is wanted when nothing has been asked for yet — the thing
# the warp's own models are trained to do.
FIRST_WANTED = ["python code instructions", "python unit tests"]


class RefineStep(Step):
    """Refine the work when it changed, else the next wanted hub topic."""

    verb = "refine_datasets"
    target = "state:refine"
    produced = ("state:refine", "store:facts")

    def wanted(self) -> list:
        """Intention: the wanted topics, written out the first time so they can be seen and added to."""
        from warp2.record.kept_file import read_kept, write_kept
        path = self.shared.state / "refine" / "wanted.json"
        if not path.is_file():
            write_kept(path, FIRST_WANTED, indent=1)
        # Intention (2026-11-07): a file a person edited is never replaced; unreadable stops the step.
        return list(read_kept(path, list(FIRST_WANTED)))

    def grown(self) -> list:
        """Intention: the built datasets general work has brought new examples to, asked once a turn."""
        if not hasattr(self, "_grown_turn") or self._grown_turn is None:
            from warp2.refine.built import Built
            self._grown_turn = Built(self.shared.state, getattr(self.shared.loop, "store", None)).grown()
        return self._grown_turn

    def _wanted_next(self) -> dict:
        """Intention: the heaviest new want (warp2/refine/wants.py), asked once a turn."""
        if getattr(self, "_wanted_turn", None) is None:
            from warp2.refine.wants import Wants
            self.wanted()
            self._wanted_turn = Wants(self.shared.state, getattr(self.shared.loop, "store", None)).next() or {}
        return self._wanted_turn

    def _grown_first(self) -> bool:
        """Whether the most grown built dataset is built again before the next new want.

        Intention (2026-10-03, measured: the step built the same three
        software topics 58 times in a day and never reached a new want —
        a grown dataset always went first, and general work keeps adding to
        them): its growth is the share of its examples that are new,
        (now - was) / now, 0..1, set against the heaviest want's weight
        (need over one plus times read, 0..1); the heavier goes first. A
        want read often weighs less and less, so grown datasets still get
        their turn; nothing is a set amount.
        """
        top = self._most_grown()
        if top is None:
            return False
        return self._growth(top) >= float(self._wanted_next().get("weight", 0.0))

    @staticmethod
    def _growth(one: dict) -> float:
        """Intention: a built dataset's growth: the share of its examples that are new, (now - was) / now, 0..1."""
        return (one["now"] - one["was"]) / max(1, one["now"])

    def _most_grown(self) -> dict | None:
        """The built dataset whose growth (share new) is greatest; None when none has grown.

        Intention (2026-10-04, review): `grown()` is ordered by how MANY were
        added, but the turn is weighed by the SHARE that is new — so a small
        dataset that had doubled was never the one compared. The one weighed
        is the one built.
        """
        grown = self.grown()
        return max(grown, key=self._growth) if grown else None

    def _built_at(self, topic: str, modality: str) -> float:
        """Intention: a built dataset that found nothing has no manifest; when it was tried is its record's time, else never."""
        from warp2.refine.built import Built, name_of
        built = Built(self.shared.state)
        return built.path.stat().st_mtime if name_of(topic, modality) in built.record() else 0.0

    def body(self) -> dict:
        """Intention: the work first — it is what the models are actually trained on."""
        self._grown_turn = None
        self._wanted_turn = None
        from warp2.refine import Refinery
        from warp2.refine.block import BlockFiles
        state = self.shared.state
        refinery = Refinery(state, store=getattr(self.shared.loop, "store", None))
        corpus = state / "datasets" / "gate_compliance" / "train.jsonl"
        made = (BlockFiles(state, "work:gate_compliance").home / "manifest.json")
        if corpus.is_file() and (not made.is_file() or made.stat().st_mtime < corpus.stat().st_mtime):
            said = refinery.from_work("gate_compliance")
        elif self._grown_first():
            # Intention: A BUILT DATASET THAT GENERAL WORK HAS ADDED TO IS
            # BUILT AGAIN (Andrew, 2026-09-25: "Those should all try to be
            # updated through general work") — when its growth weighs at least
            # as much as the heaviest new want (see _grown_first).
            grown = self._most_grown()
            said = refinery.build(grown["topic"], grown["modality"])
            said["why"] = [f"{grown['now'] - grown['was']} new example(s) since it was built"]
        else:
            # Intention: WHAT TO LEARN NEXT IS FOUND, NOT LISTED (Andrew,
            # 2026-09-23: "constantly looking for new things to learn") —
            # warp2/refine/wants.py weighs everything the warp knows it lacks.
            chosen = self._wanted_next()
            if not chosen:
                return {"did": "nothing", "why": "nothing is wanted"}
            # Intention: AND EVERY MODALITY OF IT IN TURN (warp2/refine/modality.py):
            # the one this topic was read in longest ago (or never) is next.
            from warp2.refine.modality import MODALITIES
            # A modality whose dataset had to be built counts as read when it was built.
            from warp2.refine.built import name_of
            homes = {m: [BlockFiles(state, f"hub:{chosen['topic']}|{m or 'any'}").home / "manifest.json",
                         BlockFiles(state, name_of(chosen["topic"], m)).home / "manifest.json"]
                     for m in MODALITIES}
            modality = min(MODALITIES, key=lambda m: max([h.stat().st_mtime for h in homes[m] if h.is_file()]
                                                         or [self._built_at(chosen["topic"], m)]))
            said = refinery.from_hub(chosen["topic"], modality)
            said["why"] = chosen["why"] + [f"modality {modality or 'any'}"]
        self.shared.tell(f"Datasets: {said['name']} — {said['rows']} rows crossed into one pool, "
                         f"{said['kept']} kept in weighted groups, {said['cold']} compressed, "
                         f"{said['removed']} removed; beats a random block by {said['gain']:+.4f}.")
        # Intention: AND ONE STEP OF COMBINING SKILLS (warp2/refine/combine.py):
        # one more skill tried on top of the best accepted combination.
        from warp2.refine.combine import Combiner
        combined = Combiner(state).step()
        if combined.get("did") in ("combined", "tried"):
            self.shared.tell(f"Skills: {'accepted' if combined['accepted'] else 'tried'} "
                             f"{' + '.join(combined['skills'])} (transfer {combined['transfer']:+.4f}).")
        # Intention: AND WHERE THE TRAINING PATH STANDS (warp2/refine/recipe.py):
        # how far each run has got and what it has taken — the record a new
        # model is planned with.
        from warp2.refine.recipe import Recipe
        return {"did": "refined", "name": said["name"], "rows": said["rows"], "kept": said["kept"],
                "cold": said["cold"], "removed": said["removed"], "gain": said["gain"],
                "written": said.get("written"), "combined": combined, "why": said.get("why", ["the work changed"]), "recipe": Recipe(state, "gate_compliance").what_it_takes()}

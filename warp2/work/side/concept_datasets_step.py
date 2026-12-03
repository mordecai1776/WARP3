# WARP3/warp2/work/side/concept_datasets_step.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/concept_datasets_step.py
#  Used by   : warp2/work/side/turns.py (one of the side steps; the web lane
#              owns it — warp2/work/lanes.py WEB_STEPS).
#  Uses      : warp2/ask/visual.py (VisualLearning: the reference pictures),
#              warp2/ask/concept_worth.py (references_of: the usable ones),
#              warp2/work/side/concept_datasets.py (ConceptDatasets: the
#              dataset generation system asked by name),
#              warp2/work/side/step.py.
#  Description:
#    The normal concept pairs fed by the dataset generation system, as their
#    own step: the concept pairs with the fewest usable pictures are asked
#    for by name (ConceptDatasets.thin), PER_TURN a turn, and what comes is
#    put in as their references. It reads no measurement: the picture-concept
#    report and every self-test are left alone (Codex 864/867: a self-test
#    measures and stores only).
#    The receipt carries the selector's inputs: each concept's count of
#    usable pictures and their ids (BUILD_LOG 871, Muse-766).
#  User intention (Andrew, 2026-10-28): "look into wiring the dataset
#    generation system to this part of the eye as well as the normal concept
#    pairs"; "go on and do so". BUILD_LOG 863, 865, 868.
# ============================================================================
"""The concept pairs with the fewest pictures get whole datasets."""
from __future__ import annotations

from pathlib import Path

from warp2.work.side.step import Step


class ConceptDatasetsStep(Step):
    """Intention: the dataset generation system feeding the concept pairs, chosen by how little each has to learn from."""

    verb = "feed_concept_datasets"
    target = "state:visual_learning"
    produced = ("state:visual_learning",)

    def _known(self):
        """Intention (BUILD_LOG 932): the names of the concept pairs the Eye holds — the only names worth a dataset.
        An Eye that cannot be read stops the turn with the reason (2026-11-07) - it used to mean "no filter", and
        every concept was fed."""
        from projects.behemoth_eye.eye.warp_eye import WarpEye, _registry
        # Intention (Andrew, 2026-11-08 15:39: the program must not take the machine's memory): an Eye this step opened
        # only to read its names is let go again; one already open here (someone's work) is left as it is.
        home = str((Path(self.shared.state) / "models" / "eye").resolve())
        was_open = home in _registry()
        names = set(WarpEye.for_state(self.shared.state).eye.concepts.pairs)
        if not was_open:
            WarpEye.forget(self.shared.state)
        return names

    def body(self) -> dict:
        """Intention: the thinnest concepts asked for by name and put in; what each got said."""
        from warp2.ask import concept_worth
        from warp2.ask.visual import VisualLearning
        from warp2.work.side.concept_datasets import ConceptDatasets
        learning = VisualLearning(self.shared.root, self.shared.state)
        references = concept_worth.references_of(learning)
        names = ConceptDatasets.thin(references, known=self._known())
        if not names:
            return {"fed": 0, "why": "no concept the Eye holds is named on more than one usable picture yet"}
        said = ConceptDatasets(self.shared.root, self.shared.state).feed(names=names)
        if not said:
            return {"fed": 0, "why": "every concept was asked for lately or enough times"}
        return {"fed": len(said), "selector": SELECTOR, "datasets": chosen_on(said, ConceptDatasets.inventory(references))}


# Intention (BUILD_LOG 871, Muse-766; 932): the receipt says how the concepts were chosen, in words.
SELECTOR = ("thin: of the concepts the Eye holds a pair for, usable pictures each is named on, counted; more than one; "
            "fewest first; no report read")
# Intention: at most this many picture ids shown per concept on the receipt (the count is always whole).
SHOWN = 40


def chosen_on(said: list, inventory: dict) -> list:
    """Intention (BUILD_LOG 871): each concept fed, with the selector's own inputs on it — how many usable
    pictures it was named on and which — so the choice can be checked from the receipt alone."""
    out = []
    for entry in said:
        pictures = list(inventory.get(entry.get("concept"), []))
        out.append({**entry, "usable_pictures": len(pictures), "named_on": pictures[:SHOWN]})
    return out

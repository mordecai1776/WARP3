# WARP3/warp2/train/example_features.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/example_features.py
#  Used by   : warp2/train/learned_weight.py (what the trained weigher is shown
#              about one verified training example).
#  Uses      : warp2/train/mistakes.py (the refusal tally),
#              warp2/store/problem_web.py (which kind of problem a refusal is),
#              warp2/train/training_blocks.py (every build the gate judged),
#              warp2/models/model_customizer.py (the model's own flaws).
#  Description:
#    Turns one verified example into the item the trained weigher reads: how
#    builds in its folder have gone, which kind of problem its file was last
#    refused for, whether that is one of this model's own flaws, how often it
#    has been taught, and how old it is.
#  User intention (Andrew, 2026-09-13):
#    "This should be done by a model that is trained for the task and takes in
#    how the current part is doing and how others have done on similar task."
#    Andrew, 2026-09-18: feed the training blocks and the model's flaws into
#    the trained weigher. The training TEXT stays verified code only.
# ============================================================================
from __future__ import annotations

import posixpath
from datetime import datetime


def _folder(path: str) -> str:
    """Intention: one spelling of a folder, Windows or not."""
    return posixpath.dirname(str(path or "").replace("\\", "/"))


def _epoch(stamp) -> float:
    """Intention: the weigher reads ages from epoch seconds; a bad stamp is 0 (unknown)."""
    try:
        return datetime.fromisoformat(str(stamp)).timestamp()
    except (TypeError, ValueError):
        return 0.0


class ExampleFeatures:
    """What the trained weigher is told about each example.

    Intention: every reading comes off a record the machine already keeps.
    Nothing is invented for the weigher's sake; a missing reading is left out,
    and the weigher reads that as "none".
    """

    def __init__(self, store, mistakes, blocks=(), flaws=(), classify=None) -> None:
        """Intention: `blocks` are the judged builds; `flaws` are this model's own."""
        self.store = store
        self.mistakes = mistakes
        self.classify = classify or (lambda text: {})
        self.rate = self._folder_rates(blocks)
        self.flaws = {self._problem(flaw) for flaw in flaws} - {""}

    def _folder_rates(self, blocks) -> dict:
        """How often builds in each folder were accepted.

        Intention: "how others have done on similar task" — a folder is the
        nearest thing to a similar task that every example has.
        """
        seen: dict = {}
        for block in blocks:
            prov = getattr(block, "provenance", None) or {}
            target = prov.get("target") if isinstance(prov, dict) else ""
            if not target:
                continue
            ok, total = seen.get(_folder(target), (0, 0))
            seen[_folder(target)] = (ok + (1 if prov.get("gate_accepted") else 0), total + 1)
        return {folder: ok / total for folder, (ok, total) in seen.items() if total}

    def _problem(self, text: str) -> str:
        """Intention: the problem web's name for a complaint, or nothing."""
        if not text:
            return ""
        return str((self.classify(str(text)) or {}).get("node_id") or "")

    def of(self, example: dict, model: str = "") -> dict:
        """The item for one example."""
        artifact = str(example.get("artifact") or "")
        folder = _folder(artifact)
        said = self.mistakes.latest(artifact).get("said", "") if artifact else ""
        problem = self._problem(said)
        tags = [f"kind:{example.get('kind') or 'none'}", f"folder:{folder or 'none'}"]
        if problem:
            tags.append(f"problem:{problem}")
            if problem in self.flaws:
                tags.append("own_flaw")
        rating = example.get("rating")
        if rating is not None:
            tags.append(f"rating:{round(float(rating), 2)}")
        score = self.rate.get(folder)
        if score is None and rating is not None:
            score = float(rating)
        taught = self._taught(artifact)
        return {"score": score, "status": str(example.get("kind") or ""),
                "confirmed_by": str(model or ""), "time": _epoch(example.get("verified_at")),
                "round": taught, "tags": tags, "form": "code",
                "size": min(1.0, len(str(example.get("response") or "")) / 20000.0)}

    def _taught(self, path: str) -> int:
        """Intention: the same count `note_taught` writes and `by_teaching` reads."""
        from warp2.train.weights import TAUGHT
        if self.store is None or not path:
            return 0
        facts = self.store.current(subject=path, attr=TAUGHT)
        try:
            return int(float(facts[0]["value"])) if facts else 0
        except (TypeError, ValueError):
            return 0

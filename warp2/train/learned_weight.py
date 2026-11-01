# WARP2/warp2/train/learned_weight.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/learned_weight.py
#  Used by   : warp2/train/runner.py (one more reading on each example's
#              weight, from a trained model).
#  Uses      : warp2/train/weigher.py (Weigher — the trained pair),
#              warp2/train/example_features.py, warp2/train/round_ledger.py,
#              warp2/train/ranks.py (whether its readings are used),
#              warp2/train/training_blocks.py (the judged builds),
#              warp2/models/model_customizer.py + analysis.py (the model's
#              own flaws and how it is doing), warp2/store/problem_web.py.
#  Description:
#    The trained weigher for code rounds. It is taught from every finished
#    round, then says how much each verified example should count for this
#    model. Its answer is multiplied into the existing weight. The weigher is
#    kept between runs and taught only the lessons it has not had; when the
#    record no longer begins with the lessons it had, it is rebuilt from all.
#    It lives in the state folder's own Eye and is saved with it (BUILD_LOG
#    318), so "kept between runs" holds across restarts of the runner.
#    Its readings are used only once they rank held-out lessons better than
#    chance (warp2/train/ranks.py); until then every weight is left as it was.
#  User intention (Andrew, 2026-09-13):
#    "THE WEIGHTING MUST BE A TRAINED MODEL" — take in all data of the same
#    type, weighted for most effect, decided by a model trained for that task
#    which reads how the current part is doing and how others did.
#    Andrew, 2026-09-18: feed the blocks and the model's flaws into it; the
#    training text stays verified code only.
# ============================================================================
from __future__ import annotations

import hashlib

from warp2.train.ranks import beats_chance, rank_score


def _digest(keys: list) -> str:
    """Intention: one short fingerprint of an ordered list of lesson keys."""
    return hashlib.sha256("\n".join(keys).encode("utf-8")).hexdigest()[:24]


class LearnedWeight:
    """One reading on every example's weight, from a trained pair.

    Intention: IT ADDS A READING, IT DOES NOT REPLACE THE OTHERS. The four
    readings in weights.py are what the placebo arm has been measured
    against since 2026-09-12; swapping them out would end that experiment.
    An untaught weigher answers exactly one for every example, so until a
    round has finished nothing changes. With no Eye to build the pair from,
    it says so and answers one — it never falls back to a formula.
    """

    def __init__(self, state_dir, store, mistakes) -> None:
        """Intention: the same state, store and tally the runner already holds."""
        self.state_dir = state_dir
        self.store = store
        self.mistakes = mistakes

    def over(self, examples: list, model: str) -> dict:
        """What each example is worth to this model, and what that was based on."""
        from warp2.train.round_ledger import RoundLedger
        from warp2.train.weigher import Weigher
        features, doing = self._features(model)
        items = [features.of(one, model) for one in examples]
        # Intention (2026-10-17, BUILD_LOG 318): in THIS state folder's Eye,
        # so the lessons it was taught are on disk at the next round rather
        # than lost with the process that taught them.
        weigher = Weigher("code", fresh=False, state_dir=self.state_dir)
        if not weigher.ready:
            return {"items": items, "weights": [1.0] * len(items),
                    "said": "no Eye here to build the weigher from", "taught": 0}
        # Intention (2026-10-02, Andrew: "we need to make sure that everything
        # does steady improvements"): ONLY THE NEW LESSONS. The weigher was
        # rebuilt from nothing on every run and taught every lesson again, one
        # at a time, each time going over all it had kept — measured on the
        # live run: 5,316 lessons, over 40 minutes, growing with every round.
        # The kept part has had the first `count` lessons when the record
        # still begins with them (same keys, same order); it is taught the
        # rest in the same way. Anything else rebuilds it from all of them.
        lessons = RoundLedger(self.state_dir).lessons_keyed()
        keys = [key for key, _item, _worth, _by in lessons]
        had = weigher.had()
        start = int(had.get("count", 0) or 0)
        scored = list(had.get("scored") or [])
        if start > len(keys) or had.get("digest") != _digest(keys[:start]):
            weigher, start, scored = Weigher("code", state_dir=self.state_dir), 0, []
        learned = weigher.learn_many([(item, worth) for _key, item, worth, _by in lessons[start:]], doing=doing)
        taught = learned["taught"]
        scored += learned.get("scored") or []
        weigher.mark(len(keys), _digest(keys), scored=scored)
        weigher.keep()
        # Intention (Andrew, 2026-10-03: "Code weigher decision" — take it out
        # of the weighting until it can do the job). Measured that day: of
        # 5,316 lessons 5,037 were worth nought, and taught any way it ranked
        # held-out lessons at 0.50 — chance. Its readings change the weights
        # only once they rank the lessons it had not yet learned from better
        # than chance by two standard errors; until then they are left as
        # they were, and it keeps learning.
        rank = rank_score(scored)
        used = beats_chance(scored)
        weights = ([row["weight"] for row in weigher.over(items, doing=doing)] if used
                   else [1.0] * len(items))
        how = (f"used: ranks held-out lessons at {rank['auc']:.3f}" if used else
               f"not used yet: ranks held-out lessons at {rank['auc']:.3f} "
               f"({rank['good']} worthwhile, {rank['bad']} not), no better than chance")
        return {"items": items, "weights": weights, "taught": taught, "had": start, "doing": doing,
                "used": used, "rank": rank,
                "said": f"taught {taught} new credited example(s) of finished rounds"
                        f" (it had {start} already); {how}"}

    def _features(self, model: str):
        """The example reader, and how this model is doing.

        Intention: "how the current part is doing" is the model's gate pass
        rate from its own record, via the customizer. The customizer is given
        an analyzer on the real store; built bare, it reads nothing.
        """
        from warp2.models.analysis import ModelAnalyzer
        from warp2.models.model_customizer import ModelCustomizer
        from warp2.store.problem_web import ProblemWeb
        from warp2.train.example_features import ExampleFeatures
        customizer = ModelCustomizer(self.state_dir, analyzer=ModelAnalyzer(self.store))
        card = customizer.get_fingerprint(model)
        blocks = customizer.ingestor.load_blocks(domain="project", limit=2000)
        web = ProblemWeb()
        features = ExampleFeatures(self.store, self.mistakes, blocks=blocks,
                                   flaws=card.signature_flaws, classify=web.classify)
        return features, float(card.gate_pass_rate if card.total_trials else 0.5)

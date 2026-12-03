# WARP3/warp2/research/tests/test_models_say_how_far_research_can_be_relied_on.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/tests/test_models_say_how_far_research_can_be_relied_on.py
#  Used by   : pytest.
#  Uses      : warp2/research/reliability.py, warp2/work/side/{research_reliability,whole_papers,turns}.py, warp2/store/store.py.
#  Description:
#    A model's reply is read (a degree and a reason, or none - never a guess);
#    over three turns two stand-in models are each asked once about a source
#    left as its link, shown its abstract and what it supports; each answer is
#    a judgement with its reason; when both have said the source carries the
#    degree they come to and both reasons; a paper kept whole is not asked
#    about.
#  User intention (Andrew, 2026-11-19 17:43): "lets add a degree of reliability to research when it
#    is not the main source that we can get form all the models that touch it
#    with a reason on the tag." BUILD_LOG 1845r.
# ============================================================================
"""Each model says how far a source held only in part can be relied on; the source carries what they come to."""
from __future__ import annotations

from types import SimpleNamespace

from warp2.research.reliability import answer_of, joined
from warp2.store.store import Store, store_home
from warp2.work.side.research_reliability import DEGREE, WHY, ResearchReliabilityStep
from warp2.work.side.whole_papers import KEPT, LINK_ONLY, STATE


class _Fleet:
    """Intention: two stand-in models; what each was shown is kept."""

    def __init__(self) -> None:
        """Intention: nothing asked yet."""
        self.asked = []

    def names(self) -> list:
        """Intention: the models of the fleet."""
        return ["careful", "quick"]

    def ask(self, name: str, prompt: str) -> str:
        """Intention: each model's own reply."""
        self.asked.append((name, prompt))
        return "DEGREE: 700\nREASON: a preprint, and only its abstract is held." if name == "careful" else "it looks fine to me"


def test_a_reply_is_read_or_gives_nothing():
    assert answer_of("Degree = 640\nreason: peer reviewed,\n but only the abstract.") == (640, "peer reviewed, but only the abstract.")
    assert answer_of("it looks fine") == (None, "gave no degree that could be read") and answer_of("DEGREE: 5000")[0] is None
    assert joined([("a", 600, "x"), ("b", None, "y"), ("c", 800, "z")]) == (700, "a: x (600); b: y; c: z (800)")
    assert joined([("b", None, "y")])[0] is None


def test_every_model_is_asked_once_and_the_source_carries_what_they_come_to(tmp_path):
    store, fleet = Store(store_home(tmp_path / "state")), _Fleet()
    try:
        part, whole = "https://doi.org/10.1/x", "https://arxiv.org/abs/1111.00001v1"
        store.assert_fact(part, "has", attr=STATE, value=f"{LINK_ONLY}: only arXiv papers are fetched whole yet")
        store.assert_fact(part, "has", attr="title", value="A study of small files")
        store.assert_fact(part, "has", attr="content_digest", value=store.evidence.put("The abstract of the study."))
        store.assert_fact("finding:1", "has", attr="summary", value="Files can be kept small.")
        store.assert_fact(part, "supports", "finding:1")
        store.assert_fact(whole, "has", attr=STATE, value=KEPT)
        step = ResearchReliabilityStep(SimpleNamespace(state=tmp_path / "state", root=tmp_path, tell=print,
                                                       loop=SimpleNamespace(store=store, fleet=fleet)))
        first, second, third = step.body(), step.body(), step.body()
        assert (first["model"], first["degree"], second["model"], second["degree"]) == ("careful", 700, "quick", None)
        assert third["did"] == "nothing" and [name for name, _prompt in fleet.asked] == ["careful", "quick"]
        shown = fleet.asked[0][1]
        assert "A study of small files" in shown and "The abstract of the study." in shown and "Files can be kept small." in shown
        assert dict(store.attributed(DEGREE)) == {part: "700"}
        why = dict(store.attributed(WHY))[part]
        assert "careful: a preprint, and only its abstract is held. (700)" in why and "quick: gave no degree that could be read" in why
        judged = {f["subject"] for f in store.current(attr="about", value=part)}
        assert judged == {f"judgement:careful:reliability:{part}", f"judgement:quick:reliability:{part}"}
    finally:
        store.close()
    from warp2.work.side import turns
    assert ResearchReliabilityStep in turns.ORDER

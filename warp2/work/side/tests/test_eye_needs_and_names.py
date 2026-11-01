# WARP2/warp2/work/side/tests/test_eye_needs_and_names.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_eye_needs_and_names.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/eye_needs.py, warp2/work/side/eye_names.py,
#              warp2/store (Store, Questions), projects/behemoth_eye/eye;
#              torch.
#  Description:
#    The Eye's needs and names, carried through the WARP, checked by running
#    them: a need the Eye proposes is asked of a person once, and made into
#    an action on their yes (let go on a no); every model is asked to name
#    a found pair, and agreement of more than half (at least two) graduates
#    it; the Eye's own actions answer beside the WARP and are taught what
#    it did.
#  User intention (Andrew, 2026-09-19): "lets do all but the chat".
# ============================================================================
from __future__ import annotations

import torch

from warp2.store.questions import Questions
from warp2.store.store import Store
from warp2.work.side.eye_names import EyeNames, describe, first_name
from warp2.work.side.eye_needs import EyeNeeds


class _Loop:
    """Intention: the two doors the Eye's steps use — questions, and the models."""

    def __init__(self, tmp_path, fleet=None) -> None:
        self.store = Store(tmp_path / "state", run="eye", view_path=tmp_path / "view.sqlite3")
        self.questions = Questions(self.store)
        self.fleet = fleet


class _Fleet:
    """Intention: models that always give the same name."""

    def __init__(self, answers: dict) -> None:
        self.answers = answers

    def names(self, kind: str = "") -> list:
        return sorted(self.answers)

    def ask(self, name: str, prompt: str) -> str:
        return self.answers[name]


def _eye_with_a_need():
    from projects.behemoth_eye.eye import Eye
    from projects.behemoth_eye.eye.space import SPACE_WIDTH
    eye = Eye(slots=2, device="cpu")
    g = torch.Generator().manual_seed(0)
    base = torch.randn(SPACE_WIDTH, generator=g)
    for _ in range(4):
        eye.needs.record(base + 0.01 * torch.randn(SPACE_WIDTH, generator=g), "decide: go: yes", "the WARP")
        eye.needs.record(torch.randn(SPACE_WIDTH, generator=g), f"other {_}", "the WARP")
    return eye


def test_a_need_is_asked_once_and_made_on_a_yes(tmp_path):
    eye = _eye_with_a_need()
    loop = _Loop(tmp_path)
    needs = EyeNeeds(tmp_path / "state", loop)
    first = needs.run(eye)
    assert first["asked"] == 1 and first["made"] == []
    assert needs.run(eye)["asked"] == 0
    # Intention: asked about the action it is about, not about the whole Eye (#127).
    [question] = loop.questions.open_questions("eye action: decide: go: yes")
    assert "decide: go: yes" in question["text"]
    assert loop.questions.open_questions("component:eye") == []
    loop.questions.answer(question["question"], "yes, make it")
    assert needs.run(eye)["made"] == ["decide: go: yes"]
    assert "decide: go: yes" in eye.actions.pairs and eye.needed_actions() == []


def test_a_need_answered_no_is_let_go(tmp_path):
    eye = _eye_with_a_need()
    loop = _Loop(tmp_path)
    needs = EyeNeeds(tmp_path / "state", loop)
    needs.run(eye)
    [question] = loop.questions.open_questions("eye action: decide: go: yes")
    loop.questions.answer(question["question"], "no")
    assert needs.run(eye)["made"] == [] and "decide: go: yes" not in eye.actions.pairs
    assert needs.run(eye)["asked"] == 0


def test_the_models_name_what_the_eye_found_and_agreement_graduates_it(tmp_path):
    from projects.behemoth_eye.eye import Eye
    eye = Eye(slots=2, device="cpu")
    reader = eye.heads.readers["web"]
    data, meta = reader.read({"fur": 1.0, "claw": 1.0})
    eye.see(eye.heads.take("web", data, meta))
    holder = next(p for p in eye.concepts.pairs.values() if p.kind == "synthetic")
    assert "fur" in describe(holder) and first_name('Name: "bear parts".\nbecause') == "bear parts"
    loop = _Loop(tmp_path, _Fleet({"a": "bear parts", "b": "Bear parts", "c": "paws"}))
    said = EyeNames(tmp_path / "state", loop).run(eye)
    assert said["graduated"] is not None and "bear parts" in eye.concepts.pairs
    assert eye.named("fur") == "bear parts"
    assert _Loop(tmp_path / "x").fleet is None
    assert EyeNames(tmp_path / "state", _Loop(tmp_path / "y")).run(eye)["asked"] == 0


def test_the_eyes_own_actions_answer_beside_the_warp(tmp_path):
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    warp = WarpEye.for_state(tmp_path / "state")
    eye = warp.eye
    eye.need_action("decide: go: yes", ["decide: go: yes"])
    data, meta = eye.heads.readers["web"].read({"kind:build": 1.0})
    seen = eye.see(eye.heads.take("web", data, meta))
    warp.answer_with_actions(seen, "decide: go: yes")
    warp.answer_with_actions(seen, "decide: go: no")
    assert warp.answers["decide: go: yes"]["times"] == 2
    WarpEye.forget(tmp_path / "state")


def test_the_web_votes_by_the_titles_it_finds_and_hidden_pairs_are_described_by_their_tokens(tmp_path):
    from projects.behemoth_eye.eye import Eye
    from warp2.work.side.eye_names import WEB, describe, query, title_name
    eye = Eye(slots=2, device="cpu")
    reader = eye.heads.readers["web"]
    data, meta = reader.read({"fur": 1.0, "claw": 1.0})
    eye.see(eye.heads.take("web", data, meta))
    holder = next(p for p in eye.concepts.pairs.values() if p.kind == "synthetic")
    assert set(query(holder).split()) == {"fur", "claw"}
    assert title_name({"title": "Bear - Wikipedia"}) == "Bear"
    pages = [{"url": "u1", "title": "Bear - Wikipedia"}, {"url": "u2", "title": "Bear (animal)"},
             {"url": "u3", "title": "Bear"}]
    said = EyeNames(tmp_path / "state", _Loop(tmp_path), look=lambda q: pages).run(eye)
    assert said["graduated"] is not None and "Bear" in eye.concepts.pairs
    assert any(v["source"].startswith("web:") for v in said["votes"])
    hidden = eye.concepts.add_hidden(["piece 1"])
    hidden.near = {"x": 3.0, "y": 0.1}
    assert "x" in describe(hidden) and query(hidden) == "x"


def test_a_proven_action_acts_for_the_decision(tmp_path):
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    from warp2.decide.model import DecisionModel
    state = tmp_path / "state"
    warp = WarpEye.for_state(state)
    model = DecisionModel("go", ["yes", "no"], state)
    name = f"{model.pair.name}: yes"
    warp.eye.need_action(name, [name])
    warp.answers[name] = {"times": 10, "same": 10, "did": 5}
    assert warp.proven(name)
    warp.answers[name] = {"times": 10, "same": 5, "did": 5}
    assert not warp.proven(name)
    warp.answers[name] = {"times": 10, "same": 10, "did": 5}
    features = {"kind:build": 1.0}
    seen = warp.eye.see(warp.piece(dict(features), "web"))
    for _ in range(30):
        warp.eye.teach_action(name, seen, name)
    assert warp.act(dict(features), [name])
    assert model.probabilities(features) == {"yes": 1.0, "no": 0.0}
    WarpEye.forget(state)


def test_a_question_about_one_action_does_not_hold_the_whole_eye(tmp_path):
    """WHAT FROZE THE EYE FOR A DAY (#127).

    Intention: the hold is right — when Andrew has asked something, nothing
    about that thing moves. But the question is about ONE proposed action, and
    asking it about `component:eye` stopped every altering action on the Eye:
    measured 2026-09-20, `train_eye` and `train_chat` refused on every turn
    while four such questions waited. The question is asked about the action
    it is about.
    """
    from warp2.store.questions import Questions
    from warp2.store.store import Store

    store = Store(tmp_path / "state", run="eye", view_path=tmp_path / "view.sqlite3")
    questions = Questions(store)
    asked = questions.ask("eye action: blocks: fleet: right",
                          "Should the Eye get its own action for it?")
    held = [row["object"] for row in store.current(subject=asked["question"], relation="derives")]
    assert held == ["eye action: blocks: fleet: right"]
    assert "component:eye" not in held
    store.close()

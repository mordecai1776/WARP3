# WARP3/warp2/work/side/tests/test_eye_needs_and_names.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_eye_needs_and_names.py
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
    # Intention (BUILD_LOG 2377): one model answers a turn; agreement comes on the second.
    first = EyeNames(tmp_path / "state", loop).run(eye)
    assert first["graduated"] is None and [v["source"] for v in first["votes"]] == ["model:a"]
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
    # Andrew, 2026-11-10 18:02/18:10: "a concept pair for each word"; "Anything that is given a token gets a
    # synthetic pair." So each token is its own pair, and each pair is looked up by its own token.
    found = {p.name: p for p in eye.concepts.pairs.values() if p.kind == "synthetic"}
    assert set(found) == {"fur", "claw"}
    assert query(found["fur"]) == "fur" and query(found["claw"]) == "claw"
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


def test_a_question_asked_about_a_label_is_withdrawn_and_a_new_need_is_marked_done(tmp_path):
    """Intention (2026-11-22): an open question from before needs came only from what was done was about an
    example's label - it is withdrawn, never answered; a need asked now is marked as from something done."""
    import json
    eye = _eye_with_a_need()
    loop = _Loop(tmp_path)
    old = loop.questions.ask("eye action: blocks: text: right", "old question about a label")
    home = tmp_path / "state" / "models" / "eye"
    home.mkdir(parents=True, exist_ok=True)
    (home / "needs_asked.json").write_text(json.dumps(
        {"blocks: text: right": {"question": old["question"], "state": "asked"}}), encoding="utf-8")
    assert EyeNeeds(tmp_path / "state", loop).run(eye)["asked"] == 1
    kept = json.loads((home / "needs_asked.json").read_text(encoding="utf-8"))
    assert kept["blocks: text: right"]["state"] == "withdrawn"
    assert kept["decide: go: yes"] == {"question": kept["decide: go: yes"]["question"], "state": "asked",
                                       "from": "done"}
    assert loop.questions.open_questions("eye action: blocks: text: right") == []


def test_needs_saved_from_labels_are_let_go_and_new_ones_come_back():
    """Intention (2026-11-22): a needs record saved before "done_only" came from labels and is dropped; one saved
    now comes back as it was."""
    from projects.behemoth_eye.eye.needs import Needs
    eye = _eye_with_a_need()
    kept = eye.needs.kept()
    again = Needs()
    again.restore(kept)
    assert set(again.by_what) == set(eye.needs.by_what)
    old = dict(kept)
    old.pop("done_only")
    older = Needs()
    older.restore(old)
    assert older.by_what == {} and older.count == 0


def test_the_warp_doing_what_no_action_does_is_written_as_a_need():
    """Intention (2026-11-22): answer_with_actions writes a real doing that no action does as a need; an action's
    own doing is not one."""
    from types import SimpleNamespace
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    written = []
    warp = object.__new__(WarpEye)
    warp.answers = {}
    warp.eye = SimpleNamespace(actions=SimpleNamespace(pairs={"draw": SimpleNamespace(choices=["pixels"])}),
                               record_outside_action=lambda seen, what, by: written.append(what),
                               teach_action=lambda name, seen, wanted: None)
    seen = SimpleNamespace(actions=[])
    warp.answer_with_actions(seen, "draw")
    warp.answer_with_actions(seen, "")
    warp.answer_with_actions(seen, "write a file")
    assert written == ["write a file"]


class _CutFleet(_Fleet):
    """Intention: a model that fails, then models whose asking is cut (a restart) after the first answer."""

    def __init__(self, answers: dict, fails: str) -> None:
        super().__init__(answers)
        self.fails, self.asked = fails, []

    def ask(self, name: str, prompt: str) -> str:
        self.asked.append(name)
        if name == self.fails:
            raise TimeoutError("the house cut it")
        if len(self.asked) > 2:
            raise KeyboardInterrupt("the runner was stopped mid-turn")
        return self.answers[name]


def test_one_source_answers_a_turn_and_who_answered_is_kept_at_once(tmp_path):
    """Intention (BUILD_LOG 2377): the asking holds the runner's main lane, so a turn ends at the first answer; a
    failing model does not end it; and who answered is written before the next ask, so a cut turn is not asked
    again."""
    import json
    from projects.behemoth_eye.eye import Eye
    eye = Eye(slots=2, device="cpu")
    data, meta = eye.heads.readers["web"].read({"fur": 1.0, "claw": 1.0})
    eye.see(eye.heads.take("web", data, meta))
    fleet = _CutFleet({"a": "x", "b": "bear parts", "c": "bear parts"}, fails="a")
    names = EyeNames(tmp_path / "state", _Loop(tmp_path, fleet))
    said = names.run(eye)
    assert fleet.asked == ["a", "b"] and said["graduated"] is None
    assert said["votes"][0]["model"] == "a" and said["votes"][1]["source"] == "model:b"
    kept = json.loads(names.path.read_text(encoding="utf-8"))
    assert list(kept.values()) == [["b"]]
    try:
        names.run(eye)
    except KeyboardInterrupt:
        pass
    assert list(json.loads(names.path.read_text(encoding="utf-8")).values()) == [["b"]]

# WARP3/projects/behemoth_eye/eye/tests/test_a_labels_node_is_fitted_with_its_pair.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_labels_node_is_fitted_with_its_pair.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/node_fit.py (NodeFit); eye/divide_out.py (LessonRows.keep_state, states, take);
#              eye/activation.py (ActivationNodes); eye/lesson_look.py (LabelTaught, FitUntilStill, WholeTag);
#              eye/eye.py (Eye.lesson); eye/concept_cycle.py (first_looks, sides_of); eye/warp_eye.py (WEB); torch.
#  Description:
#    A label's activation node is fitted on the lesson's kept pieces as its pair is (BUILD_LOG 2945). Checked:
#    a look's state is kept beside its rows under its lesson and let go with them; a node that says yes on every
#    piece is brought to yes on its own pieces and no on the other label's, however alike the states are, and the
#    count of right ones never falls; nothing is fitted when there is no "is not" or no node; the state a lesson
#    reads is the state a look's first cycle reads (every first look, not the data looks alone); and the
#    lesson's own steps fit the node and say what it did.
#  User intention (Andrew, 2026-12-13 13:51): "The concepts should fire in layers and they should feed into each
#    other"; 2026-12-06 16:24: "a steady line of improvement. That is our goal post".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.activation import ActivationNodes  # noqa: E402
from behemoth_eye.eye.concept_cycle import first_looks, sides_of  # noqa: E402
from behemoth_eye.eye.divide_out import LessonRows  # noqa: E402
from behemoth_eye.eye.lesson_look import FitUntilStill, LabelTaught, WholeTag  # noqa: E402
from behemoth_eye.eye.node_fit import NodeFit  # noqa: E402
from behemoth_eye.eye.warp_eye import WEB  # noqa: E402

WIDE = 16  # fault: ok a stand-in state's width


def _piece(eye, tokens):
    """Intention: a web piece with these tokens on it."""
    data, meta = eye.heads.readers[WEB].read({t: 1.0 for t in tokens})
    return eye.heads.take(WEB, data, meta)


def _alike(seed: int, last: float) -> torch.Tensor:
    """Intention: a state that is the same as every other but for a little noise and its last place."""
    state = torch.ones(WIDE) + torch.rand(WIDE, generator=torch.Generator().manual_seed(seed)) / 100
    state[-1] = last
    return state.reshape(1, -1)


def _eye_with(nodes, kept: dict) -> SimpleNamespace:
    """Intention: just what the fit reads of an Eye - its nodes, its settings, its turn clock and the kept states."""
    return SimpleNamespace(concept_activation=nodes, settings={"activation_point": 1.0}, clock=None,
                           turn_lesson_states=kept)


def test_a_looks_state_is_kept_under_its_lesson_and_let_go_with_the_rows():
    """Intention: kept by lesson and label, on the CPU; taking the rows lets the states go too."""
    eye = SimpleNamespace()
    LessonRows.keep_state(eye, "animal", "animal: cat", torch.ones(1, WIDE))
    LessonRows.keep_state(eye, "animal", "animal: dog", torch.zeros(1, WIDE))
    LessonRows.keep_state(eye, "sound", "sound: bark", torch.ones(1, WIDE))
    assert [label for label, _ in LessonRows.states(eye, "animal")] == ["animal: cat", "animal: dog"]
    assert LessonRows.states(eye, "none kept") == []
    LessonRows.take(eye)
    assert LessonRows.states(eye, "animal") == [] and LessonRows.states(eye, "sound") == []


def test_a_node_that_says_yes_everywhere_is_brought_to_its_own_pieces():
    """Intention: states alike but for one place; the node is first taught yes on the other label's pieces, so it
    says yes on all. Fitted, it says yes on its own and no on the other's, and the right count did not fall."""
    nodes = ActivationNodes("concepts", WIDE)
    nodes.join("animal: cat")
    kept = [("animal: cat", _alike(k, 1.0)) for k in range(3)] + [("animal: dog", _alike(k + 9, 0.0)) for k in range(3)]
    for _, state in kept[3:]:
        nodes.settle(state, "animal: cat", 1.0)
    eye = _eye_with(nodes, {"animal": kept})
    assert NodeFit.right(eye, "animal: cat", kept) < len(kept)
    said = NodeFit.lesson(eye, "animal", "animal: cat")
    assert said["of"] == len(kept) and said["right_after"] >= said["right_before"] and said["passes"] >= 1
    assert said["right_after"] == len(kept), said
    for label, state in kept:
        assert nodes.fires(nodes.shares(state, ["animal: cat"]), "animal: cat", 1.0) == (label == "animal: cat")


def test_nothing_is_fitted_without_an_is_not_or_without_a_node():
    """Intention: with only the label's own pieces kept there is no "is not" to teach; a label with no node is
    left alone; and nothing kept is nothing done."""
    nodes = ActivationNodes("concepts", WIDE)
    nodes.join("animal: cat")
    own = [("animal: cat", _alike(k, 1.0)) for k in range(2)]
    assert NodeFit.lesson(_eye_with(nodes, {"animal": own}), "animal", "animal: cat") is None
    both = own + [("animal: dog", _alike(7, 0.0))]
    assert NodeFit.lesson(_eye_with(nodes, {"animal": both}), "animal", "animal: bird") is None
    assert NodeFit.lesson(_eye_with(nodes, {}), "animal", "animal: cat") is None


def test_the_state_a_lesson_reads_is_the_state_a_looks_first_cycle_reads():
    """Intention: every first look of the piece - its data and its metadata - as the cascade's first cycle reads
    them (concept_cycle.run), not the data looks alone."""
    eye = Eye(slots=2, device="cpu")
    taken = _piece(eye, ["ear", "tail"])
    sides = sides_of(eye._through_head(taken))
    looks = first_looks(sides)
    assert {look.side for look in looks} >= {"data", "metadata"}
    adapted, _ = eye.concept_cycle.read_looks(sides, looks)
    empty = eye.token_layer(taken, sides)[0]
    whole = eye.concept_cycle.state(adapted, empty, []).reshape(1, -1)
    data_only = eye.concept_cycle.state(adapted[[i for i, look in enumerate(looks) if look.side == "data"]],
                                        empty, []).reshape(1, -1)
    state = eye.lesson(taken)["state"]
    assert torch.allclose(state, whole) and not torch.allclose(state, data_only)


def test_the_lessons_own_steps_fit_the_node_and_say_what_it_did():
    """Intention: two labels taught by the lesson's own steps; from the second label on, the fit says what the
    node's fit did, and the node is right on at least as many kept pieces as before."""
    eye = Eye(slots=2, device="cpu")
    kinds = {"animal: cat": ["ear", "whisker"], "animal: bird": ["wing", "beak"]}
    said = {}
    for _ in range(2):  # fault: ok Andrew's own number - "AND IT COULD GROW FROM TWO"
        for label, tokens in kinds.items():
            taken = _piece(eye, tokens)
            had = label in eye.concepts.pairs
            seen = eye.see(taken, person_tags=[WholeTag.of(label, taken)])
            LabelTaught(eye).teach(taken, label, had, seen, list(kinds))
            said[label] = FitUntilStill.lesson(eye, "animal", label)
    assert len(LessonRows.states(eye, "animal")) == 4  # fault: ok two lessons of two labels
    kept_then = {"animal: cat": 3, "animal: bird": 4}  # fault: ok how many pieces were kept at each label's last fit
    for label in kinds:
        node = said[label]["node"]
        assert node is not None and node["of"] == kept_then[label] and node["right_after"] >= node["right_before"]

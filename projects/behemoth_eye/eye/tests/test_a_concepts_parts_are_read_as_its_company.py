# WARP3/projects/behemoth_eye/eye/tests/test_a_concepts_parts_are_read_as_its_company.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_concepts_parts_are_read_as_its_company.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/prerequisites.py (PrerequisiteBook), eye/eye.py (Eye.readings), eye/warp_eye.py (EyeBook,
#              WarpEye - prerequisites.json), pairs/pop_net.py (growth_held), pairs/task_guard.py; torch.
#  Description:
#    A concept linked to its parts reads the whole tree under it first as its company, deepest first; whether a
#    part fires is the activation layer's rule with no cap on how many; the links are saved beside the Eye and
#    come back; a network held from growing refuses a grown node and does not grow where it helps; and the hold
#    is kept with the network.
#  User intention (Andrew, 2026-11-05 18:57): "Let's go with number 2" (a named prerequisite link the read uses
#    as company); "I like the idea of freezing while it's running its previous concept pairs". 19:06-19:07:
#    "practically no limit to how many sub-concept pairs feed into the concept pair being trained"; "the
#    subconcept pairs should have subconcept pairs of their own, making a true tree. The activation system
#    should be what determines whether it fires or not."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from behemoth_eye.eye.prerequisites import PrerequisiteBook  # noqa: E402
from behemoth_eye.eye.warp_eye import EyeBook, WarpEye  # noqa: E402


def _book_with_parts(tmp_path):
    """Intention: an Eye with a two-class task and a parts part for one class, the whole linked to its parts."""
    torch.manual_seed(0)
    book = EyeBook(tmp_path, device="cpu")
    book.learn("task: t", torch.rand(6, 3, 16, 16), ["dress", "bag"] * 3, ["bag", "dress"], "image")
    book.learn("parts: dress", torch.rand(6, 3, 16, 16), ["dress fabric", "dress buttons"] * 3,
               ["dress buttons", "dress fabric"], "image")
    book.learn("parts: dress fabric", torch.rand(4, 3, 16, 16), ["weave", "thread"] * 2, ["thread", "weave"], "image")
    parts = ["parts: dress: dress fabric", "parts: dress: dress buttons"]
    book.warp.eye.prerequisites.link("task: t: dress", parts)
    book.warp.eye.prerequisites.link(parts[0], ["parts: dress fabric: weave"])
    return book, parts


def test_the_book_links_a_whole_to_its_parts_once_each():
    """Intention: never twice, never itself; wholes found from a part."""
    book = PrerequisiteBook()
    assert book.link("dress", ["fabric", "buttons", "fabric", "dress"]) == ["fabric", "buttons"]
    assert book.of("dress") == ["fabric", "buttons"] and book.of("hat") == []
    assert book.wholes_of("buttons") == ["dress"]
    assert PrerequisiteBook().restore(book.kept()).of("dress") == ["fabric", "buttons"]


def test_the_tree_is_read_deepest_first_and_a_loop_is_walked_once():
    """Intention: a sub-concept's own sub-concepts come before it; a link back up is not followed again."""
    book = PrerequisiteBook()
    book.link("dress", ["fabric", "buttons"])
    book.link("fabric", ["weave", "thread"])
    book.link("thread", ["dress"])
    assert book.tree("dress") == ["weave", "thread", "fabric", "buttons"]


def test_the_activation_rule_says_what_fires_with_no_cap():
    """Intention: every pair whose share meets the even share fires, however many there are (Andrew, 19:07: "no
    limits on how many subnetworks a concept can have going into it. The activation system should be what
    determines whether it fires")."""
    from behemoth_eye.eye.activation import ActivationLayer
    given = {f"p{i}": 1.0 for i in range(30)}
    given["p0"] = 0.01  # under the even share, 1 of 30
    layer = ActivationLayer("concepts", 4, "cpu")
    assert sum(layer.fires(given, name) for name in given) == 29 and not layer.fires(given, "p0")
    # Intention (Andrew, 19:11: "There should never be a hard cap anywhere ever"): the master's pick has none either.
    assert len(layer.pick(given, set())) == 29


def test_a_part_read_brings_the_concepts_parts_as_company_first(tmp_path):
    """Intention: reading the task part, the whole tree under its concepts is the company brought first, deepest
    first - the part's part, then the parts - before any other."""
    book, parts = _book_with_parts(tmp_path)
    part = book.pair("task: t", ["bag", "dress"], "image")
    array, modality = part._as_piece(torch.rand(3, 16, 16))
    names = [part.concept(c) for c in ["bag", "dress"]]
    # Intention: read as the part itself reads its own kept example (EyePart.read) - the door counts it as not dehydrated.
    book.warp.eye.readings(book.warp.piece(array, modality, not_dehydrated=True), names, part="task: t")
    company = list(book.warp.eye.last_company)
    assert company[:3] == ["parts: dress fabric: weave"] + parts, company


def test_the_links_are_saved_beside_the_eye_and_come_back(tmp_path):
    """Intention: prerequisites.json is written with the Eye and read when it is opened again."""
    book, parts = _book_with_parts(tmp_path)
    book.save()
    assert (Path(tmp_path) / "models" / "eye" / "prerequisites.json").is_file()
    again = WarpEye.for_state(tmp_path, device="cpu")
    assert again.eye.prerequisites.of("task: t: dress") == parts


def test_a_held_network_does_not_grow_and_keeps_the_hold(tmp_path):
    """Intention: with growth_held the guard refuses a grown node and the epoch's own growth is skipped; the hold
    is saved with the network."""
    from adaptive_layers.group_graph import EditProposal
    from behemoth_eye.pairs.pop_net import PopNet
    net = PopNet("held", 2, "vector", device="cpu", width=8)
    net.growth_held = True
    net._guard()
    decision = net.controller.bundle.validation.validate(
        EditProposal(action="add_node", group_id="L0_G0", level=0, score=1.0, reason="test", payload={}), None)
    assert not decision.accepted and decision.reason == "growth_held_for_parts"
    before = net.nodes()
    net.last_ability = 0.0
    net._grow_where_it_helps()
    assert net.nodes() == before
    assert PopNet.restore(net.kept(), device="cpu").growth_held is True


def test_a_lesson_reads_its_rows_with_the_parts_as_company(tmp_path, monkeypatch):
    """Intention: the rows a part keeps and teaches on are read with its parts' company in them (else the pair never
    learns to read from its parts); with every part firing, the rows differ from a read with no company."""
    book, parts = _book_with_parts(tmp_path)
    eye = book.warp.eye
    monkeypatch.setattr(type(eye.concept_activation), "fires", lambda self, given, name, point=1.0: True)
    part = book.pair("task: t", ["bag", "dress"], "image")
    array, modality = part._as_piece(torch.rand(3, 16, 16))
    piece = book.warp.piece(array, modality, not_dehydrated=True)  # Intention: as the part reads its own kept example.
    names = [part.concept(c) for c in ["bag", "dress"]]
    alone = eye.piece_rows(piece)
    with_parts = eye.piece_rows(piece, names, part="task: t")
    assert alone.shape == with_parts.shape and not torch.equal(alone, with_parts)
    # Intention: a new link drops the kept rows, so the next lesson reads them again with the company.
    from warp2.capability.components import ComponentSearch
    assert ComponentSearch.rows_again(book, "task: t: dress") >= 4
    assert all(k[4] is None for k in book.warp.pending["task: t"])

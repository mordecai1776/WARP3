# WARP2/projects/behemoth_eye/eye/heads/tests/test_web_folds_to_its_room.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/heads/tests/test_web_folds_to_its_room.py
#  Used by   : pytest (warp2/run_tests.py).
#  Uses      : eye/heads/web.py (Web, from_text, from_tags, WebReader, tokens_room, cell_bytes).
#  Description: a web with more tokens than the grid has room for is folded, deepest blocks first, into what holds
#    them; nothing is lost from the metadata side; a web that fits is untouched (BUILD_LOG 936).
#  User intention (Andrew, 2026-10-29): "All of the things that have been done should be training" — a long graded
#    answer must be a web the Eye can hold, not a MemoryError.
# ============================================================================
"""The web grid fits the room there is."""
import numpy as np

from projects.behemoth_eye.eye.heads import web as heads_web
from projects.behemoth_eye.eye.heads.web import WebReader, from_tags, from_text, tokens_room, cell_bytes


def test_a_text_web_folds_its_lines_words_into_their_first_token():
    text = "def f(x):\n    return x + 1\n    y = 2\nprint(f(3))\n"
    web = from_text(text)
    whole = len(web.nodes)
    folded = web.folded(4)
    assert len(folded.nodes) <= 4 < whole
    assert sum(n.folded for n in folded.nodes) + len(folded.nodes) == whole, "every token is in a block"
    assert sum(n.weight for n in folded.nodes) == sum(n.weight for n in web.nodes), "the weight is kept"
    assert all(n.depth == 0 for n in folded.nodes) and all((a != b) for a, b, _ in folded.edges)
    assert web.folded(whole) is web, "a web that fits is itself"


def test_a_tag_web_folds_words_first_then_held_tags():
    tags = [{"name": "top", "weight": 1.0, "says": "one two three four five",
             "holds": [{"name": "inner", "weight": 1.0, "says": "six seven eight"}]}]
    web, _ = from_tags(tags)
    words_folded = web.folded(2)
    assert [n.name for n in words_folded.nodes] == ["top", "inner"]
    assert words_folded.nodes[0].folded == 5 and words_folded.nodes[1].folded == 3
    assert ("holds" in words_folded.kinds()) and ("says" not in words_folded.kinds())
    one = web.folded(1)
    assert [n.name for n in one.nodes] == ["top"] and one.nodes[0].folded == 9 and one.edges == {}


def test_the_reader_folds_to_the_room_and_the_text_comes_back_whole(monkeypatch):
    text = "\n".join(f"line {i} has some words in it" for i in range(50))
    monkeypatch.setattr(heads_web, "tokens_room", lambda channels: 60)
    data, meta = WebReader().read(text)
    assert data.shape[1] <= 60 and meta.extra["tokens_whole"] > 60 and len(meta.extra["nodes"]) == data.shape[1]
    assert WebReader().write(data, meta) == text


def test_the_room_follows_the_memory_free_and_the_cell_cost(monkeypatch):
    from projects.behemoth_eye.eye import step_room
    monkeypatch.setattr(step_room, "machine_free", lambda: 2 * 3 * cell_bytes() * 100 * 100)
    assert tokens_room(3) == 100, "half of free over three channels' cell cost, square-rooted"
    monkeypatch.setattr(step_room, "machine_free", lambda: 0)
    assert tokens_room(3) == 1
    assert cell_bytes() == int(np.dtype(np.float32).itemsize + 4 * 8 + 1 + 4 + 8 * 7 + 4 + 8 * 0) or cell_bytes() > 60

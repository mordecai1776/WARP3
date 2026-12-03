# WARP3/warp2/parts/tests/test_from_siblings.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/tests/test_from_siblings.py
#  Used by   : pytest.
#  Uses      : warp2/parts/{from_siblings,patterns,builder,skeleton}.py.
#  Description:
#    A new part written by code from the common set: only when the tree writes
#    it one way in more than one place, with the new part's own signature and
#    intention note kept, and with no model asked.
#  User intention (Andrew, 2026-09-23): "automate the smallest".
# ============================================================================
from __future__ import annotations

from warp2.parts.from_siblings import FromSiblings
from warp2.parts.patterns import Patterns

GAME = ("class Game:\n    def done(self):\n        \"\"\"Intention: over when no moves are left.\"\"\"\n"
        "        return not self.moves\n")
STUB = "    def done(self):\n        \"\"\"Intention: the round is over.\"\"\"\n        ...\n"


def _tree(tmp_path, copies):
    for index in range(copies):
        home = tmp_path / "projects" / f"g{index}"
        home.mkdir(parents=True)
        (home / "game.py").write_text(GAME, encoding="utf-8")
    patterns = Patterns(tmp_path, tmp_path / "state")
    patterns.refresh()
    return FromSiblings(tmp_path, patterns)


def test_a_part_the_tree_writes_one_common_way_is_written_that_way(tmp_path):
    written, source = _tree(tmp_path, 2)("Game.done", STUB, ["self"])
    assert source.endswith("::Game.done")
    assert written == ("    def done(self):\n        \"\"\"Intention: the round is over.\"\"\"\n"
                       "        return not self.moves\n")


def test_one_example_is_not_a_common_part(tmp_path):
    assert _tree(tmp_path, 1)("Game.done", STUB, ["self"]) == ("", "")
    assert _tree(tmp_path / "other", 2)("Game.done", STUB, ["self", "extra"]) == ("", "")


def test_the_builder_writes_it_without_asking_a_model(tmp_path):
    from warp2.parts.builder import PartsBuilder
    from warp2.parts.skeleton import Skeleton
    builder = PartsBuilder(tmp_path)
    builder.siblings = _tree(tmp_path, 3)
    outline = Skeleton("class Game:\n" + STUB)

    class NoModel:
        def __call__(self, *args, **kwargs):
            raise AssertionError("a model was asked for a common part")

    builder.body_ask = NoModel()
    filled, piece = builder._part(None, outline, "Game.done", "projects/new/game.py", "", "", ("m",))
    assert "return not self.moves" in filled.source and piece.by.startswith("code:")

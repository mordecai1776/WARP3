# WARP3/projects/game_builder/tests/test_a_copy_is_fetched_with_its_licence.py
#
# ============================================================================
#  Pathway   : WARP3/projects/game_builder/tests/test_a_copy_is_fetched_with_its_licence.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/game_builder/{fetch_copy,cards}.py.
#  Description:
#    A game on a card gets an open copy fetched: only a repository with an
#    open licence is read, the file most the game is kept in found/, its
#    source (repository, licence, author, address) is kept beside it, and the
#    card shelf then turns it into a card made from the copy. A game not found
#    is noted and the next card gets the next turn. Nothing leaves the machine:
#    the network is a stand-in. Fails on the old code (fetch_copy.py did not exist).
#  User intention (Andrew, 2026-11-08 20:44): games "should be able to look for
#    new games that it wants to make, look for files they can find of those
#    games" (BUILD_LOG 1463).
# ============================================================================
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from projects.game_builder.cards import CardShelf, GameCard, cards_from_copies  # noqa: E402
from projects.game_builder.fetch_copy import Asker, FetchCopies, GameFile  # noqa: E402

GAME = "import pygame\n# Q*bert\nclass QBert:\n    pass\n"


class _Net:
    """Intention: GitHub as the test says it is; every address asked is kept."""

    def __init__(self, answers: dict) -> None:
        """Intention: {address part: answer}."""
        self.answers = answers
        self.asked = []

    def __call__(self, request):
        """Intention: the answer whose key is in the address asked."""
        url = request.full_url
        self.asked.append(url)
        for key, answer in self.answers.items():
            if key in url:
                text = answer if isinstance(answer, str) else json.dumps(answer)
                return io.BytesIO(text.encode("utf-8"))
        raise OSError(f"nothing at {url}")


SEARCH = {"items": [
    {"full_name": "a/closed", "license": None, "html_url": "https://github.com/a/closed", "owner": {"login": "a"}},
    {"full_name": "b/qbert", "license": {"spdx_id": "MIT"}, "html_url": "https://github.com/b/qbert",
     "owner": {"login": "b"}},
]}
LISTING = [
    {"type": "file", "name": "setup.py", "size": 900, "download_url": "https://raw/b/qbert/setup.py"},
    {"type": "file", "name": "train.py", "size": 1200, "download_url": "https://raw/b/qbert/train.py"},
    {"type": "file", "name": "qbert.py", "size": 400, "download_url": "https://raw/b/qbert/qbert.py"},
    {"type": "dir", "name": "assets", "size": 0, "download_url": None},
]


def test_only_an_open_licence_is_read_and_the_source_is_kept(tmp_path):
    state, found = tmp_path / "state", tmp_path / "found"
    CardShelf(state).put(GameCard(name="Q*bert", description="A 1982 arcade game."))
    net = _Net({"search/repositories": SEARCH, "repos/b/qbert/contents": LISTING, "raw/b/qbert/qbert.py": GAME,
                "raw/b/qbert/train.py": "import torch\n", "raw/b/qbert/setup.py": "from setuptools import setup\n"})
    said = FetchCopies(state, found, Asker(net)).one()
    assert said["looked"] == "Q*bert" and "MIT" in said["said"]
    assert not any("a/closed" in url for url in net.asked)  # a repository with no licence is never read
    # Intention (BUILD_LOG 2758): the copy's own text is kept unchanged, below the header saying why it is kept.
    assert (found / "q_bert.py").read_text(encoding="utf-8").endswith(GAME)
    note = json.loads((found / "sources" / "q_bert.json").read_text(encoding="utf-8"))
    assert note["licence"] == "MIT" and note["author"] == "b" and note["repo"] == "https://github.com/b/qbert"
    shelf = CardShelf(state)
    cards_from_copies(shelf, found)
    card = [c for c in shelf.all() if c.slug == "q_bert"][0]
    assert card.found_from == "copy" and "pygame" in card.source


def test_the_file_named_for_the_game_is_picked_over_a_bigger_one():
    assert GameFile.pick(LISTING, "Q*bert")["name"] == "qbert.py"
    assert GameFile.pick(LISTING, "Galaga")["name"] == "train.py"  # nothing named for it: the largest
    assert GameFile.pick([], "Galaga") is None


def test_a_game_not_found_is_noted_and_the_next_card_gets_the_turn(tmp_path):
    state, found = tmp_path / "state", tmp_path / "found"
    shelf = CardShelf(state)
    shelf.put(GameCard(name="Snake", description="d"))
    shelf.put(GameCard(name="Tetris", description="d"))
    net = _Net({"search/repositories": {"items": []}})
    fetch = FetchCopies(state, found, Asker(net))
    first = fetch.one()
    second = fetch.one()
    assert first["said"] == "no open copy found" and second["looked"] != first["looked"]
    assert json.loads((found / "sources" / f"{first['looked'].lower()}.json").read_text(encoding="utf-8"))["outcome"] == "not found"


def test_an_unreachable_search_is_noted_not_a_stop(tmp_path):
    state, found = tmp_path / "state", tmp_path / "found"
    CardShelf(state).put(GameCard(name="Snake", description="d"))
    said = FetchCopies(state, found, Asker(_Net({}))).one()
    assert said["said"].startswith("the search could not be read")


def test_a_training_script_is_passed_over_for_the_file_that_plays(tmp_path):
    state, found = tmp_path / "state", tmp_path / "found"
    CardShelf(state).put(GameCard(name="Snake", description="d"))
    listing = [{"type": "file", "name": "rl_train.py", "size": 2765, "download_url": "https://raw/c/s/rl_train.py"},
               {"type": "file", "name": "game.py", "size": 900, "download_url": "https://raw/c/s/game.py"}]
    search = {"items": [{"full_name": "c/s", "license": {"spdx_id": "MIT"}, "html_url": "h", "owner": {"login": "c"}}]}
    net = _Net({"search/repositories": search, "repos/c/s/contents": listing,
                "raw/c/s/rl_train.py": "import numpy\n", "raw/c/s/game.py": "import pygame\n"})
    said = FetchCopies(state, found, Asker(net)).one()
    assert said["said"].startswith("found game.py")

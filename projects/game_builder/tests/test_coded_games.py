# WARP2/projects/game_builder/tests/test_coded_games.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_builder/tests/test_coded_games.py
#  Used by   : pytest.
#  Uses      : projects/game_builder/{interface,cards,commission,library}.py.
#  Description:
#    A game found as a copy or a description becomes a card and then build
#    work with the interface in its intention; a coded game is played only
#    when it reads clean and passes the interface check.
#  User intention (Andrew, 2026-09-18):
#    "The game maker program should code up games it finds a copy of or a
#    description of and the player should learn to play them."
# ============================================================================
from __future__ import annotations

from projects.game_builder.cards import CardShelf, GameCard, cards_from_copies, cards_from_known, slug_of
from projects.game_builder.commission import Commission, artifact_of, intention_of
from projects.game_builder.interface import INTERFACE, check_game, source_problems
from projects.game_builder.library import Library

CORRIDOR = '''
class Game:
    def __init__(self, seed=0):
        self.x = 0
        self.t = 0
    def actions(self):
        return [] if self.done() else ["left", "right"]
    def step(self, action):
        self.x += 1 if action == "right" else -1
        self.t += 1
    def observe(self):
        return "".join("@" if i == self.x else "." for i in range(-3, 6))
    def done(self):
        return self.x >= 4 or self.x <= -2 or self.t >= 30
    def won(self):
        return self.x >= 4
    def score(self):
        return float(self.x)
'''


def test_a_game_that_keeps_the_shape_passes_and_one_that_does_not_is_named():
    """Intention: the check says what is wrong, in words."""
    assert source_problems(CORRIDOR) == []
    space = {}
    exec(CORRIDOR, space)
    assert check_game(space["Game"]) == []
    bad = "import socket\nclass Game:\n    def step(self, a):\n        print(a)\n"
    said = source_problems(bad)
    assert "imports socket" in said and "calls print()" in said
    assert any("missing" in line for line in said)


def test_found_copies_and_known_games_become_cards(tmp_path):
    """Intention: a copy replaces a description; each game has one card."""
    shelf = CardShelf(tmp_path / "state")
    known = cards_from_known(shelf)
    assert known and all(shelf.has(card.name) for card in known)
    found = tmp_path / "found"
    found.mkdir()
    (found / "Snake.py").write_text("# a snake game\nprint('snake')\n")
    made = cards_from_copies(shelf, found)
    assert [card.found_from for card in made] == ["copy"]
    snake = next(card for card in shelf.all() if card.slug == "snake")
    assert snake.found_from == "copy" and "snake game" in snake.source
    assert cards_from_copies(shelf, found) == []
    assert slug_of("Q*bert") == "q_bert"


class _Store:
    """Intention: just enough of the store for the commission to look."""

    def __init__(self):
        self.facts = {}

    def current(self, subject=None, attr=None):
        value = self.facts.get((subject, attr))
        return [{"value": value}] if value is not None else []


class _Projects:
    """Intention: records the areas it is asked to add."""

    def __init__(self):
        self.store, self.added = _Store(), []

    def add_area(self, project, area, intention, artifact=""):
        self.added.append((project, area, artifact))
        self.store.facts[(artifact, "user_intention")] = intention
        return {"area": area, "artifact": artifact}


def test_a_card_becomes_build_work_once_and_again_when_a_copy_is_found():
    """Intention: the game is coded by the loop's own build lane, from the best source there is."""
    projects = _Projects()
    card = GameCard(name="Snake", description="eat, grow, do not bite yourself")
    first = Commission(projects).ensure(card)
    assert first["made"] and first["artifact"] == artifact_of(card) == "projects/game_builder/games/snake.py"
    assert INTERFACE in intention_of(card)
    assert Commission(projects).ensure(card)["made"] is False
    copied = GameCard(name="Snake", description=card.description, source="SNAKE CODE", found_from="copy")
    assert Commission(projects).ensure(copied)["made"] is True
    assert "SNAKE CODE" in projects.store.facts[(artifact_of(card), "user_intention")]


def test_the_library_plays_only_games_that_pass(tmp_path):
    """Intention: a broken game is listed with why, and never handed to a player."""
    home = tmp_path / "projects" / "game_builder" / "games"
    home.mkdir(parents=True)
    (home / "corridor.py").write_text(CORRIDOR)
    (home / "broken.py").write_text("class Game:\n    pass\n")
    shelf = Library(tmp_path).shelf()
    assert shelf["corridor"]["problems"] == []
    assert shelf["broken"]["problems"]
    assert list(Library(tmp_path).playable()) == ["corridor"]

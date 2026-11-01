# WARP2/projects/game_builder/commission.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_builder/commission.py
#  Used by   : warp2/work/side/games.py (every card becomes build work).
#  Uses      : projects/game_builder/{cards,interface}.py; the Projects board
#              it is handed (warp2/store/projects.py `add_area`).
#  Description:
#    Turns a game card into build work: an area of the game_builder project
#    whose artifact is projects/game_builder/games/<slug>.py and whose
#    intention is the game, its copy when there is one, and the interface.
#    From there the loop's own build lane writes it — in parts, through the
#    gate, proven by its test — like any other piece of code.
#  User intention (Andrew, 2026-09-18):
#    "we need to make it actually able to code games." Chosen: as project
#    work, through the normal build and gate path.
# ============================================================================
from __future__ import annotations

from projects.game_builder.cards import GameCard
from projects.game_builder.interface import INTERFACE

PROJECT = "game_builder"

# Intention: how much of a found copy goes into the intention itself — the
# rest of the card stays on the shelf. The model's window is the limit.
COPY_IN_INTENTION = 3000


def artifact_of(card: GameCard) -> str:
    """Intention: where a card's game is written — one file per game."""
    return f"projects/{PROJECT}/games/{card.slug}.py"


def intention_of(card: GameCard) -> str:
    """Intention: what the game is, what it was found from, and the shape it must have."""
    lines = [f"Code the game {card.name} so a player can play it and learn it.",
             f"What it is: {card.description}"]
    if card.found_from == "copy" and card.source:
        lines += [f"A copy of the game was found ({card.url}). Keep its rules; rewrite it to the shape below:",
                  card.source[:COPY_IN_INTENTION]]
    lines += ["", INTERFACE]
    return "\n".join(lines)


class Commission:
    """Every card has its build work, once — again only when a copy replaces a description."""

    def __init__(self, projects) -> None:
        """Intention: the loop's own Projects board, so the work lands in the same store."""
        self.projects = projects

    def ensure(self, card: GameCard) -> dict:
        """The card's area, made if it is not there yet.

        Intention: a card that later gains a copy is commissioned again, so
        the game is rewritten from the copy rather than from a sentence.
        """
        where = artifact_of(card)
        store = self.projects.store
        stated = store.current(subject=where, attr="user_intention")
        wanted = intention_of(card)
        if stated and (card.found_from != "copy" or "A copy of the game was found" in str(stated[0].get("value"))):
            return {"card": card.name, "artifact": where, "made": False}
        made = self.projects.add_area(PROJECT, f"game {card.name}", wanted, artifact=where)
        return {"card": card.name, "artifact": made["artifact"], "made": True}

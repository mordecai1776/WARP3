# WARP2/projects/game_builder/cards.py
#
# ============================================================================
#  Pathway   : WARP2/projects/game_builder/cards.py
#  Used by   : projects/game_builder/commission.py, warp2/work/side/games.py,
#              warp2/run.py (`game find`).
#  Uses      : projects/game_builder/online_games.py (the known classics and
#              the online search), stdlib dataclasses, json, re, pathlib.
#  Description:
#    A game card: one game the warp has found and means to code — its name,
#    what it is, and, when a copy of it was found, the copy itself. Cards
#    come from copies dropped into projects/game_builder/found/, from the
#    classics the builder already knows, and from searching a name online.
#  User intention (Andrew, 2026-09-18):
#    "The game maker program should code up games it finds a copy of or a
#    description of."
# ============================================================================
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

# Intention: how much of a found copy goes onto its card — the copy is read
# by a small model, and what does not fit in its window is not read anyway.
# The whole file stays in found/ where it was put.
COPY_CHARS = 6000

# Intention: the kinds of file a copy of a game can come in.
COPY_SUFFIXES = (".py", ".txt", ".md", ".html", ".js", ".c", ".bas", ".lua")


def slug_of(name: str) -> str:
    """Intention: a game's name as a file name — "Q*bert" -> "q_bert"."""
    return re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_") or "game"


@dataclass
class GameCard:
    """One game to be coded, and what it was found from."""

    name: str
    description: str
    source: str = ""          # the copy's own text, when a copy was found
    url: str = ""
    found_from: str = "description"   # "copy" or "description"

    @property
    def slug(self) -> str:
        """Intention: the same file name wherever the card is used."""
        return slug_of(self.name)


class CardShelf:
    """Every card, one file each under state/games/cards/."""

    def __init__(self, state) -> None:
        """Intention: the shelf is data the warp keeps, not part of the tree."""
        self.home = Path(state) / "games" / "cards"

    def all(self) -> list:
        """Intention: every card on the shelf, by name."""
        if not self.home.is_dir():
            return []
        cards = []
        for path in sorted(self.home.glob("*.json")):
            try:
                cards.append(GameCard(**json.loads(path.read_text(encoding="utf-8"))))
            except (OSError, ValueError, TypeError):
                continue
        return cards

    def has(self, name: str) -> bool:
        """Intention: whether a game of this name already has a card."""
        return (self.home / f"{slug_of(name)}.json").is_file()

    def put(self, card: GameCard) -> GameCard:
        """Intention: a card written whole; a copy found later replaces a description."""
        self.home.mkdir(parents=True, exist_ok=True)
        (self.home / f"{card.slug}.json").write_text(json.dumps(asdict(card), indent=1), encoding="utf-8")
        return card


def cards_from_copies(shelf: CardShelf, found: Path) -> list:
    """A card for every copy of a game put in the found folder, not yet carded from it.

    Intention: a copy is the best thing to code from, so it replaces a card
    that only had a description. The file's name is the game's name.
    """
    made = []
    if not Path(found).is_dir():
        return made
    held = {card.slug: card for card in shelf.all()}
    for path in sorted(Path(found).iterdir()):
        if path.suffix.lower() not in COPY_SUFFIXES or not path.is_file():
            continue
        if path.stem.lower() in ("readme", "read_me", "license", "licence", "index"):
            continue
        name = path.stem.replace("_", " ").replace("-", " ").strip()
        was = held.get(slug_of(name))
        if was is not None and was.found_from == "copy":
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        made.append(shelf.put(GameCard(
            name=name, description=(was.description if was else f"The game in {path.name}."),
            source=text[:COPY_CHARS], url=str(path), found_from="copy")))
    return made


def cards_from_known(shelf: CardShelf) -> list:
    """Intention: a card for every classic the builder already describes, once."""
    from projects.game_builder.online_games import CURATED_CLASSIC_GAMES
    made = []
    for info in CURATED_CLASSIC_GAMES.values():
        if not shelf.has(info.title):
            made.append(shelf.put(GameCard(name=info.title, description=info.description,
                                           url=info.page_url)))
    return made


def card_from_search(shelf: CardShelf, query: str):
    """A card for a named game, from a description found online, or None.

    Intention: the search's own fall-back returns SOME known game when it
    finds nothing, which would put the wrong game on the card. A result is
    only taken when its title shares a word with what was asked for.
    """
    from projects.game_builder.online_games import OnlineGameSearcher
    info = OnlineGameSearcher().search_retro_game(query)
    if info is None:
        return None
    asked = set(re.findall(r"[a-z0-9]+", query.lower()))
    if not asked & set(re.findall(r"[a-z0-9]+", info.title.lower())):
        return None
    return shelf.put(GameCard(name=info.title, description=info.description, url=info.page_url))

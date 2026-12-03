# WARP3/projects/game_builder/game_choice.py
#
# ============================================================================
#  Pathway   : WARP3/projects/game_builder/game_choice.py
#  Used by   : warp2/work/side/games.py (new games asked for once every card
#              has had its look for a copy; one variant of a game that
#              measures above the rest a turn),
#              projects/game_builder/tests/test_games_are_read_measured_and_chosen.py.
#  Uses      : projects/game_builder/cards.py (CardShelf, GameCard, slug_of),
#              projects/game_builder/game_spec.py (PARTS); stdlib re.
#  Description:
#    WHICH GAMES IT WANTS TO MAKE NEXT. Three ways, all kept as cards so the
#    rest of the game maker (fetch a copy, read it, code it, measure it)
#    takes them the same as any other:
#      new games  - a model is shown every game on the shelf and asked for
#                   other games worth making, one name a line; each name not
#                   on the shelf becomes a card, said to be asked for;
#      novelty    - how new a game is: 1 - its largest overlap of spec words
#                   with any other game's spec (research: novelty measured by
#                   what a game is, not a model's taste - OMNI-EPIC, POET);
#      variants   - a game that measures above the mean of all measured games
#                   is given one changed rule by a model; the variant is a new
#                   card made from the same copy plus the changed rule, coded
#                   and measured like the rest; it stands beside its parent,
#                   and the measures say which was better.
#  User intention (Andrew, 2026-11-08 20:44): "It should be able to look for
#    new games that it wants to make ... and try to make those games either as
#    good as it is seen or better" (BUILD_LOG 1466; plan piece 6).
# ============================================================================
"""New games to make, how new each is, and changed-rule variants of the ones that measure well."""
from __future__ import annotations

import re

from projects.game_builder.cards import CardShelf, GameCard, slug_of
from projects.game_builder.game_spec import PARTS


def spec_words(spec: dict) -> set:
    """Intention: every word in a spec's parts - what the game is made of, as a set."""
    words = set()
    for part in PARTS:
        for item in spec.get(part) or []:
            words |= set(re.findall(r"[a-z]{3,}", str(item).lower()))
    return words


def novelty(spec: dict, others: list) -> float:
    """Intention: 1 - the largest share of words this spec shares with any other (Jaccard); 1 when there is no other."""
    mine = spec_words(spec)
    best = 0.0
    for other in others:
        theirs = spec_words(other)
        both = mine | theirs
        if both:
            best = max(best, len(mine & theirs) / len(both))
    return 1.0 - best


class NewGames:
    """A model asked for games worth making that are not on the shelf yet."""

    def __init__(self, ask) -> None:
        """Intention: `ask(prompt) -> text` - one model, asked once."""
        self.ask = ask

    def names(self, have: list) -> list:
        """Intention: the names the model gave, one a line, cleaned, not already on the shelf."""
        said = str(self.ask("These games have been made or are being made:\n" + "\n".join(sorted(have))
                            + "\n\nName other games worth making as small Python games a player can learn to "
                              "play: classic arcade, puzzle, board and grid games, and open-source games. One "
                              "name a line, nothing else.") or "")
        known = {slug_of(n) for n in have}
        out = []
        for line in said.splitlines():
            name = re.sub(r"^[\s\-\*\d\.\)]+", "", line).strip().strip('"').strip()
            if name and len(name.split()) <= len(name) and slug_of(name) not in known and name not in out \
                    and re.search(r"[A-Za-z]", name):
                out.append(name)
                known.add(slug_of(name))
        return out

    def carded(self, shelf: CardShelf) -> list:
        """Intention: a card for each new name, said to be asked for by the game maker."""
        have = [c.name for c in shelf.all()]
        return [shelf.put(GameCard(name=n, description=f"{n}: a game the game maker asked to make."))
                for n in self.names(have)]


class Variants:
    """One changed rule, asked of a model, for a game that measures well."""

    def __init__(self, ask) -> None:
        """Intention: `ask(prompt) -> text` - one model, asked once."""
        self.ask = ask

    @staticmethod
    def worth_varying(measures: dict, shelf: CardShelf) -> str:
        """The game to vary: measured above the mean of all measured games, with the fewest variants so far; "".

        Intention: cheap variants of what works (POET); the mean is the games' own, nothing set by hand.
        """
        if not measures:
            return ""
        mean = sum(measures.values()) / len(measures)
        names = [c.slug for c in shelf.all()]
        above = [s for s, m in measures.items() if m > mean and "_variant_" not in s]
        if not above:
            return ""
        return min(above, key=lambda s: (sum(1 for n in names if n.startswith(s + "_variant_")), -measures[s], s))

    def make(self, shelf: CardShelf, slug: str, spec: dict) -> GameCard | None:
        """Intention: a new card - the parent's copy plus one changed rule the model gave; None without a rule."""
        parent = next((c for c in shelf.all() if c.slug == slug), None)
        if parent is None:
            return None
        lines = [f"- {p}: " + "; ".join(spec.get(p) or []) for p in PARTS if spec.get(p)]
        said = str(self.ask(f"The game {parent.name}:\n" + "\n".join(lines)
                            + "\n\nChange ONE rule so the game asks more skill of the player or plays more "
                              "differently, and keep it a game that can be won. Answer with the changed rule only, "
                              "in one sentence.") or "").strip()
        rule = said.splitlines()[0].strip() if said else ""
        if not rule:
            return None
        count = sum(1 for c in shelf.all() if c.slug.startswith(slug + "_variant_")) + 1
        return shelf.put(GameCard(name=f"{parent.name} variant {count}",
                                  description=f"{parent.description}\nChanged rule: {rule}",
                                  source=parent.source, url=parent.url, found_from=parent.found_from))

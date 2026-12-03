# WARP3/projects/behemoth_eye/eye/concepts.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/concepts.py
#  Used by   : eye/concept_cycle.py, eye/eye.py, eye/keeping.py,
#              eye/growing.py (holders), eye/warp_eye.py.
#  Uses      : pairs/pop_pair.py, pairs/fronts.py, eye/space.py,
#              eye/concept_scale.py (a picture concept's scale and balance); torch;
#              (stdlib) dataclasses, itertools.
#  Description:
#    The concept side's pairs. Every one is two separate pop networks — one
#    taught what the concept is, one taught what it is not — reading a look's
#    place in the shared space together with the tags already on that place.
#    Its strength is -1..1: how much more it says "is" than "is not"; it
#    fires where that is above 0, its own undecided point.
#    Three kinds:
#      * concept   — a concept a person can tag and define;
#      * hidden    — a concept derived from the data, not yet found or put
#        into words; a person can name and define it once it is found;
#      * synthetic — the other way round: a token given with no concept for
#        it yet. A person's word (or a name given with a raw example) gets a
#        synthetic pair of its own name; when a person defines it, it becomes
#        a concept and keeps what it learned. Tag-tokens that come in with
#        data and that nothing owns are HELD by numbered synthetic pairs
#        ("synthetic 3"), the tokens given together held together, until
#        each converges into the concept it belongs to (synthetic/
#        converging.py) or the pair graduates (graduation.py).
#    A hidden pair found from overlapping firing keeps the `signature` it was
#    found by (bear = X of cat, Y of dog). A hidden pair keeps which tokens it
#    fires over (`near`), so what it is can be described in words.
#  User intention (Andrew, 2026-09-19):
#    "the hidden network pairs are derived from data to be concepts that have
#    not yet been found or expressed in tokens but arise form the data. The
#    concepts are also actual concepts. That can be tagged and defined by a
#    person." "Synthetic is for when a token is given without a concept for
#    it."
# ============================================================================
"""Concept and hidden pairs, and the book that holds them."""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

import torch

from ..pairs.fronts import VECTOR
from ..pairs.pop_pair import PopPair
from .space import SPACE_WIDTH

IS, IS_NOT = "is", "is not"

# Intention: what a concept pair reads — a look in the shared space, and the
# tags on that place, side by side.
CONCEPT_INPUT = 2 * SPACE_WIDTH

# Intention (2026-10-17, build log 319): one clock for every concept pair's
# use, so the pair used longest ago is the first to leave the card when it is
# full (keeping.py make_room). A count, not a time: only the order matters.
_USE = itertools.count(1)


@dataclass
class ConceptPair:
    """One concept: its pair, its kind, and what a person has said it is."""

    name: str
    kind: str
    pair: PopPair | None
    definition: str = ""
    defined_by: str = ""
    found_in: list = field(default_factory=list)
    pattern: tuple = ()
    signature: dict = field(default_factory=dict)
    holds: dict = field(default_factory=dict)
    near: dict = field(default_factory=dict)
    born: int = 0
    line: list = field(default_factory=list)
    lines: list = field(default_factory=list)
    # Intention (build log 243): a picture concept reads through the book's
    # running scale and counts its lessons so "is" and "is not" weigh the same
    # (eye/concept_scale.py); a pair without them reads and learns as before.
    scale: object = None
    balance: object = None
    _pair_loader: object = field(default=None, repr=False, compare=False)
    # Intention (build log 319): when this pair was last used, on _USE's clock.
    _used: int = field(default=0, repr=False, compare=False)

    def __getattribute__(self, name):
        # A restored concept keeps its small descriptive record in memory;
        # its neural pair is materialized only when a caller actually uses it.
        if name == "pair":
            pair = object.__getattribute__(self, "pair")
            loader = object.__getattribute__(self, "_pair_loader")
            if pair is None and loader is not None:
                pair = loader()
                object.__setattr__(self, "pair", pair)
                object.__setattr__(self, "_pair_loader", None)
            # Intention (build log 319): every use is marked, so a pair in use
            # now is the last one let go when the card is full.
            object.__setattr__(self, "_used", next(_USE))
            return pair
        return object.__getattribute__(self, name)

    def peek_pair(self):
        """Return the resident model, without causing a deferred load."""
        return object.__getattribute__(self, "pair")

    def add_line(self, name_or_coords, center=None, span=None, strength: float = 1.0) -> None:
        """Add a line connection for this pair so anything can help with anything in the master."""
        if center is not None and span is not None:
            self.line.append((str(name_or_coords), center, span, float(strength)))
        else:
            self.line.append(name_or_coords)

    def set_line(self, line: list) -> None:
        """Set line connections for this pair."""
        self.line = list(line)

    def seen(self, inputs: torch.Tensor) -> torch.Tensor:
        """Intention: what the pair reads, through its scale when it has one (as it is otherwise)."""
        return self.scale(inputs.float()) if self.scale is not None else inputs.float()

    def strength(self, inputs: torch.Tensor, aside: bool = True) -> torch.Tensor:
        """Intention: -1..1 for each input — how much more the pair says "is" than "is not". A look sets its reading aside for self-training; a read made only to measure (aside False) does not (pairs/pop_pair.py read)."""
        read = self.pair.read(self.seen(inputs), aside=aside)
        return torch.tensor([r[IS] - r[IS_NOT] for r in read])

    def learn_block(self, inputs: torch.Tensor, is_it: list, weights: list, scale: bool = True) -> dict:
        """A block of rows taught in one step, each row at its own weight.

        Intention (build log 250): the rows move the scale first and are read
        through it, as a lesson's are; the block brings its own weights (each
        piece's mistake, the two sides weighing the same — eye/concept_blocks.py),
        so the balance's counts are not applied again. Nothing is held back:
        the block is the measure.
        """
        # Intention (2026-10-04, review): `scale` False when the caller has
        # already moved the scale with these rows (a fitted block teaches the
        # same rows step after step; the shared scale was moved by them each
        # time — 9 pieces over 10 steps counted 90).
        if self.scale is not None and scale:
            self.scale.learn(inputs)
        return self.pair.learn(self.seen(inputs), [IS if bool(x) else IS_NOT for x in is_it],
                               weights=[float(w) for w in weights], holdable=[False] * len(is_it))

    def learn(self, inputs: torch.Tensor, is_it: list, rate: float = 1.0) -> dict:
        """Teach both networks: what this concept is, and (the inverse one) what it is not; `rate` is how many trains it stands for.

        Intention: with a scale, the rows taught move it first and are then
        read through it; with a balance, the lesson's rate is scaled so the
        two sides weigh the same in all (eye/concept_scale.py).
        """
        if self.scale is not None:
            self.scale.learn(inputs)
        if self.balance is not None and len(is_it):
            rate = self.balance.rate(bool(is_it[0]), rate)
        return self.pair.learn(self.seen(inputs), [IS if bool(x) else IS_NOT for x in is_it], rate=rate)


class ConceptBook:
    """Every concept and hidden pair, by name."""

    def __init__(self, device: str = "") -> None:
        """Intention: none at first; concepts are defined by people or found in the data.

        Intention (BUILD_LOG 1431): the concept pairs live where this machine measures them faster (small_device.py) -
        on this PC the processor, 3-4 times faster than the card for networks this small.
        """
        from .small_device import small_device
        self.device = small_device(device)
        self.pairs: dict = {}
        self.hidden_made = 0
        self.synthetic_made = 0
        # Intention (build log 243): the one running scale picture concepts
        # read through — every picture concept's lessons move it, so each is
        # measured against all the pictures taught (concept_scale.Scale).
        from .concept_scale import Scale
        self.picture_scale = Scale()

    def measured(self, name: str) -> ConceptPair:
        """The named pair, made a picture concept: it reads through the shared picture scale and keeps a balance.

        Intention (build log 243): a concept is only given these once, when a
        picture is first taught to it; a pair that has them keeps them.
        """
        from .concept_scale import Balance
        pair = self.pairs[name]
        if pair.scale is None:
            pair.scale = self.picture_scale
        if pair.balance is None:
            pair.balance = Balance()
        return pair

    def _made(self, name: str, kind: str) -> ConceptPair:
        """A new named part; its two networks wake only when this part is used."""
        if name in self.pairs:
            raise ValueError(f"there is already a pair for {name!r}")
        made = ConceptPair(name, kind, None)
        device = self.device

        def load():
            # Read the current name and kind: a deferred synthetic part may be
            # renamed or defined before its first real use.
            # Intention (Andrew, 2026-11-27 22:51; pairs/best_settings.py): a new concept pair is born with the
            # settings the lab has proven so far - read now, so the newest best is used. None proven: as before.
            from ..pairs.best_settings import born
            return PopPair(f"{made.kind}:{made.name}", [IS, IS_NOT], VECTOR,
                           device, width=CONCEPT_INPUT, settings=born())

        made._pair_loader = load
        self.pairs[name] = made
        return made

    def define(self, name: str, definition: str, by: str) -> ConceptPair:
        """A person names a concept and says what it is.

        Intention: if the name was already given as a token with no concept
        (a synthetic pair), that pair becomes the concept and keeps
        everything it learned; any other name already used is refused.
        """
        name = str(name)
        existing = self.pairs.get(name)
        if existing is not None and existing.kind == "synthetic":
            existing.kind = "concept"
            made = existing
        else:
            made = self._made(name, "concept")
        made.definition, made.defined_by = str(definition), str(by)
        return made

    def add_synthetic(self, token: str, given_by: str) -> ConceptPair:
        """Intention: a token was given with no concept for it — a pair is made to hold it until it is defined."""
        made = self._made(str(token), "synthetic")
        made.defined_by = str(given_by)
        return made

    def add_holder(self, tokens: list, given_by: str) -> ConceptPair:
        """Intention: tag-tokens nothing owns, given together, held together by one new numbered synthetic pair."""
        self.synthetic_made += 1
        name = f"synthetic {self.synthetic_made}"
        while name in self.pairs:
            self.synthetic_made += 1
            name = f"synthetic {self.synthetic_made}"
        made = self._made(name, "synthetic")
        made.defined_by = str(given_by)
        made.holds = {str(t): 0 for t in tokens}
        return made

    def holder_of(self, token: str):
        """Intention: the synthetic pair holding a tag-token, or None."""
        for pair in self.pairs.values():
            if pair.kind == "synthetic" and str(token) in pair.holds:
                return pair
        return None

    def rename(self, old: str, new: str, kind: str = "") -> ConceptPair:
        """Intention: the same pair (everything it learned kept) under a new name, and a new kind if one is given; a name already used is refused."""
        made = self.pairs.pop(str(old))
        if str(new) in self.pairs:
            self.pairs[str(old)] = made
            raise ValueError(f"there is already a pair for {new!r}")
        made.name = str(new)
        if kind:
            made.kind = str(kind)
        self.pairs[made.name] = made
        return made

    def add_hidden(self, found_in: list, pattern: tuple = ()) -> ConceptPair:
        """Intention: a concept that arose from the data, with no name yet — it gets a number (and its count pattern, if it came from one)."""
        self.hidden_made += 1
        made = self._made(f"hidden {self.hidden_made}", "hidden")
        made.found_in, made.pattern = list(found_in), tuple(pattern)
        return made

    def name_hidden(self, hidden: str, name: str, definition: str, by: str) -> ConceptPair:
        """A person names a hidden concept once it is found.

        Intention: it stays the same pair (everything it learned is kept) and
        stays a hidden-kind concept — found in the data — now with a name
        and a definition.
        """
        made = self.rename(hidden, name)
        made.definition, made.defined_by = str(definition), str(by)
        return made

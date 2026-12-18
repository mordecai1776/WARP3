# WARP3/projects/behemoth_eye/eye/eye.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/eye.py
#  Used by   : eye/__init__.py, eye/keeping.py, eye/warp_eye.py,
#              eye/producer.py, eye/growing.py, training/stages.py,
#              growth/measure.py; eye/tests.
#  Uses      : eye/tree_bottom.py (is_bottom, BUILD_LOG 2938); eye/few_fired.py (fired_and_surely_not, BUILD_LOG 2922); eye/fed.py (through the concept cycle, BUILD_LOG 2924); eye/tree_explore.py (Explorer) and eye/tree_trials.py (Trials), BUILD_LOG 2925; eye/fired_together.py (together, state_after, BUILD_LOG 2926); eye/chain_turns.py (ChainTurns, chain_below, BUILD_LOG 2927); eye/chain_places.py (chain_places, BUILD_LOG 2932); eye/tree_tally.py (TreeTally, BUILD_LOG 2929); heads (Heads, Taken, Origin), eye/adapters.py,
#              eye/phase_clock.py (PhaseClock, phases_at_exit - training phases snapshotted before fallback, BUILD_LOG 2625/2628),
#              eye/concepts.py, eye/activation.py, eye/prime_space.py,
#              eye/space_pair.py, eye/actions.py, eye/dependencies.py,
#              eye/hidden_finder.py, eye/count_finder.py, eye/needs.py,
#              eye/tags.py, eye/concept_cycle.py, eye/action_cycle.py, eye/master_order.py (BUILD_LOG 2279),
#              eye/space.py, eye/keeping.py, eye/growing.py,
#              eye/producer.py, growth/cycle.py, growth/meta.py,
#              ladder/looks.py, synthetic/ (made data, converging),
#              continual.py, graduation.py, tensegrity/, pairs/targets.py,
#              relations/ (RelationBook), hierarchy/ (Hierarchy);
#              eye/held_once.py (HeldOnce - a repeated held piece read once, BUILD_LOG 2696);
#              eye/concept_web_parts.py (WebParts: the concept web); eye/sides_read_once.py (made_once, BUILD_LOG 2623);
#              numpy, torch; (stdlib) collections, dataclasses.
#  Description:
#    The Eye, whole:
#      heads -> adapters -> continual activation (concept, hidden and
#      synthetic pairs tag the smaller parts in repeating cycles, into the
#      competitive prime space) -> master pair -> action system (the same
#      loop, with actions).
#    Every network in it is a pair of pop networks. Tags are its tokens:
#    tags, text and code come in as one web, seen as a link grid (the "web"
#    head), with each token's name put on its own place before anything
#    looks (`token_layer`), so every reading, teaching and cascade sees
#    them. Hidden concepts arise from what nothing explained,
#    from recurring count patterns, and from overlapping firing of known
#    concepts (a signature, bear = X of cat, Y of dog). A person's token
#    given with no concept becomes a synthetic pair of its name; tag-tokens
#    no concept owns are held by numbered synthetic pairs, given-together
#    tokens together; each is trained from its tokens (`train_held`), and
#    each token merges into the concept it converges into (growing.py). Hidden and synthetic pairs graduate when sources agree on
#    a name (`propose_name`). Every piece is its own instance (`see`), as
#    the WARP's pieces are; continual input — for things like chat — goes
#    in stages, grouped by the thing they are about, each settling its own
#    conclusion (`stream`). Small sets are trained by tensegrity from a map
#    of what each training does to the whole (tensegrity/field_map.py).
#    Its own actions come back as "previous actions".
#    Every cascade writes how its pairs answered together into the
#    relations (relations/: synonym, opposite, broader, load order, weighted
#    mixes — what the Eye HAS), compared first with what was THERE (the
#    look's `gap`); the hierarchy arises from them (hierarchy/): groups cut
#    by kind, then by side (opposites apart), each proven group given a
#    hidden pair of its own, every token and tag placed in it, all grown by
#    need (need_rule.py). A part read alone brings its group; a part
#    trained alone reaffirms the relations at its competence (`reaffirm`).
#    It grows through the creation cycle (growing.py, growth/), notices
#    actions it needs (needs.py), produces output with action pairs
#    (producer.py), is trained in stages (training/) and on small sets by
#    tensegrity training with synthetic data (train_set, learn_raw), saves
#    and loads whole (keeping.py), and is the WARP's one Eye (warp_eye.py).
#    What is still open is in eye/NOTES.md.
#    2026-11-22: train_held also retrains, first, any pair the master used that
#    holds a kept token piece (used_by_master, set by warp_eye.py), and pays it.
#  User intention (Andrew, 2026-09-19):
#    "After the adapters it should go to the continual activation system
#    that will tag all the smaller parts in repeating cycles along with the
#    competitive prime space that will then send the data with the added
#    parts to the master pair then that will be mirrored by the action
#    system that will do things." "Then lets get it all built". "tags are
#    tokens" — "ok now need to build all of this in".
# ============================================================================
"""The Eye: heads, adapters, activation, prime space, master, actions."""
from __future__ import annotations

from .phase_clock import phases_at_exit

from contextlib import contextmanager

import logging
import time
from collections import deque
from dataclasses import dataclass, field

import numpy as np
import torch

from .action_cycle import ActionCycle
from .actions import ActionBook
from .master_order import MasterOrder
from .activation import REST, ActivationLayer, ActivationNodes, NodeStore
from .few_fired import fired_and_surely_not
from .tree_tally import TreeTally
from .chain_places import chain_places
from .chain_turns import ChainTurns, chain_below
from .fired_together import state_after, together
from .tree_explore import Explorer
from .tree_trials import Trials
from .adapters import Adapters
from .concept_cycle import KNOWN_KINDS, ConceptCycle, first_looks, sides_of
from .concepts import IS, IS_NOT, ConceptBook
from .continual import Continual
from .count_finder import CountFinder
from .dependencies import Dependencies
from .first_read import FirstRead
from .growth.cycle import CreationCycle
from .growth.meta import MetaPairs
from .graduation import Graduation
from .heads import Heads, Origin, Taken, lines, neighbourhood, placed
from .hidden_finder import HiddenFinder
from .hierarchy import Hierarchy
from .ladder.looks import Look, children
from .needs import Needs
from .prerequisites import PrerequisiteBook
from .prime_space import PrimeSpace
from .relations import RelationBook
from .relations.link import Link
from .concept_web_parts import WebParts
from .master_carry import MasterCarry
from .space import SPACE_WIDTH, identity, names_vector
from .space_pair import SpacePair
from .synthetic.converging import Convergence
from .tags import TagLayer
from .tasks import Tasks
from .token_concepts import TokenConcepts
from .tree_bottom import is_bottom

# Intention: the prime space's slots when nobody says otherwise. It is fixed
# for the life of an Eye (the recorded rule), and chosen when one is made.
DEFAULT_SLOTS = 16

# Intention: every fifth piece taught that may be held back is held back —
# the same rule each pair follows for its own examples. A person's word is
# never held back.
HOLD_EVERY = 5

# Intention: how many held-back pieces are kept per concept; the oldest go
# first, so the measure is always of recent pieces and never grows without end.
HELD_PIECES = 32

# Intention: `outside` — how much of every other model's "is not" is put on
# the places it answered, for the models after it to read (the outside stack,
# concept_cycle.py). It starts at nothing and is moved only by its meta pair,
# through the creation cycle, so it is only kept if the Eye does at least as
# well with it (Andrew, 2026-09-26: "any model should during their activation
# in the master be able to use data from any other to do its job and that
# gets added to its outside stack").
SETTINGS = {"fire_point": 0.0, "activation_point": 1.0, "outside": 0.0, "node_tags": 1.0,
            "small_frozen": 0.0,
            # Intention (Andrew, 2026-10-28: "rerunning if needed ... guard this by the temperature mechanism";
            # BUILD_LOG 891): a cycle's re-run cut (eye/loops.py); there is no most (2026-11-06).
            "rerun_cut": 0.02}

# Intention: settings only a person changes (Eye.freeze_small) — no meta pair for them.
PERSON_SETTINGS = ("small_frozen",)

# Intention: how many of each kind of made data (variations, void, near
# misses) one raw example brings when a concept is learned from it. It is the
# size of the small set tensegrity training measures; a caller can ask for
# more.
RAW_MADE = 3


def _holds(look, shape, center) -> bool:
    """Intention: whether a look's span takes in a place."""
    return all(abs(c - lc) <= sp / 2.0 for c, lc, sp in zip(center, look.center, look.span(shape)))


def _not_members(rows: torch.Tensor, members: torch.Tensor) -> list:
    """Which rows are none of `members` exactly — as `not any(torch.equal(r, m) for m in members)`, read in blocks.

    Intention (2026-10-31, Remy for Andrew): the one-pair-at-a-time comparison was rows x members Python calls; on a
    big cascade (a million unexplained places) it ran for hours after the look's clock had ended. Same answer, a
    block of rows against every member at once, each block no bigger than the rows themselves.
    """
    if rows.numel() == 0 or members.numel() == 0:
        return [True] * int(rows.shape[0])
    members = members.to(rows.device)
    if members.dtype != rows.dtype:
        rows_c, members_c = rows.float(), members.float()
    else:
        rows_c, members_c = rows, members
    rows_c = rows_c.reshape(rows_c.shape[0], -1)
    members_c = members_c.reshape(members_c.shape[0], -1)
    if rows_c.shape[1] != members_c.shape[1]:
        return [True] * int(rows.shape[0])
    keep = []
    block = max(1, int(rows_c.shape[0]) // max(int(members_c.shape[0]), 1))
    for start in range(0, int(rows_c.shape[0]), block):
        part = rows_c[start:start + block]
        same = (part.unsqueeze(1) == members_c.unsqueeze(0)).all(dim=2).any(dim=1)
        keep.extend((~same).tolist())
    return keep


@dataclass
class Seen:
    """What the Eye did with one piece of data.

    Intention: everything a person, the WARP or a later training step
    needs to know about one look at one piece. `stage` and `thing` are set
    when it came in as continual input (`stream`). `gap` is how far what was
    there in this look was from what the Eye has (relations/book.py): 0,
    nothing new; 1, all new — what the piece is worth to training.
    """

    piece: str
    tags: list
    cycles: list
    looks: int
    made: list
    master: torch.Tensor
    actions: list
    action_cycles: list
    concept_units: list
    action_units: list
    concentration: float
    action_concentration: float
    overlap: list = field(default_factory=list)
    first_state: object = field(default=None, repr=False)
    master_input: object = field(default=None, repr=False)
    stage: object = None
    thing: object = None
    gap: float = 0.0
    refeeds: int = 0
    stop_reason: str = ""
    action_stop_reason: str = ""
    # Intention (muse-464): per sub-concept, did its firing move the pairs that read it (eye/signal_carried.py).
    carried: dict = field(default_factory=dict)
    # Intention (BUILD_LOG 891): each side's passes (the first cascade, then its re-runs) and what the re-runs did.
    passes: dict = field(default_factory=dict)
    # Intention (BUILD_LOG 2253): the concepts woken on the action side, after the master (each pair usable on both sides).
    concepts_used: list = field(default_factory=list)
    # Intention (BUILD_LOG 2279): the members of the action side in the order they went (the master's order).
    action_order: list = field(default_factory=list)
    # Intention (Andrew, 2026-12-09): what MasterCarry carried to the master for this look, so teach_master can learn it.
    carry_candidates: list = field(default_factory=list, repr=False)
    carry_weights: dict = field(default_factory=dict)
    master_settled: object = field(default=None, repr=False)
    master_base_pooled: object = field(default=None, repr=False)
    # Intention (BUILD_LOG 3041; Muse 3938): the kind of piece this look was of (its modality as the Eye saw it,
    # after its head) - so the Eye's action answers can be counted per kind (eye/actions_by_kind.py).
    kind: str = ""


def looks_seen(layer, looks: list, shape_of, device) -> torch.Tensor:
    """What every look sees of a layer's tags, one row per look, in the order of `looks`.

    Intention (BUILD_LOG 1464, 2026-11-09): the looks are read TOGETHER (TagLayer.seen_by_many: one numpy pass
    over every look and tag, the one-look read's numbers number for number, BUILD_LOG 944). Before, every place
    here read one look at a time (seen_by), a Python loop over every tag per look; py-spy on the live runner
    (try_eye_on_tasks at 4.5x its usual, 70+ min) found it in that loop under _company_in, which reads the looks
    again after every fire. A layer without the batch read (a stand-in) is read one look at a time, as before.
    """
    many = getattr(layer, "seen_by_many", None)
    if many is None:
        readings = [layer.seen_by(look, shape_of(look)) for look in looks]
    else:
        readings = many(looks, {look.side: shape_of(look) for look in looks})
    return torch.stack([vector.to(device) for vector, _ in readings])


class Eye:
    """The main unit."""

    def __init__(self, slots: int = DEFAULT_SLOTS, device: str = "", _restoring: bool = False) -> None:
        """Intention: every part made empty; concepts and actions arrive by definition, data and need."""
        self.device = str(device)
        self.heads = Heads()
        self.adapters = Adapters(device)
        self.concepts = ConceptBook(device)
        self.actions = ActionBook(device)
        state_width = 2 * SPACE_WIDTH + int(slots) * SPACE_WIDTH
        # Intention (BUILD_LOG 2253; Andrew 2026-11-25 18:27): each pair activated by its own detached node, one store
        # of them for both sides of the master. (BUILD_LOG 2279; Andrew 2026-11-26 15:05): a concept has its node
        # before the master only - on the action side the master's order places it; the actions and the action
        # side's hidden and synthetic networks have their own nodes there.
        self.activation_nodes = NodeStore(state_width, device)
        self.concept_activation = ActivationNodes("concepts", state_width, device, self.activation_nodes)
        self.action_activation = ActivationNodes("actions", state_width, device, self.activation_nodes)
        self.master_order = MasterOrder()
        self.prime = PrimeSpace(slots)
        self.action_prime = self.prime
        self.master = None if _restoring else SpacePair("master", int(slots) * SPACE_WIDTH + SPACE_WIDTH, device)
        self.master_carry = None if _restoring else MasterCarry(device)
        self.concept_dependencies = Dependencies()
        self.action_dependencies = Dependencies()
        # Intention: WHAT THE EYE HAS — every relation between every two of
        # its names (synonym, opposite, broader, load order, weighted mixes),
        # and the hierarchy that arises from them, for both sides
        # (eye/relations/, eye/hierarchy/; Andrew 2026-09-25).
        self.concept_relations = RelationBook(device)
        self.action_relations = RelationBook(device)
        self.concept_hierarchy = Hierarchy("concepts")
        # Intention (Andrew, 2026-11-05, "number 2"): the named links from a concept to the concepts it is made
        # of (eye/prerequisites.py), read as its company first.
        self.prerequisites = PrerequisiteBook()
        self.action_hierarchy = Hierarchy("actions")
        # Intention: how alike the activation layer's answer and each small
        # model's own answer are, name by name (relations/link.py).
        self.concept_link = Link()
        self.action_link = Link()
        self.token_concepts = TokenConcepts()
        # Intention (Andrew, 2026-10-27: "it should all use concept pairs for all of these and these should act as the
        # picture head"; BUILD_LOG 816): the picture head — each thing done to a picture one of its concept pairs, with
        # its reading and true-picture pairs and an activation layer (picture_head/); kept beside the Eye by
        # warp_eye.py.
        from .picture_head import PictureHead
        self.picture_head = PictureHead(device)
        # Intention: the smaller ones — each task's concept thing and action
        # thing (tasks.py).
        self.tasks = Tasks(device)
        # Intention: WHO IS TOLD WHAT THE EYE IS USING NOW — the WARP's Eye
        # writes it where the window's Eye tab reads it (warp_eye.py); nothing
        # when no one listens. Not saved: it is the moment, not what it knows.
        self.watch = None
        self.finder = HiddenFinder()
        self.overlaps = HiddenFinder(key_width=SPACE_WIDTH)
        # Intention (Andrew 2026-12-13 13:51: "trees that funnel into bigger concepts"; BUILD_LOG 2926): the same
        # finder, watching the looks two or more concepts FIRED on - what comes back becomes a concept above them.
        self.joined = HiddenFinder(key_width=SPACE_WIDTH)
        # Intention (BUILD_LOG 2799; Muse 3351): each hidden pair's birth rows, kept so it can be taught again.
        from .hidden_birth import HiddenBirth
        self.hidden_birth = HiddenBirth()
        # Intention (BUILD_LOG 2801; Muse 3355): each synthetic pair's birth rows and who gave its token.
        self.synthetic_birth = HiddenBirth()
        # Intention (BUILD_LOG 2813; Muse 3375): a pair with no birth rows keeps its own looks when the master uses it.
        from .use_looks import UseLooks
        self.use_looks = UseLooks()
        self.convergence = Convergence()
        self.token_pieces: dict = {}
        # Intention: what each concept pair was when it was last written
        # (keeping.py), so only pairs that have learned are written again.
        self.written: dict = {}
        self.untrained: set = set()
        # Intention (Andrew, muse-468: "when the master uses the subnetwork, of any kind it should retrain that
        # network"; 2026-11-22): the WARP's record of what the master used (warp_eye.py sets it; None alone). A held
        # pair the master used is retrained from its own tokens by `train_held`, and its debt paid there.
        self.used_by_master = None
        # Intention: what each synthetic holder's training has bought —
        # its gain a second (pace.py) and what each amount of made data has
        # bought (made.py), so the next round spends its time where the
        # learning is (#121). Kept with the Eye.
        self.paces: dict = {}
        self.graduation = Graduation()
        self.continual = Continual()
        self.counts = CountFinder()
        self.needs = Needs()
        self.growth = CreationCycle()
        # Intention: a meta pair for every setting that is a dial; whether the
        # small networks are held still is a person's decision (freeze_small),
        # never moved by a meta pair.
        self.meta = MetaPairs([] if _restoring else [s for s in SETTINGS if s not in PERSON_SETTINGS], device)
        self.settings = dict(SETTINGS)
        self.stats: dict = {}
        self.together: dict = {}
        self.aliases: dict = {}
        # Intention (Andrew, 2026-12-09): equivalence links between different real concepts that are the same concept,
        # and measured non-merge relation links (broader/narrower, opposites, and homonym sub-senses).
        self.same_concepts: dict = {}
        # Intention (Andrew 2026-12-13 16:17-16:20; BUILD_LOG 2925): the links on trial that the trees grow by
        # (eye/tree_trials.py), kept with the Eye.
        self.tree_trials = Trials()
        # Intention (Andrew 2026-12-13 18:36: "train with and without in the same measure"; BUILD_LOG 2927): each
        # concept's lessons with its chain held and with it free (eye/chain_turns.py), kept with the Eye.
        self.chain_turns = ChainTurns()
        # Intention (BUILD_LOG 2929): running counts of what the trees, exploring and the making of bigger concepts
        # did (eye/tree_tally.py) - kept with the Eye and written beside it, so the live Eye can be read.
        self.tree_tally = TreeTally()
        self.concept_links: dict = {"broader": {}, "opposite": {}, "senses": {}}
        self.held: dict = {}
        # Intention (BUILD_LOG 2676): held pieces that left a full held set, kept until the save writes them down.
        self.retired_held: dict = {}
        self.taught: dict = {}
        self.history: list = []
        self.knowledge: dict = {}
        self.pieces = 0
        self.rewired()

    def rewired(self) -> None:
        """Intention: the two loops run the Eye's parts as they now are (at making, and after loading)."""
        self.concept_cycle = ConceptCycle(self.adapters, self.concepts, self.concept_activation,
                                          self.prime, self.concept_dependencies, self.settings)
        # Intention (BUILD_LOG 2924): the trees that decide who may be asked read what is made of what, too - the
        # book as it is when asked (a loaded Eye is given its book after this).
        self.concept_cycle.fed.prerequisites = lambda: getattr(self, "prerequisites", None)
        # Intention (BUILD_LOG 2925): the explorer reads a few concepts outside their trees each cycle
        # (eye/tree_explore.py) - from the Eye's trials as they are now, and from who ran together before (the
        # models' own answers in the relations, read when asked: a loaded Eye is given its relations after this).
        self.concept_cycle.explorer = Explorer(self.concept_cycle.fed, self.tree_trials, self.concept_dependencies,
                                               lambda name: self.concept_relations.own.company(name))
        # Intention (BUILD_LOG 1001): the turn this Eye is working inside, when it is inside one (turn_clock.py) —
        # None outside a turn. Set by `within`; the cascade reads it.
        self.clock = None
        self.action_cycle = ActionCycle(self.actions, self.action_activation,
                                        self.action_prime, self.action_dependencies, self.settings,
                                        concepts=self.concepts, master_order=self.master_order,
                                        on_gap=self._action_gap)

    def save(self, path) -> None:
        """Intention: the whole Eye to one file (keeping.py); action effects are given back by `need_action`."""
        from .keeping import save
        save(self, path)

    @classmethod
    def load(cls, path, device: str = "") -> "Eye":
        """Intention: a whole Eye back from one file, exactly as it was saved."""
        from .keeping import load
        return load(path, device)

    # -- what people say -------------------------------------------------------

    def named(self, name: str) -> str:
        """Intention: a name as the Eye holds it now — a merged pair's old name leads to the pair that took it in.

        Intention (Andrew, 2026-11-01, eye/token_fold.py): a token written
        another way ("Data" for "data") is a second token for the same
        concept, so a name with no pair of its own leads to the pair whose
        name it folds to. A name that has its own pair is never moved.
        """
        name = str(name)
        while name in self.aliases:
            name = self.aliases[name]
        pairs = self.concepts.pairs
        if name in pairs:
            return name
        indexes = self.__dict__.get("_fold_index")
        if indexes is None:
            from .token_fold import FoldIndex
            indexes = self.__dict__["_fold_index"] = (FoldIndex(), FoldIndex())
        same = indexes[0].find(pairs, name)
        if same is None and self.aliases:
            # Intention: a merged token written another way ("Kitty" for the
            # merged "kitty") leads where that token leads.
            token = indexes[1].find(self.aliases, name)
            if token is not None:
                while token in self.aliases:
                    token = self.aliases[token]
                same = token if token in pairs else None
        return same if same is not None else name

    def same_as(self, name: str) -> set:
        """All concept names known to be the same concept as `name` (aliases resolved + non-destructive real-concept links)."""
        canonical = self.named(name)
        linked = set(self.same_concepts.get(canonical, ()))
        linked.add(canonical)
        return linked

    def define(self, name: str, definition: str, by: str):
        """Intention: a person defines a concept (or a synthetic one becomes a concept); it can be activated, tagged and taught."""
        made = self.concepts.define(name, definition, by)
        self.concept_activation.join(made.name)
        self._let_go_token(made.name)
        return made

    def _let_go_token(self, token: str) -> None:
        """Intention: a token that now has a concept of its own is no longer held by a synthetic pair or watched for converging."""
        holder = self.concepts.holder_of(token)
        if holder is not None:
            holder.holds.pop(str(token), None)
        self.convergence.forget(token)
        self.token_pieces.pop(str(token), None)

    def propose_name(self, candidate: str, name: str, source: str, definition: str = ""):
        """A research result or a model's answer names a hidden or synthetic pair.

        Intention: graduation by agreement (graduation.py) — once more than
        half of the sources that answered agree on a name (at least two of
        them), the pair graduates: a hidden pair is named; a synthetic pair
        becomes a concept of that name, and every token it held now leads to
        it. A name that is already another pair's is a merge into that pair,
        tried through the creation cycle. The receipt of what happened, or
        None while there is no agreement yet.
        """
        candidate = self.named(candidate)
        pair = self.concepts.pairs.get(candidate)
        if pair is None or pair.kind not in ("hidden", "synthetic"):
            raise ValueError(f"{candidate!r} is not a hidden or synthetic pair")
        won = self.graduation.vote(candidate, name, source, definition)
        if won is None:
            return None
        name, definition, sources = won
        by = "agreement of " + ", ".join(sources)
        self.graduation.done(candidate)
        held = list(pair.holds)
        if name in self.concepts.pairs and name != candidate:
            from .growth.retire import merge

            # Intention: the graduation as one trial change: merge the candidate into the named concept and point its tokens there, so the trial can take it back.
            def change(a=candidate, b=name, tokens=held):
                merge(self, a, b)
                for token in tokens:
                    self.aliases[token] = b
            return self.growth.trial(self, "graduate", candidate, f"{by}: it is {name}", change,
                                     touched=[candidate, name])
        if pair.kind == "hidden":
            self.name_hidden(candidate, name, definition, by)
        else:
            made = self.concepts.rename(candidate, name, kind="concept")
            made.definition, made.defined_by, made.holds = definition, by, {}
            self.concept_activation.rename(candidate, name)
            self._renamed(candidate, name)
            self.stats[name] = self.stats.pop(candidate, {"activated": 0, "fired": 0})
            for token in held:
                if token != name:
                    self.aliases[token] = name
                self.convergence.forget(token)
        return self.growth.record("graduate", name, f"{candidate} named by {by}")

    def name_hidden(self, hidden: str, name: str, definition: str, by: str):
        """Intention: a person names and defines a hidden concept the Eye found."""
        made = self.concepts.name_hidden(hidden, name, definition, by)
        self.concept_activation.rename(hidden, made.name)
        self._renamed(hidden, made.name)
        self.stats[made.name] = self.stats.pop(hidden, {"activated": 0, "fired": 0})
        return made

    def _renamed(self, old: str, new: str) -> None:
        """Intention: a pair that graduates keeps its relations and its place in the hierarchy under its new name."""
        self.concept_relations.rename(old, new)
        self.concept_hierarchy.rename(old, new)
        self.concept_link.rename(old, new)
        self.hidden_birth.rename(old, new)  # Intention (BUILD_LOG 2799): its birth rows go with it.
        self.synthetic_birth.rename(old, new)  # Intention (BUILD_LOG 2801): so do a synthetic pair's.
        if getattr(self, "use_looks", None) is not None:  # Intention (BUILD_LOG 2813): and its looks kept at use.
            self.use_looks.rename(old, new)
        if self.used_by_master is not None:  # Intention (BUILD_LOG 2806): and its use and owed retrain.
            self.used_by_master.rename(old, new)
        # Intention (BUILD_LOG 2952; Andrew 2026-12-13: "they should form trees that funnel into bigger concepts"): and
        # ITS TREE - what feeds it and what it feeds (eye/dependencies.py), the least of its tree it has fired with
        # (eye/tree_wake.py) and its place in the learned order (eye/loops.py). The trees wake the concepts (2950),
        # so a concept that lost its tree at its naming was one nothing fed.
        if getattr(self, "concept_dependencies", None) is not None:
            self.concept_dependencies.rename(old, new)
            self.concept_cycle.wake.renamed(old, new)
            self.concept_cycle.order.rename(old, new)

    def need_action(self, name: str, choices: list, effect=None):
        """Intention: an action pair for a need, made the first time; the action side can then activate it. A hidden
        or synthetic network of that name becomes the action (BUILD_LOG 2279) and keeps its node and its place."""
        action, made = self.actions.need(name, choices, effect)
        if made:
            self.action_activation.join(action.name)
        return action

    def synthetic_action(self, name: str, by: str):
        """Intention (BUILD_LOG 2279; Andrew 2026-11-26 15:08-15:09): a step of the action side that is named but
        has no network of its own yet - it gets one that only works inside the Eye (no effect), its own activation
        node, and its place, so the master's order can hold it before it is defined (`need_action` defines it)."""
        action, made = self.actions.synthetic(name)
        if made:
            self.action_activation.join(action.name)
            self.growth.record("action", action.name, f"synthetic, named by {by}")
        return action

    def name_hidden_action(self, hidden: str, name: str, by: str):
        """Intention: a person names a hidden network the Eye made on the action side; it keeps what it learned,
        its node and its place."""
        action = self.actions.rename(hidden, name)
        self.action_activation.rename(hidden, action.name)
        # Intention (BUILD_LOG 2952): and what it fired on top of, and its place in the learned order.
        self.action_dependencies.rename(hidden, action.name)
        self.action_cycle.order.rename(hidden, action.name)
        self.growth.record("action", action.name, f"hidden action {hidden!r} named by {by}")
        return action

    def _action_gap(self, place, inputs, state) -> None:
        """Intention (BUILD_LOG 2279): the master's order kept pointing at a place where no member is - a hidden
        network is made there, with its own activation node, taught that this is where it goes. It has no effect
        outside the Eye; it writes at its place for the members after it."""
        action = self.actions.hidden(place)
        self.action_activation.join(action.name)
        action.learn(inputs.reshape(1, -1), ["is"])
        self.action_activation.settle(state.reshape(1, -1), action.name)
        self.growth.record("action", action.name, "made at a gap in the master's order")

    def teach_order(self, master: torch.Tensor, names: list) -> int:
        """Intention (BUILD_LOG 2279): the master's order taught one order that worked - the members of the action
        side (actions, concepts, hidden and synthetic networks) in the order they go after this master answer, and
        then rest. Gives how many places were taught."""
        def place_of(name: str) -> torch.Tensor:
            """Intention: a member's place - an action-side network's own, or the place a concept's name gives."""
            action = self.actions.pairs.get(name)
            return action.where() if action is not None else identity(name)
        known = [str(n) for n in names if str(n) in self.actions.pairs or str(n) in self.concepts.pairs]
        return self.master_order.teach(master, known, place_of) if known else 0

    # -- seeing ----------------------------------------------------------------

    def previous_actions(self):
        """The actions the Eye has taken, as a piece of the "previous actions" modality.

        Intention: its own actions come back to it as data, one step per time
        step, with the Eye itself as their origin — the start of training on
        conversations. None before it has done anything.
        """
        if not self.history:
            return None
        reader = self.heads.readers["previous actions"]
        data, meta = reader.read(self.history, origin=Origin(maker="the Eye itself", how="generated"))
        return self.heads.take("previous actions", data, meta)

    def forget_previous_actions(self) -> None:
        """Intention: a new conversation starts with no previous actions, so old ones never crowd new ones."""
        self.history = []

    @contextmanager
    def within(self, seconds: float | None):
        """The turn everything done inside this block belongs to.

        Intention (BUILD_LOG 1001): a turn is given its seconds by the warp; every look and every training inside
        reads the one clock (turn_clock.TurnClock) and stops at the turn's end where it can stop cleanly, keeping
        what it did. A turn inside a turn keeps the sooner end. Outside a turn (None) nothing is limited, as before.
        """
        from .turn_clock import TurnClock
        before = self.clock
        self.clock = TurnClock(seconds).sooner(before)
        self.concept_cycle.clock = self.clock
        try:
            yield self.clock
        finally:
            self.clock = before
            self.concept_cycle.clock = before

    def see(self, taken: Taken, person_tags: list = (), previous: bool = False,
            continuing: bool = False, alongside: dict = None, quiet: bool = False) -> Seen:
        """One piece of data through the whole unit.

        Intention: `person_tags` are (name, side, center, span, strength, by)
        — a person's tags, on the piece before the Eye looks. With
        `previous`, the Eye's own previous actions are looked at in the same
        cascade, beside the piece. Every piece is its own instance unless
        `continuing` (Andrew, 2026-09-19: "contionual input is only for
        things like chat the warp should be done as seprate instances"): a
        new instance starts with nothing settled in either prime space and
        no previous actions, so no earlier piece leans on this one. What the
        Eye has learned (every pair, the prime spaces' learned positions) is
        of course kept. Continual input (`stream`, a conversation, the
        producer's steps) passes `continuing`; asking for `previous` actions
        is a conversation going on, so it continues too. `alongside` names
        other pieces seen in the same cascade — in a conversation, the
        previous response ({"previous response": piece}). `quiet` is a look
        that only answers: nothing is found or made from it (no synthetic,
        hidden or count-pattern pairs, no converging, no counts), and the
        prime space is read, not settled — for when the Eye is asked to act
        or speak, which must not change what it knows.
        """
        # Intention (Andrew, 2026-11-03: "the eye should be using all of its parts one at a time"; BUILD_LOG 1154):
        # a look begins here; parts used before it, that nothing holds, are put away as this look reads its own
        # (keeping.put_away_unused).
        from .concepts import _USE
        self.look_began = next(_USE)
        # Intention (BUILD_LOG 816): a picture goes through the picture head first — the head's concepts that have
        # passed and fire fix it, each fed what the one before made; the Eye sees the true picture, a new piece.
        # Intention (BUILD_LOG 820): looked at, a picture is also read by the head — its depth, temperature and each
        # kind's numbers, known or unknown — into its record.
        taken = self._through_head(taken, reality=True, quiet=quiet)
        if not (continuing or previous):
            self.new_instance()
        self.pieces += 1
        piece = f"piece {self.pieces}"
        sides = sides_of(taken)
        tags, tokens = self.token_layer(taken, sides)
        before = self.previous_actions() if previous else None
        if before is not None:
            sides.update(sides_of(before, alongside=True))
        for prefix, other in (alongside or {}).items():
            sides.update(sides_of(other, alongside=True, prefix=str(prefix)))
        given = []
        for name, side, center, span, strength, by in person_tags:
            given.append(tags.add_by_person(self.named(name), side, center, span, strength, by,
                                            sides[side].shape, sides[side].size))
        if quiet:
            made = []
            run = self.concept_cycle.run(sides, tags)
            _, _, concentration = self.prime.written(run.contributions)
            settled = self.prime.view(run.contributions)
        else:
            made = self._synthetic_from(sides, tags, given) + self._held_from(sides, tags, tokens, taken)
            # Intention: a token it keeps seeing becomes a concept of its own
            # (token_concepts.py), before the cascade, so it fires on its place.
            made += self.token_concepts.spawn(self, sides, tags, tokens)
            run = self.concept_cycle.run(sides, tags)
            self._count(run)
            concentration = self.prime.settle(run.contributions)
            self.convergence.offer(tags.tags, self._held_tokens(), self._known())
            self._note_near(tags)
            joined = self._joined_from(piece, run)
            made += (self._hidden_from(piece, run) + self._patterns_from(piece, run)
                     + self._overlapping_from(piece, run) + joined)
            self.tree_tally.look(run)
            self.tree_tally.joined(len(joined))
            made += self._relate(run, piece)
            settled = self.prime.settled
        # Intention (2026-10-01 & 2026-12-09): the master reads the settled prime
        # space, the tags & connection-layer node tags, AND what MasterCarry
        # learned to carry from the activated pairs (run.strengths), keeping the
        # master's input width unchanged.
        fired_names = {n for c in run.cycles for n in c.get("fired", ())}
        activated_totals: dict = {}
        activated_counts: dict = {}
        for cycle_strengths in getattr(run, "strengths", ()):
            for pname, vals in cycle_strengths.items():
                if hasattr(vals, "numel") and vals.numel() > 0:
                    activated_totals[pname] = activated_totals.get(pname, 0.0) + float(vals.float().mean().item())
                    activated_counts[pname] = activated_counts.get(pname, 0) + 1
        carry_candidates = [
            {"name": pname, "strength": activated_totals[pname] / activated_counts[pname], "fired": pname in fired_names}
            for pname in sorted(activated_totals)
        ]
        carry_gate = getattr(self, "master_carry", None)
        if carry_gate is None:
            carry_gate = self.master_carry = MasterCarry(self.device)
        carried_vec, carry_weights = carry_gate.carry_vector(carry_candidates, device=settled.device)
        base_pooled = (tags.pooled() + tags.node_pooled()).to(settled.device)
        master_in = torch.cat([settled.reshape(-1), base_pooled + carried_vec])
        master = self.master.read(master_in.reshape(1, -1))[0]
        # Intention (BUILD_LOG 2253): the looks the concepts fired on go with the master to the action side, so a
        # concept woken there reads what was seen - every concept usable on both sides of the master.
        acted = self.action_cycle.run(master, rows=list(run.rows.values()))
        if not quiet:
            self._relate_actions(acted)
        self.history.extend({"action": st["action"], "choice": st["choice"],
                             "strength": st["strength"], "piece": piece} for st in acted["steps"])
        gap = self._gap_of(run)
        # Intention (BUILD_LOG 2813): the looks each birth-row-less pair fired on, held until the master is taught here.
        self.use_looks.hold(self, piece, run)
        self._tell({"kind": "look", "piece": piece, "quiet": bool(quiet), "gap": gap, "made": list(made),
                    "cycles": [[c["cycle"], list(c["fired"])] for c in run.cycles],
                    "cascade_timing": run.timing.snapshot() if hasattr(run, "timing") else None,
                    "carried": run.carried.summary() if hasattr(run, "carried") else {},
                    # Intention (muse-617): which sub-concepts no parent could read, for the live count.
                    "parent_unserved": run.carried.parent_unserved() if hasattr(run, "carried") else [],
                    "actions": [[st["action"], st["choice"], round(float(st["strength"]), 3)] for st in acted["steps"]]})
        return Seen(piece, [t.as_dict() for t in tags.tags], run.cycles, run.looks, made,
                    master, acted["steps"], acted["cycles"],
                    self.concept_dependencies.units(), self.action_dependencies.units(),
                    concentration, acted["concentration"], self.prime.overlap(),
                    run.first_state, master_in, gap=gap, refeeds=run.refeeds,
                    stop_reason=run.stop_reason, action_stop_reason=acted.get("stop_reason", ""),
                    carried=run.carried.summary() if hasattr(run, "carried") else {},
                    passes={"concepts": dict(getattr(run, "passes", {}) or {}), "actions": dict(acted.get("passes") or {}),
                            "concept rerun cycles": list(getattr(run, "rerun_cycles", [])),
                            "action rerun steps": list(acted.get("rerun_steps") or [])},
                    concepts_used=list(acted.get("concepts_used") or []),
                    action_order=list(acted.get("order") or []),
                    carry_candidates=carry_candidates,
                    carry_weights=carry_weights,
                    master_settled=settled.detach(),
                    master_base_pooled=base_pooled.detach(),
                    kind=str(getattr(taken, "modality", "") or ""))

    def stream(self, pieces) -> list:
        """Continual input from a source, in stages (continual.py).

        Intention: each piece is placed in a stage before it is seen — the
        stage it continues while it is about the same thing, else a new
        stage (of an earlier thing, when it is about that again). Each stage
        settles its own conclusion: the prime space is switched to the
        stage's before the piece is seen and kept with it after. Every Seen
        says its stage and thing; `self.continual` holds the stages.
        """
        out = []
        for taken in pieces:
            reading = self.first_state(taken)[:2 * SPACE_WIDTH]
            stage, _ = self.continual.place(reading)
            if stage.settled is None:
                stage.settled, stage.mass = torch.zeros_like(self.prime.settled), 0.0
            self.prime.settled, self.prime.mass = stage.settled.clone(), float(stage.mass)
            seen = self.see(taken, continuing=True)
            stage.take(seen.piece, reading)
            stage.settled, stage.mass = self.prime.settled.clone(), float(self.prime.mass)
            seen.stage, seen.thing = stage.number, stage.thing
            out.append(seen)
        return out

    def new_instance(self) -> None:
        """Intention: nothing settled and no previous actions — a separate instance, as every WARP piece is."""
        self.prime.settled = torch.zeros_like(self.prime.settled)
        self.prime.mass = 0.0
        for pair in self.concepts.pairs.values():
            if hasattr(pair, "lines"):
                delattr(pair, "lines")
            if hasattr(pair, "line"):
                delattr(pair, "line")
        self.forget_previous_actions()

    def new_source(self) -> None:
        """Intention: continual input from a new source starts with no stages, so an old source's never crowd it."""
        self.continual = Continual()

    def _count(self, run) -> None:
        """Intention: how often each pair was activated and fired, and which fired together — what growth reads."""
        for cycle in run.cycles:
            for name in cycle["activated"]:
                self.stats.setdefault(name, {"activated": 0, "fired": 0})["activated"] += 1
            for name in cycle["fired"]:
                self.stats.setdefault(name, {"activated": 0, "fired": 0})["fired"] += 1
        for names in run.together:
            for i, a in enumerate(names):
                for b in names[i + 1:]:
                    self.together[(a, b)] = self.together.get((a, b), 0) + 1

    def _tell(self, now: dict) -> None:
        """Intention: what the Eye is using this moment, told to whoever watches — a watcher that falls over never stops the Eye.

        A moment that cannot be written (the window reading the file just
        then, on Windows) is let go; the next one is written as usual.
        """
        if self.watch is None:
            return
        try:
            self.watch({"at": time.time(), **now})
        except Exception:
            return

    def _gap_of(self, run) -> float:
        """How far this look's relations were from what the Eye has — the last-seen gap for a look that wrote, read afresh for a quiet one.

        Intention: THERE vs HAS. A look that wrote its relations in has its
        gap from before it wrote (`_relate`); a quiet look writes nothing and
        is only compared.
        """
        if run is getattr(self, "_related_run", None):
            return self._related_gap
        # Intention (BUILD_LOG 2941; muse-3760 "same hole one level up"): a set that could not be measured
        # (measured_gap None) is left out of the weighted mean, never weighed in as 0.
        gaps = [(self.concept_relations.measured_gap(list(every), torch.stack(
            [v.float().reshape(-1) for v in every.values()])), sum(v.numel() for v in every.values()))
            for every in run.strengths if len(every) > 1]
        gaps = [(g, w) for g, w in gaps if g is not None]
        total = sum(w for _, w in gaps)
        return sum(g * w for g, w in gaps) / total if total else 0.0

    def _relate(self, run, piece: str) -> list:
        """One cascade written into the concept side's relations and hierarchy; the group pairs it made.

        Intention: every cycle's answers go into the relations (each cycle
        is one set of looks), the load order is taken from when each pair
        first fired, the tree is built again if need says (hierarchy.py),
        and each proven group is given or taught its own pair on this
        cascade's looks. The activation layer's answer for every pair, each
        cycle, is written too, as one look. The gap of the cascade is the mean gap of its
        cycles, weighted by how many answers each had.
        """
        gaps = []
        # Intention (Andrew 2026-12-13 11:21: "It should have millions of concepts in the end and only a few should
        # be tought or fire at any given time"; BUILD_LOG 2922): the activation layer's answer, each cycle one look,
        # for the pairs that ran that cycle and as many it said most surely are not here (eye/few_fired.py) - so
        # opposites are still measured. Before, it was written for every pair the Eye has, every cycle -
        # every name's sums with every other name (measured 2026-12-13: those tables 100% filled, 14,704 names).
        # All the cycles' sets in one go (relations/book.py saw_many, BUILD_LOG 2880).
        self.concept_relations.saw_many([{n: torch.tensor([v]) for n, v in every.items()}
                                         for every in run.layer_fired if len(every) > 1])
        # Intention: each cycle, the layer's answer beside each model's own (BUILD_LOG 2922: cycle by cycle the
        # same cycle - the layer's list had a set for cycles that ran no pair, so the two could fall out of step).
        for layer, answered in zip(run.layer_fired, run.strengths):
            self.concept_link.saw(layer, {n: float(v.float().mean()) for n, v in answered.items()})
        gaps += self.concept_relations.saw_many(
            [{name: strength.float().reshape(-1) for name, strength in every.items()} for every in run.strengths if every],
            own=True)
        self.concept_relations.saw_order(run.first_fired, strength=run.first_strength)
        # Intention (BUILD_LOG 2941; muse-3760): a run of sets that could not be measured (gap None) stays out of
        # the look's gap - it is not weighed in as 0.
        gaps = [(g, w) for g, w in gaps if g is not None]
        total = sum(w for _, w in gaps)
        self._related_run, self._related_gap = run, (sum(g * w for g, w in gaps) / total if total else 0.0)
        self.concept_hierarchy.update(self.concept_relations, self.concept_dependencies, set(self.concepts.pairs))
        return self.concept_hierarchy.node_pairs(self, run, piece)

    def _relate_actions(self, acted: dict) -> None:
        """Intention: one action cascade written into the action side's relations (each cascade one look) and load order, and its tree kept true."""
        # Intention (BUILD_LOG 2922; Andrew 2026-12-13 11:21: "only a few should be tought or fire at any given
        # time"): the layer's answer for the actions that answered only, not for every action the Eye has.
        # The actions that answered, and as many the layer said most surely are not here (eye/few_fired.py).
        ran = list(acted.get("answered") or {})
        for every in acted.get("activation", []):
            fired = fired_and_surely_not(every, ran)
            if len(fired) > 1:
                self.action_relations.saw({n: torch.tensor([v]) for n, v in fired.items()})
        # Intention: the layer's answer beside each action's own, as on the concept side.
        for layer in acted.get("activation", []):
            self.action_link.saw(layer, acted.get("answered", {}))
        if acted.get("answered"):
            self.action_relations.saw({n: torch.tensor([v]) for n, v in acted["answered"].items()}, own=True)
            self.action_relations.saw_order(acted.get("first", {}))
            self.action_hierarchy.update(self.action_relations, self.action_dependencies, set(self.actions.pairs))

    def reaffirm(self, names: list, rows: torch.Tensor, weight: float) -> float:
        """A part, alone, reads its own task — and what it finds is written into what the Eye has, at the part's competence.

        Intention: MASTER, THEN THE PART (Andrew, 2026-09-25: "learn and
        reaffirm that through the training of the master then individual
        thing cycle"). The master's cascades write every relation; a part
        trained on its own set reads its concepts on that set and writes
        how they went together, weighted by how right the part is on what
        it held back — so a part good at its thing reaffirms or moves the
        relations it knows, and a poor one barely touches them. Its gap to
        what the Eye had is given back.
        """
        names = [n for n in names if n in self.concepts.pairs]
        if not names or rows is None or len(rows) == 0 or float(weight) <= 0.0:
            return 0.0
        strengths = {n: self.concepts.pairs[n].strength(rows).float() for n in names}
        gap = self.concept_relations.saw(strengths, float(weight), own=True)
        self.concept_hierarchy.update(self.concept_relations, self.concept_dependencies, set(self.concepts.pairs))
        return gap

    def concept_web(self, side: str = "concepts", min_weight: float = 0.0) -> dict:
        """The Eye's active concept web: connected graph of concepts, relations, hierarchy and tasks.

        Intention: a whole picture of what the Eye has formed (nodes, edges,
        tree groups, task connections, and steadiness stats) for inspection,
        visualization, and reasoning across defined concepts, hidden concepts,
        synthetic holders, and task parts. Made by eye/concept_web_parts.py,
        which can also give it a section at a time (BUILD_LOG 1574).
        """
        return WebParts(self, side, min_weight).whole()

    def here_and_away(self, sides: dict, side_name: str, center, span) -> tuple:
        """The looks at a place (every channel), and the halves of the whole that do not hold it.

        Intention: what a pair is taught about one place: here it is, away
        from here it is not.
        """
        side = sides[side_name]
        here = [Look(side_name, ch, tuple(center), tuple(s / r for s, r in zip(span, side.shape.retina)), 0)
                for ch in range(side.channels)]
        away = [child for look in first_looks({side_name: side})
                for child in children(look, side.shape, side.ladder.most_rungs(look.channel))
                if not _holds(child, side.shape, center)]
        return here, away

    def _under(self, name: str) -> list:
        """Intention: what feeds a concept - what it fired on top of at least as much as usual, and its named parts."""
        return list(dict.fromkeys(self.concept_dependencies.under(name) + self.prerequisites.of(name)))

    def _teach_chain(self, name: str, sides: dict, tags) -> list:
        """A concept's chain taught on this piece, lowest layer first; the members taught.

        Intention (Andrew 2026-12-13 11:21: "learn that concept and its chain and run it a layer at a time"; BUILD_LOG
        2927): on a lesson that leaves the chain free, every concept under this one whose own token is on the piece
        is taught its own place there (what it is) against the rest of the piece (what it is not) - as a token's
        pair is always taught - the layer it stands on before the layer above. A hidden concept under it is taught
        the place where what feeds it is together (BUILD_LOG 2932). Only the chain is taught, never
        every concept on the piece; a member is taught with its own subnetwork held, and not counted as a turn of
        its own. THE SAME MEASURE IN TIME: the chain is taught until its seconds have caught up with the seconds
        this concept's held lessons took (always at least one member), carrying on from the member the last free
        lesson reached - so only a few of a wide chain are taught at a time. It stops at the turn's end; the
        concept itself is still taught after.
        """
        from .turn_clock import over
        placed: dict = {}
        for tag in tags.tags:
            if tag.by == "token":
                placed.setdefault(tag.name, tag)
        # Intention (BUILD_LOG 2932): a hidden concept in the chain has no token of its own - it is where what feeds
        # it is together on this piece (eye/chain_places.py), so the layer between the tokens and the concept is
        # taught too, after the layer it stands on.
        below = [m for m in chain_below(name, self._under) if m in self.concepts.pairs]
        places = chain_places(below, {n: (t.side, t.center, t.span) for n, t in placed.items()},
                              lambda m: self.concepts.pairs[m].kind, self._under)
        members = [m for m in below if m in places]
        if not members:
            return []
        start, room = self.chain_turns.reached(name) % len(members), self.chain_turns.chain_room(name)
        began, taught = time.monotonic(), []
        for step in range(len(members)):
            if over(self.clock) or (taught and time.monotonic() - began >= room):
                break
            member = members[(start + step) % len(members)]
            side, center, span = places[member]
            here, away = self.here_and_away(sides, side, center, span)
            self.teach_looks(member, sides, here, away, tags, chain=False)
            taught.append(member)
        self.chain_turns.chain_took(name, time.monotonic() - began, (start + len(taught)) % len(members))
        return taught

    def teach_looks(self, name: str, sides: dict, here: list, away: list, tags=None, birth=None,
                    chain: bool = True) -> dict:
        """Intention: a concept pair taught looks where it is and looks where it is not; the activation layer taught to activate it.
        `birth`, when given, is handed the rows taught (here first) and how many are here, to keep (BUILD_LOG 2801).
        `chain` False is a chain member taught inside another concept's free lesson (BUILD_LOG 2927): always held."""
        lesson_began = time.monotonic()
        self._take_refined(name)
        tags = tags if tags is not None else TagLayer()
        looks = here + away
        adapted, _ = self.concept_cycle.read_looks(sides, looks)
        seen = looks_seen(tags, looks, lambda look: sides[look.side].shape, adapted.device)
        pair = self.concepts.pairs[name]
        # Intention (Andrew, muse-463; BUILD_LOG 589): its subnetwork is held still while it learns.
        from .subnetwork_hold import SubnetworkHold
        rows = torch.cat([adapted, seen.to(adapted.device)], dim=1)
        if birth is not None:
            birth(rows, len(here))
        # Intention (Andrew 2026-12-13 18:36: "it should train with and without in the same measure"; BUILD_LOG 2927):
        # lesson about, its chain is held still while it learns, or is free and taught this piece first, lowest
        # layer first (eye/chain_turns.py).
        hold = SubnetworkHold(self, name, count=chain)
        with hold:
            taught_chain = self._teach_chain(name, sides, tags) if hold.free else []
            own = time.monotonic()
            said = {"concept": pair.learn(rows, [True] * len(here) + [False] * len(away))}
            if hold.counted and not hold.free:
                # Intention: what this held lesson took, from its start - the measure its chain may be taught in.
                self.chain_turns.held_took(name, time.monotonic() - lesson_began)
        said["chain"] = {"free": hold.free, "taught": taught_chain, "own_seconds": round(time.monotonic() - own, 4)}
        # Intention (Andrew 2026-12-13 11:21: "when it learns something it should learn that concept and its chain";
        # BUILD_LOG 2924): what is on the places it was taught as here - the piece's tokens and whatever fired
        # there - is written as what it rests on (eye/dependencies.py, the book the cascade writes when a pair fires
        # on top of others). From then on the concept is asked only when one of them is on the piece (eye/fed.py).
        # (BUILD_LOG 2927: only what is there by its own token or by firing - a token's line, which runs along its
        # whole row and column, is not the token being on the place; and a token's own pair is the bottom of its
        # tree, so it is given no feeders from a lesson.)
        # (BUILD_LOG 2938: a label a lesson or a person gave is not such a bottom, though it is made the same way -
        # it is given what it rests on like any concept above the tokens; eye/tree_bottom.py.)
        if not is_bottom(pair):
            for look in here:
                self.concept_dependencies.saw(name, tags.on_place(look, sides[look.side].shape, leave_out={name}))
        state = self.concept_cycle.state(adapted[:len(here)], tags, [])
        said["activation"] = self.concept_activation.learn(state.reshape(1, -1), [name])
        return said

    def looks_at_and_away(self, taken: Taken, places: list) -> tuple:
        """Intention: for teaching at places — the sides, the looks at every place and the looks away from all of them."""
        sides = sides_of(taken)
        here, away = [], None
        for side_name, center, span in places:
            h, a = self.here_and_away(sides, side_name, center, span)
            here += h
            keys = {look.key() for look in a}
            away = a if away is None else [look for look in away if look.key() in keys]
        return sides, here, away or []

    def token_layer(self, taken: Taken, sides: dict = None) -> tuple:
        """A tag layer with the piece's own tag-tokens on it, and those tags.

        Intention: tags are tokens — each token's name is put on its own
        place of the data side before anything looks, and along its row and
        its column, so its identity goes in with the data. A name that was merged leads to the pair that has
        it now. A piece of any other head has no tokens.
        """
        tags = TagLayer()
        sides = sides if sides is not None else sides_of(taken)
        data = sides["data"]
        tokens = [tags.add_by_person(self.named(name), "data", center, span, strength, "token",
                                     data.shape, data.size, look="token")
                  for name, center, span, strength in placed(taken)]
        for name, center, span, strength in lines(taken):
            # Intention: each token's name along its row and its column, so
            # a joining is seen with both tokens it joins (heads/web.py).
            tags.add_by_person(self.named(name), "data", center, span, strength, "token line",
                               data.shape, data.size, look="token line")
        # Intention: hidden and synthetic network pairs can have their line like concept models
        # added to them to where anything can help with anything that helps it in the master.
        for name, pair in self.concepts.pairs.items():
            pair_lines = getattr(pair, "lines", None) or getattr(pair, "line", None)
            if pair_lines and pair.kind in ("concept", "hidden", "synthetic"):
                for item in pair_lines:
                    if isinstance(item, (list, tuple)) and len(item) == 4:
                        lname, lcenter, lspan, lstr = item
                    elif isinstance(item, (list, tuple)) and len(item) == 3:
                        lcenter, lspan, lstr = item
                        lname = name
                    else:
                        continue
                    # Intention (BUILD_LOG 2843): a line is a place on a data side of the pair's own number of axes
                    # (a line learned on text is one place on a 2-axis side); on a piece of another number of axes
                    # (a 3-D volume) it names no place there, so it is not put on it - measured, it broke the 3-D
                    # lessons at the tag reading ("shapes (2,2) (3,)").
                    if len(tuple(lcenter)) != len(data.shape.retina) or len(tuple(lspan)) != len(data.shape.retina):
                        continue
                    tags.add_by_person(self.named(lname), "data", lcenter, lspan, float(lstr),
                                       f"{pair.kind} line", data.shape, data.size, look=f"{pair.kind} line")
        return tags, tokens

    def _note_near(self, tags) -> None:
        """Which tokens each hidden pair fired over, by how much.

        Intention: a hidden pair has no name and no words; the tokens under
        the places it fires are what it can be described by, each counted by
        how much its place overlaps the firing, times how strongly it fired.
        """
        from .tags import _overlap
        tokens = [t for t in tags.tags if t.by == "token"]
        if not tokens:
            return
        centers = np.array([t.center for t in tokens], dtype=np.float64)
        spans = np.array([t.span for t in tokens], dtype=np.float64)
        for tag in tags.tags:
            pair = self.concepts.pairs.get(tag.by[5:]) if tag.by.startswith("pair:") else None
            if pair is None or pair.kind != "hidden" or tag.side != tokens[0].side:
                continue
            weights = _overlap(centers, spans, tag.center, tag.span) * tag.strength
            for token, w in zip(tokens, weights):
                pair.near[token.name] = pair.near.get(token.name, 0.0) + float(w)

    def _held_tokens(self) -> set:
        """Intention: every tag-token a synthetic pair holds now."""
        return {t for p in self.concepts.pairs.values() if p.kind == "synthetic" for t in p.holds}

    def _known(self) -> set:
        """Intention: every concept and hidden pair — what tokens converge into."""
        return {n for n, p in self.concepts.pairs.items() if p.kind in KNOWN_KINDS}

    def _held_from(self, sides: dict, tags, tokens: list, taken: Taken) -> list:
        """Tag-tokens that no concept or hidden pair owns: each gets a synthetic pair of its own.

        Intention (Andrew, 2026-11-10 18:10: "Anything that is given a token gets a synthetic pair. It's a universal
        concept ... If it's not a concept pair, or a hidden concept pair, it is a synthetic pair."; 18:04: "So instead
        of turning it into a synthetic concept like it should?"; BUILD_LOG 1508): a token no pair owns is given its own
        synthetic pair, of its own name, the first time it is seen - one token, one pair. It was put with the other
        new tokens of its piece under one numbered pair ("tokens given together are held together") and waited there
        until it earned a concept (token_concepts.py) - a builder's rule, not his. A token already held by a numbered
        pair made before stays where it is. Each token's own piece is kept and its pair is marked to be trained from
        it (`train_held`): a synthetic is trained from the token (Andrew, 2026-09-19).
        """
        unowned = [(i, t) for i, t in enumerate(tokens) if t.name not in self.concepts.pairs]
        if not unowned:
            return []
        made = []
        origin = taken.metadata.origin
        for i, tag in unowned:
            holder = self.concepts.holder_of(tag.name)
            if holder is not None:
                holder.holds[tag.name] = holder.holds.get(tag.name, 0) + 1
                continue
            pair = self.concepts.add_synthetic(tag.name, origin.maker or origin.source or "the data")
            pair.holds = {tag.name: 1}
            self.concept_activation.join(pair.name)
            self.growth.record("synthetic", pair.name, "a token no pair owned, given its own synthetic pair")
            self.untrained.add(pair.name)
            made.append(pair.name)
        reader = self.heads.readers[taken.modality]
        for i, tag in unowned:
            data, meta = neighbourhood(taken, i, reader)
            self.token_pieces[tag.name] = self.heads.take(taken.modality, data, meta)
        return made

    def train_held(self, made: int = RAW_MADE, limit: int = 0, seconds: float = 0.0) -> list:
        """Every synthetic pair with tokens it has not been trained on, trained from its tokens.

        Intention: raw concept training, with each token's own piece as one
        raw example of what the pair is, plus made data (void, near misses)
        of what it is not, by tensegrity — so every token trains its
        synthetic, whether or not anything else came with it. `limit` is the
        caller's own limit on rounds.

        WHAT THIS ROUND IS GIVEN (#121). Measured on the first real run: the
        holders were more than half of everything trained in a 2 h 22 m turn
        and three of the five still answered at a coin flip. So a holder is
        given time the way a part is: unmeasured holders first, then the
        highest gain a second one could be showing; a holder measured twice
        or more that gains nothing waits; each takes the portion of its
        tokens that fits the time left, from where it left off; and the
        amount of made data per token is the amount that is measurably
        buying the most (made.py), not a setting. `seconds` is the time this
        round has — none means no bound.
        """
        from .made import Made
        from .pace import Pace
        started = time.monotonic()
        done = []
        names = [n for n in sorted(self.untrained)
                 if (self.concepts.pairs.get(n) is not None
                     and self.concepts.pairs[n].kind == "synthetic")]
        names.sort(key=lambda n: -Pace.of(self.paces.get(n, {})).first())
        # Intention (Andrew, muse-468; 2026-11-22): a pair of any kind the master used, holding tokens whose pieces are
        # kept, is owed a retrain from them - first, and whether or not its pace says it is worth it, as a part is.
        owed = self._owed_held()
        names = owed + [n for n in names if n not in owed]
        trained = 0
        for name in names:
            left = (float(seconds) - (time.monotonic() - started)) if seconds else 0.0
            if seconds and left <= 0.0 and trained:
                break
            holder = self.concepts.pairs.get(name)
            known = self.paces.setdefault(name, {})
            pace = Pace.of(known)
            if name not in owed and not pace.worth():
                continue
            tokens = [t for t in sorted(holder.holds) if t in self.token_pieces]
            if not tokens:
                self.untrained.discard(name)
                continue
            taken = min(len(tokens), pace.portion(len(tokens), left) if seconds else len(tokens))
            first = int(known.get("from", 0)) % len(tokens)
            chosen = [tokens[(first + i) % len(tokens)] for i in range(taken)]
            pieces = [(self.token_pieces[t], True) for t in chosen]
            amount = Made.of(known).next(int(made))
            began = time.monotonic()
            from .tensegrity.trainable import TrainingBudgetExpired
            late = False
            try:
                knowledge = self.train_set(name, pieces, made=amount, limit=limit,
                                           seconds=max(0.000001, left) if seconds else 0.0)
            except TrainingBudgetExpired:
                # Intention (build log 250): out of time in the map — taught as a weighted block, then the turn ends.
                knowledge, late = self.block_set(name, pieces, made=amount), True
            spent = time.monotonic() - began
            gain = float(knowledge["right_after"]) - float(knowledge["right_before"])
            pace.add(gain, spent, taken)
            pace.into(known)
            record = Made.of(known)
            record.add(amount, gain, spent)
            record.into(known)
            known["from"] = (first + taken) % len(tokens)
            trained += 1
            if taken >= len(tokens):
                self.untrained.discard(name)
            if name in owed:
                self.used_by_master.paid(name, path="held", seconds=spent)
            done.append({"synthetic": name, "tokens": taken, "of": len(tokens),
                         "chosen": knowledge["chosen"], "made": amount,
                         "right_before": knowledge["right_before"],
                         "right_after": knowledge["right_after"]})
            if late:
                break
        return done

    def _owed_held(self) -> list:
        """Intention (2026-11-22): the pairs owed a retrain for the master's use that can be retrained here - any kind,
        so long as they hold a token whose piece is kept. Most owed first, so the most used are paid first."""
        used = self.used_by_master
        if used is None:
            return []
        names = [n for n in used.owed(list(self.concepts.pairs))
                 if any(t in self.token_pieces for t in getattr(self.concepts.pairs[n], "holds", {}) or {})]
        return sorted(names, key=lambda n: -int(used.rows.get(n, {}).get("used", 0)))

    def retrain_owed_birth(self, seconds: float = 0.0) -> list:
        """Pay owed hidden and synthetic retrains directly from their kept birth rows through `_settle`.

        Intention (BUILD_LOG 2841; closes 2799, closes 2801): hidden pairs (2799)
        and synthetic pairs (2801) keep their birth rows in `hidden_birth` and
        `synthetic_birth`. When the master used one and it is owed a retrain,
        settle it on its kept birth rows and record the payment in `used_by_master`.
        """
        used = self.used_by_master
        if used is None:
            return []
        owed = sorted(
            used.owed(list(self.concepts.pairs)),
            key=lambda n: -int(used.rows.get(n, {}).get("used", 0)),
        )
        started = time.monotonic()
        done = []
        from .turn_clock import over
        for name in owed:
            if seconds and done and (time.monotonic() - started) >= float(seconds):
                break
            if over(self.clock) and done:
                break
            pair = self.concepts.pairs.get(name)
            if pair is None:
                continue
            taught_from, path_label = None, ""
            if getattr(self, "hidden_birth", None) is not None:
                taught_from = self.hidden_birth.teaching(name)
                if taught_from is not None:
                    path_label = "hidden_birth"
            if taught_from is None and getattr(self, "synthetic_birth", None) is not None:
                taught_from = self.synthetic_birth.teaching(name)
                if taught_from is not None:
                    path_label = "synthetic_birth"
            if taught_from is None:
                continue
            inputs, labels = taught_from
            began = time.monotonic()
            steps = self._settle(pair, inputs, labels)
            spent = time.monotonic() - began
            used.paid(name, path=path_label, seconds=spent)
            done.append({"name": name, "path": path_label, "rows": len(labels), "steps": steps, "seconds": spent})
        return done

    def _synthetic_from(self, sides: dict, tags, given: list) -> list:
        """A synthetic pair for every token given with no concept for it.

        Intention: taught where the token was given (here) and not away from
        it; its making is written as a receipt.
        """
        made = []
        for tag in given:
            if tag.name in self.concepts.pairs:
                continue
            pair = self.concepts.add_synthetic(tag.name, tag.by)
            self.concept_activation.join(pair.name)
            here, away = self.here_and_away(sides, tag.side, tag.center, tag.span)
            # Intention (BUILD_LOG 2801; Muse 3355): its birth rows are kept, with who gave it and on which piece.
            self.teach_looks(pair.name, sides, here, away, tags,
                             birth=lambda rows, n, name=pair.name, by=tag.by: self.synthetic_birth.record(
                                 name, rows[:n], rows[n:], by=by, piece=f"piece {self.pieces}"))
            self.growth.record("synthetic", pair.name, f"token given by {tag.by} with no concept")
            made.append(pair.name)
        return made

    def _hidden_from(self, piece: str, run) -> list:
        """Hidden concepts from what nothing explained.

        Intention: each ready group becomes a hidden pair, taught its
        members as what it is and the other unexplained places as what it
        is not; the activation layer is taught that this piece's state
        activates it; its making is written as a receipt.
        """
        if not run.unexplained:
            return []
        dev = run.unexplained[0].device
        rows = torch.stack([r.to(dev) for r in run.unexplained])
        made = []
        for group in self.finder.offer(piece, rows):
            all_m = [m for ms in group.members.values() for m in ms]
            members = torch.stack([m.to(dev) for m in all_m])
            others = rows[_not_members(rows, members)]
            made.append(self._new_hidden(group.pieces(), (), members, others, run,
                                         "unexplained places that came back"))
        return [m for m in made if m]

    def _overlapping_from(self, piece: str, run) -> list:
        """Hidden concepts from overlapping firing of known concepts.

        Intention: a place nothing fired on, where two or more known
        concepts answered, has a firing signature (bear = X of cat, Y of
        dog). Places whose signatures are alike beyond the usual come back
        across pieces become a hidden pair, taught on their places, with the
        mean signature it was found by kept on it — a person then anchors it
        with a little training (`learn_raw` on one example) or sources name
        it (`propose_name`).
        """
        found = [(row, sig) for row, sig in run.signatures if len(sig) > 1]
        if not found:
            return []
        fdev = found[0][0].device
        rows = torch.stack([torch.cat([names_vector(sig, device=fdev), row.float().to(fdev)]) for row, sig in found])
        made = []
        for group in self.overlaps.offer(piece, rows, [sig for _, sig in found]):
            all_m = [m[SPACE_WIDTH:] for ms in group.members.values() for m in ms]
            members = torch.stack([m.to(fdev) for m in all_m])
            notes = [n for ns in group.notes.values() for n in ns if n]
            signature: dict = {}
            for note in notes:
                for concept, v in note.items():
                    signature[concept] = signature.get(concept, 0.0) + v / len(notes)
            others = torch.stack([row.float().to(fdev) for row, _ in found])
            others = others[_not_members(others, members)]
            words = ", ".join(f"{c} {v:.3f}" for c, v in sorted(signature.items(), key=lambda kv: -kv[1])[:4])
            name = self._new_hidden(group.pieces(), (), members, others, run,
                                    f"overlapping firing came back ({words})")
            if name:
                self.concepts.pairs[name].signature = signature
                made.append(name)
        return made

    def _joined_from(self, piece: str, run) -> list:
        """Bigger concepts from concepts that fired together.

        Intention (Andrew 2026-12-13 13:51: "they should form trees that funnel into bigger concepts"; 2026-12-05:
        "hidden concepts on top of hidden concepts"; BUILD_LOG 2926): a look two or more concepts fired on is those
        concepts together (eye/fired_together.py). Looks whose groups are alike beyond the usual and come back
        across pieces - the hidden finder's own rule - become a hidden pair ABOVE them: taught those looks as what
        it is and the other together-looks as what it is not, its members written as what feeds it
        (eye/dependencies.py), and its node taught the state after they had fired - so the trees ask it when its
        members fire, and it is the next layer up. A hidden concept fires too, so what fires together with it
        makes a concept above that: levels. Nothing is made where a concept above the group already answers its
        looks (that one is taught them), or where one of the group is already fed by all the rest.
        """
        found = together(run, self.concept_dependencies.weights)
        if not found:
            return []
        fdev = found[0][0].device
        rows = torch.stack([torch.cat([names_vector(sig, device=fdev), row.float().to(fdev)]) for row, sig in found])
        made = []
        for group in self.joined.offer(piece, rows, [sig for _, sig in found]):
            members = torch.stack([m[SPACE_WIDTH:].to(fdev) for ms in group.members.values() for m in ms])
            notes = [n for ns in group.notes.values() for n in ns if n]
            signature: dict = {}
            for note in notes:
                for concept, v in note.items():
                    signature[concept] = signature.get(concept, 0.0) + v / len(notes)
            feeders = {c: v for c, v in signature.items() if c in self.concepts.pairs}
            if len(feeders) < 2:
                continue
            others = torch.stack([row.float().to(fdev) for row, _ in found])
            others = others[_not_members(others, members)]
            above = sorted({h for m in feeders for h in self.concept_dependencies.feeds(m)
                            if h in self.concepts.pairs})
            # Intention: a concept a person named, above the group and answering its looks, already is its bigger
            # concept - nothing is made, and a named concept is not taught from looks nobody labelled.
            named = [h for h in above if self.concepts.pairs[h].kind != "hidden"]
            if any(float(self.concepts.pairs[h].strength(members, aside=False).mean()) > self.settings["fire_point"]
                   for h in named):
                continue
            words = ", ".join(sorted(feeders)[:4])
            name = self._new_hidden(group.pieces(), (), members, others, run,
                                    f"fired together and came back ({words})",
                                    among=[h for h in above if h not in named])
            if not name:
                continue
            self.concepts.pairs[name].signature = signature
            self.concept_dependencies.saw(name, feeders)
            state = state_after(run, feeders)
            if state is not None:
                self.concept_activation.settle(state, name, self.settings["activation_point"], clock=self.clock)
            made.append(name)
        return made

    def _patterns_from(self, piece: str, run) -> list:
        """Intention: hidden concepts from count patterns that came back (numbers, arrangements, levels of hidden)."""
        made = []
        for shape, pieces, positives, negatives in self.counts.offer(piece, run.parents):
            made.append(self._new_hidden(pieces, shape, positives,
                                         negatives if negatives is not None else torch.empty(0),
                                         run, f"count pattern {list(shape)} came back"))
        return [m for m in made if m]

    def _settle(self, pair, inputs: torch.Tensor, labels: list) -> int:
        """A pair taught what it was found from until it answers it — or until more teaching stops helping.

        Intention: a pair made from evidence must at least answer the
        evidence it was made from. It is taught the whole of it at once, with
        nothing held back, again and again while its loss on it still falls,
        and stops when every row is answered right or a step lowers nothing
        (as measured — no count is set). Measured 2026-09-20: taught once, a
        new hidden pair never fired, was retired a few turns later, and the
        same places made another — 40 made and 20 retired in 60 pieces.
        """
        from ..pairs import targets
        from .tensegrity import PairTrainable
        wanted = [IS if bool(x) else IS_NOT for x in labels]
        spreads = targets.normal(torch.tensor([0 if bool(x) else 1 for x in labels]), 2)
        check = PairTrainable(pair.pair, inputs.float(), spreads)
        before, steps = float(check.losses().mean()), 0
        from .turn_clock import over
        while True:
            pair.pair.learn(inputs.float(), wanted, holdable=[False] * len(wanted))
            steps += 1
            now = float(check.losses().mean())
            if check.all_right() or now >= before:
                return steps
            # Intention (BUILD_LOG 1001, the turn's one clock; Remy 2026-11-01): a falling loss alone kept this going
            # for minutes inside one look - train_eye's master pass sat 14+ min on one piece (piece 2863, 10:18),
            # every stack sample inside this loop or the activation settle below. At the turn's end it stops,
            # keeping what it was taught; the next turn's look carries on.
            if over(self.clock):
                return steps
            before = now

    def _new_hidden(self, pieces: list, pattern: tuple, members, others, run, why: str, among=None) -> str:
        """One new hidden pair, taught what it is and is not, made activatable, with a receipt — or "" when one the Eye has already answers it.

        Intention: what came back unexplained may be what a hidden pair
        already found, left unasked because the activation layer did not
        activate it. If a hidden pair already fires on the group's places
        (its strength on them above the fire point, taken over all of them),
        that pair is taught them, and the layer taught to activate it, and
        nothing new is made. Measured 2026-09-20: without this, the same
        records made new hidden pairs turn after turn (4, 12, 6, 9, then 26).
        """
        inputs = torch.cat([members, others]) if len(others) else members
        labels = [True] * len(members) + [False] * len(others)
        # Intention (BUILD_LOG 2926): `among` names the pairs that could already answer these places (the concepts
        # above a group that fired together) - only they are asked, not every hidden pair the Eye has.
        candidates = ([p for p in self.concepts.pairs.values() if p.kind == "hidden"] if among is None
                      else [self.concepts.pairs[n] for n in among if n in self.concepts.pairs])
        for known in candidates:
            if float(known.strength(members).mean()) > self.settings["fire_point"]:
                self._settle(known, inputs, labels)
                if run.first_state is not None:
                    self.concept_activation.settle(run.first_state, known.name, self.settings["activation_point"],
                                                 clock=self.clock)
                return ""
        pair = self.concepts.add_hidden(pieces, pattern)
        pair.born = self.pieces
        # Intention (BUILD_LOG 2799; Muse 3351): what it was born from is kept, not let go with the turn.
        self.hidden_birth.record(pair.name, members, others)
        self.concept_activation.join(pair.name)
        self._settle(pair, inputs, labels)
        if run.first_state is not None:
            self.concept_activation.settle(run.first_state, pair.name, self.settings["activation_point"],
                                             clock=self.clock)
        self.growth.record("hidden", pair.name, why)
        return pair.name

    # -- reading without seeing (for teaching and measuring) ------------------

    def first_state(self, taken: Taken) -> torch.Tensor:
        """Intention: what the activation layer would first read for this piece, with no tags on it yet."""
        # Intention (BUILD_LOG 2723): the piece's first read, made once per piece while a SidesOnce is open.
        first = FirstRead.of(taken)
        if not first.looks:
            sides = sides_of(taken)
            adapted, _ = self.concept_cycle.read_looks(sides, first.looks)
            return self.concept_cycle.state(adapted, self.token_layer(taken, sides)[0], [])
        return self.concept_cycle.state(first.adapted(self.concept_cycle), self.token_layer(taken, first.sides())[0], [])

    def readings(self, taken: Taken, names: list = None, part: str = "", aside: bool = True) -> tuple:
        """Every concept's strength on the whole of a piece, and which the activation layer would activate.

        Intention: the Eye's first answer on a piece, by its current
        settings — what held-back pieces are measured by and what the WARP's
        parts read. Strengths are averaged over channels; `names` limits
        which concepts are read (a part reads only its own). Without an
        explicit list, the activation layer selects the concept pairs to fire.

        A PART READ ALONE BRINGS ITS GROUP (Andrew, 2026-09-26: "have them
        use them when they are alone"). With `part`, the smallest group of
        the hierarchy that holds the part's concepts (hierarchy.py
        `company`) is what the part used in the master: that group's own
        pairs and its other members read the piece first, and each that
        fires is put on the piece as it would have been, before the part's
        own concepts read it. The group arose from the master's cascades,
        so no layer is needed per token; the group's pair is its small
        model. `self.last_company` says who was brought in.

        Intention (BUILD_LOG 2489; Andrew's law: a self-test is a measure and a store, never a training input):
        with `aside` False the read only measures - no pair sets its reading aside for self-training.
        """
        # Intention (BUILD_LOG 2723; measured 2026-12-06: 1,779 s for one dehydrated lesson, 13 of 15 stack samples
        # building held pieces' whole sides inside growth scores): only the data side's size, first looks and their
        # rows are needed here - made once per piece inside an open SidesOnce (eye/first_read.py), the same numbers.
        first = FirstRead.of(taken)
        if not first.looks:
            sides = sides_of(taken)
            adapted, _ = self.concept_cycle.read_looks(sides, first.looks)
        else:
            sides = first.sides()
            adapted = first.adapted(self.concept_cycle)
        looks = first.looks
        empty = self.token_layer(taken, sides)[0]
        data = sides["data"]
        own = [n for n in (names or []) if n in self.concepts.pairs]
        self.last_company = self._company_in(adapted, empty, looks, data, own, bool(part), aside)
        inputs = torch.cat([adapted, looks_seen(empty, looks, lambda look: data.shape, adapted.device)], dim=1)
        state = self.concept_cycle.state(adapted, empty, [])
        shares = self.concept_activation.shares(state)
        active_list = self.concept_activation.pick(shares, set(), self.settings["activation_point"])
        active = set(active_list)
        if names is None:
            candidates = [name for name in active_list if name in self.concepts.pairs]
            candidates.sort(key=lambda n: float(shares.get(n, 0.0)), reverse=True)
        else:
            # Intention (2026-11-05): a part asked about its own classes reads EVERY one of them. The wake limit
            # (MAX_ACTIVATED_CONCEPTS) is the master's, for a read with no class list; a part with more classes than
            # that could never answer a picture whose class had not woken - measured on fashion_mnist, 10 classes:
            # every class read, 55% of unseen right; through the limit, 35-40% (why6). Andrew: no set numbers.
            candidates = list(dict.fromkeys(n for n in names if n in self.concepts.pairs))
        # Intention (Andrew, 2026-11-05 19:11): no cap - a read with no class list reads every pair the activation
        # layer's rule woke.
        wanted = candidates
        strengths = {name: float(self.concepts.pairs[name].strength(inputs, aside=aside).mean()) for name in wanted}
        if part:
            self._tell({"kind": "part", "part": str(part), "own": own, "brought": list(self.last_company),
                        "strengths": {n: round(v, 3) for n, v in strengths.items()}})
        return strengths, active

    def held_pieces(self):
        """Intention: every held-back (concept, piece, is it) — what growth measures on; a repeat read once (held_once.py)."""
        for name in list(self.held):
            for taken, is_it in self.held_once(name):
                yield name, taken, is_it

    def held_once(self, name: str) -> list:
        """Intention (BUILD_LOG 2696; held_tally.py's repeat rule): the concept's held pieces as a measure reads them -
        each byte-equal repeat once. The held set is kept whole."""
        from .held_once import HeldOnce
        return HeldOnce.of(self.held.get(name, ()))

    # -- small sets: tensegrity training and raw concepts -----------------------

    def _company_in(self, adapted, empty, looks, data, own: list, part: bool, aside: bool = True) -> list:
        """The company read into `empty` for these concepts; the names brought, in order.

        Intention (Andrew, 2026-11-05, "number 2"; 19:07; 19:11): the whole tree of parts under the concepts
        (eye/prerequisites.py, deepest first) comes first, then the hierarchy's company; whether a part fires is
        the activation layer's own rule (ActivationLayer.fires), read from the state before any company, with no
        cap on how many; the hierarchy's company fires above the fire point as before. What fires is added to
        what the concepts' own pairs see, so a pair reads the whole from its parts and can stay small.
        """
        if not (part and own):
            return []
        company = self.concept_hierarchy.company(own, self.concept_relations)
        parts = [p for n in own for p in self.prerequisites.tree(n)]
        brought = list(dict.fromkeys(parts + company))
        before = self.concept_activation.shares(self.concept_cycle.state(adapted, empty, [])) if parts else {}
        seen = []
        # Intention (BUILD_LOG 1384): what the looks see is built once and built again only after a concept fires
        # (a fire is added to `empty`, which changes what is seen). Before, it was built again for every concept, the
        # same numbers each time; a train_pairs turn ran 6x its usual on it. Every concept still reads the same numbers.
        seen_now = None
        for other in brought:
            if other not in self.concepts.pairs:
                continue
            if seen_now is None:
                seen_now = torch.cat([adapted, looks_seen(empty, looks, lambda look: data.shape, adapted.device)], dim=1)
            # Intention (BUILD_LOG 2489): a measuring read sets nothing aside, the company's pairs included.
            # Intention (BUILD_LOG 2970; Muse 3807): a pair read back here is counted as a part or as company.
            from .keeping import CYCLE
            with CYCLE.reading_as("part" if other in parts else "company"):
                strength = self.concepts.pairs[other].strength(seen_now, aside=aside)
            for i, look in enumerate(looks):
                fires = (self.concept_activation.fires(before, other, self.settings["activation_point"])
                         if other in parts else float(strength[i]) > self.settings["fire_point"])
                if fires:
                    empty.add(other, look, data.shape, data.size, float(strength[i]), f"group:{other}", 0)
                    seen_now = None
            seen.append(other)
        return seen

    def piece_rows(self, taken: Taken, names=None, part=None) -> torch.Tensor:
        """Intention: a piece as its concept pairs read it whole — one row per channel of its data side. With
        `names` and `part`, read as a part's lesson reads it: the concepts' parts in it as company (2026-11-05), so
        what a part keeps and teaches on is what its reads see.

        Intention (BUILD_LOG 2623; Andrew 2026-10-02: "one would be enough"): read whole (no `names`, no `part`) the
        rows depend only on the piece, so inside an open SidesOnce they are made once for every concept taught on it."""
        if names is None and part is None:
            from .sides_read_once import made_once
            return made_once(taken, "piece_rows", self._piece_rows)
        return self._piece_rows(taken, names, part)

    def _piece_rows(self, taken: Taken, names=None, part=None) -> torch.Tensor:
        """Intention: the rows of `piece_rows`, made now."""
        sides = sides_of(taken)
        looks = [look for look in first_looks(sides) if look.side == "data"]
        adapted, _ = self.concept_cycle.read_looks(sides, looks)
        empty = self.token_layer(taken, sides)[0]
        own = [n for n in (names or []) if n in self.concepts.pairs]
        self._company_in(adapted, empty, looks, sides["data"], own, bool(part))
        return torch.cat([adapted, looks_seen(empty, looks, lambda look: sides["data"].shape, adapted.device)], dim=1)

    def made_from(self, taken: Taken, count: int) -> list:
        """Synthetic pieces from one piece: (piece, is it).

        Intention: each made piece's record says it was generated and what
        it was derived from, so its origin can always be followed back.
        Tags are never varied (synthetic/making.py).
        """
        from .heads import Metadata
        from .synthetic import synthetic_set
        source = taken.metadata.origin.source or taken.metadata.origin.maker or taken.modality
        out = []
        for array, is_it, how in synthetic_set(taken.data, taken.modality, taken.shape.space, count):
            meta = Metadata.from_dict(taken.metadata.as_dict())
            meta.origin.how, meta.origin.derived_from = "generated", [str(source)]
            meta.extra["made"] = how
            if how == "void" and "nodes" in meta.extra:
                # Intention: void is the complete negative — random values
                # with no tag-token on them. (A near miss keeps its tokens on
                # their places, with the values rearranged under them.)
                meta.extra["nodes"] = []
            out.append((self.heads.take(taken.modality, array, meta), is_it))
        return out

    def _take_refined(self, name: str) -> None:
        """Intention (Andrew, 2026-11-27 22:51: "have the internals of the eyes concept pairs update with the current
        best from the lab and have the lab as a way to refine concept pairs"; eye/refined_intake.py): a network the
        lab refined for this concept's pair is taken in here, before the pair is taught - only if it holds on the
        pair's own held-back rows it never saw, the network it replaces kept. Every teaching calls this first (2026-
        11-28: only train_set did, and the three proposals waiting were for pairs taught another way, so none was
        ever judged). With nothing waiting for this pair it costs one look at the inbox folder and does nothing."""
        home = getattr(self.concept_cycle, "observation_home", None)
        if home is None:
            return
        from .refined_intake import mark_of, take, waiting
        held = self.concepts.pairs.get(self.named(name))
        if held is None or mark_of(f"{held.kind}:{held.name}") not in waiting(home):
            return
        take(home, held.pair)              # what was done is written to the intake's own ledger (refined_ledger.jsonl)

    def take_every_refined_waiting(self) -> dict:
        """Intention (BUILD_LOG 2407): EVERY PROPOSAL THE LAB LEFT IS JUDGED, NOT ONLY ONE FOR A PAIR BEING TAUGHT
        NOW. `_take_refined` asks for the pair in hand, so a proposal for a pair that is not taught again waits for
        ever - three waited 23 hours (left 2026-11-28 06:35..07:10, still there 2026-11-29 06:39), and the lab's
        work with them. This walks the pairs this Eye holds and takes in any whose proposal is waiting; the judging
        itself is unchanged (it holds only if it is better on the pair's own held-back rows, and the network it
        replaces is kept). {judged, waiting, left} - `left` are proposals for pairs this Eye does not hold, which
        are nobody's to judge here and are left where they are."""
        home = getattr(self.concept_cycle, "observation_home", None)
        if home is None:
            return {"judged": 0, "waiting": 0, "left": 0}
        from .refined_intake import mark_of, take, waiting
        marks = set(waiting(home))
        if not marks:
            return {"judged": 0, "waiting": 0, "left": 0}
        judged, mine = 0, 0
        for held in list(self.concepts.pairs.values()):
            if held is None or mark_of(f"{held.kind}:{held.name}") not in marks:
                continue
            mine += 1
            if take(home, held.pair) is not None:
                judged += 1
        return {"judged": judged, "waiting": len(marks), "left": len(marks) - mine}

    @phases_at_exit
    def train_set(self, name: str, pieces: list, made: int = 0, most: int = 0, limit: int = 0, seconds: float = 0.0) -> dict:
        """A concept trained on a small set by tensegrity training.

        Intention: `pieces` are (piece, is it). With `made`, each piece that
        is the concept brings that many of each kind of synthetic data. The
        concept's held-back pieces are watched: measured after every
        training, never trained on. Each round builds a map of what each
        training does to the whole (tensegrity/field_map.py), plans from it,
        tries the plans for real, corrects the map by what happened, plans
        again, and keeps the best real result; the concept's last map starts
        the next round (its best level amount is tested first); rounds go on
        until every example is answered right, a round finds nothing better,
        or the caller's `limit` on rounds; the
        activation layer learns that the pieces that are it activate it. The
        round's knowledge is kept by concept, with a receipt, and says which
        given pieces are still worth training on (`keep`).
        """
        import time
        deadline = time.monotonic() + seconds if seconds > 0 else None
        # Intention (Codex 778, BUILD_LOG 2625): where this training's seconds go - preparing, held reading, fitting -
        # kept on the Eye so its caller can put it on the receipt, also when the time runs out (eye/phase_clock.py).
        from .phase_clock import PhaseClock
        clock = self.last_set_phases = PhaseClock(seconds)
        from ..pairs import targets
        from .tensegrity import PairTrainable, Tensegrity
        name = self.named(name)
        pair = self.concepts.pairs[name]
        self._take_refined(name)
        home = getattr(self.concept_cycle, "observation_home", None)
        everything = list(pieces)
        if made:
            for taken, is_it in pieces:
                if is_it:
                    everything += self.made_from(taken, made)
        rows, labels, of_piece = [], [], []
        for p, (taken, is_it) in enumerate(everything):
            x = self.piece_rows(taken)
            rows.append(x)
            labels += [0 if is_it else 1] * x.size(0)
            of_piece += [p] * x.size(0)
        # Intention (build log 243): a picture concept trains on what it reads
        # through its scale, the same as it is read.
        inputs = pair.seen(torch.cat([r.to(rows[0].device) for r in rows]))
        spreads = targets.normal(torch.tensor(labels), 2)
        watched_rows, watched_labels = [], []
        for taken, is_it in self.held_once(name):
            x = self.piece_rows(taken)
            watched_rows.append(x)
            watched_labels += [0 if is_it else 1] * x.size(0)
        trainable = PairTrainable(pair.pair, inputs, spreads,
                                  pair.seen(torch.cat([w.to(watched_rows[0].device) for w in watched_rows])) if watched_rows else None,
                                  targets.normal(torch.tensor(watched_labels), 2) if watched_rows else None)
        trainable.deadline = deadline
        # Intention (Andrew, 2026-11-01; the area held_out_delta): the held-back pieces read before and after the
        # rounds — what the concept knows of pieces it was never trained on, beside how well it fits its set.
        clock.into("held_reading")
        watched_before = self._watched_reading(trainable)
        clock.into("preparing")
        # Intention (Andrew, 2026-11-01: "If there is no improvement from training there is a problem"; the area
        # held_out_delta; eye/keep_if_better.py): the pair is copied before training, and after every round the
        # held-back share is read. The rounds stop once it stops rising (no more going over the same few pieces until
        # they are right while the unseen ones get worse), and the training is kept only if the held-back share has
        # not fallen past its own noise — else the best state read (before training, or the best round) goes back.
        from .keep_if_better import restore, share_noise, snapshot, worse
        from .tensegrity.trainable import TrainingBudgetExpired
        held_rows = int(trainable.watched_inputs.size(0)) if getattr(trainable, "watched_inputs", None) is not None else 0
        noise = share_noise(watched_before, held_rows) if watched_before is not None else None
        start = snapshot(pair.pair) if noise is not None else None
        # Intention (Andrew, 2026-11-27 22:51; eye/live_best.py): a pair already alive is given the lab's proven
        # settings here - AFTER it was copied above - so this training is their trial: if the held-back share falls
        # the copy goes back and the old settings with it. Only a pair that can be judged (it was copied) is offered
        # them. With nothing proven, or nothing new for this pair, this does nothing.
        live_offer = None
        if start is not None and home is not None:
            from .live_best import offer
            try:
                live_offer = offer(home, pair.pair)
            except Exception as exc:  # noqa: BLE001 - fault: ok settings that cannot be set must never stop a training; it is said in the log
                logging.getLogger(__name__).warning("live best: %s could not be offered the lab's settings: %s: %s", name, type(exc).__name__, exc)
        best_read, best_state, best_round = watched_before, start, 0
        rounds = []
        prior = self.knowledge.get(name)
        try:
            while True:
                clock.into("fitting")
                knowledge = Tensegrity(most).run(trainable, prior)
                rounds.append(knowledge)
                prior = knowledge
                clock.into("held_reading")
                read = self._watched_reading(trainable) if noise is not None else None
                if read is not None and best_read is not None and read > best_read:
                    best_read, best_state, best_round = read, snapshot(pair.pair), len(rounds)
                held_stopped = read is not None and best_round < len(rounds)
                # Intention: rounds go on until the set is answered right (the
                # desired goal), or a round finds no plan better than staying
                # as it was, or the caller's own limit on rounds is reached —
                # or (2026-11-01) a round did not raise the held-back share.
                if (trainable.all_right() or knowledge["chosen"].startswith("none")
                        or (limit and len(rounds) >= limit) or held_stopped):
                    break
        except TrainingBudgetExpired:
            # Tensegrity restores the interrupted round's starting point. Finish measuring
            # completed rounds as usual. The caller falls back to a block only if none finished.
            if not rounds:
                raise
        knowledge = dict(rounds[-1], rounds=len(rounds), goal_before=rounds[0]["goal_before"],
                         loss_before=rounds[0]["loss_before"], right_before=rounds[0]["right_before"],
                         maps=[r["map"] for r in rounds])
        clock.into("held_reading")
        watched_after = self._watched_reading(trainable)
        clock.into("after")
        gate = "unmeasured"
        # Intention (BUILD_LOG 2658): the numbers the gate compares, kept to say its reason from them.
        compared = (best_read, watched_after, share_noise(best_read, held_rows) if best_read is not None else None)
        if noise is not None and watched_after is not None:
            gate = "kept"
            if best_read is not None and worse(best_read, watched_after, compared[2]):
                if restore(pair.pair, best_state):
                    gate = "rolled_back" if best_round == 0 else f"kept_round_{best_round}"
                    knowledge["watched_right_tried"] = watched_after
                    watched_after = self._watched_reading(trainable)
                else:
                    gate = "kept (could not restore)"
        knowledge["held_out_gate"], knowledge["held_out_noise"] = gate, noise
        from .keep_if_better import said_why
        knowledge["held_out_why"] = said_why(gate, compared[0], compared[1], compared[2], held_rows)
        if live_offer is not None:
            from .live_best import settle
            knowledge["live_best"] = settle(home, live_offer, gate)     # also a line in lab_best_live.jsonl
        knowledge["watched_right_before"], knowledge["watched_right_after"] = watched_before, watched_after
        knowledge["keep"] = self._worth_keeping(len(pieces), of_piece, knowledge)
        knowledge["pieces"] = self._teaching(len(pieces), of_piece, knowledge)
        for taken, is_it in pieces:
            if is_it:
                self.concept_activation.learn(self.first_state(taken).reshape(1, -1), [name])
        # Intention: what the Eye keeps of the round is the map read back —
        # what each example's training did to the whole set and to the
        # held-back pieces, and how far training together differed from
        # training alone — not only the score it ended on.
        self.knowledge[name] = {k: knowledge[k] for k in
                                ("examples", "watched", "clear_at", "chosen", "goal_before", "goal_after",
                                 "loss_before", "loss_after", "right_before", "right_after", "rounds",
                                 "re_planned", "level_best", "keep")}
        # Intention: WHAT THE ROUND MEASURED, NOT EVERY MEASUREMENT (#128).
        # The field kept every trial's loss for every example: 1,268 measured
        # units for one part, 118 MB of one part's map, 322 MB of maps.json
        # rewritten on every save and carried inside eye.pt as well. The
        # numbers a person or the WARP reads are how much was tried, on how
        # many examples, and how far training together differed from training
        # alone; the raw losses are the working of the round that has just
        # ended, and they are not carried.
        self.knowledge[name]["maps"] = [
            {"tried": round_of.get("tried"), "examples": round_of.get("examples"),
             "trials": round_of.get("trials"), "measured": len(round_of.get("measured") or []),
             "together_differs": round_of.get("together_differs")}
            for round_of in knowledge["maps"]]
        self.growth.record("tensegrity", name, f"{knowledge['examples']} examples, {knowledge['watched']} "
                           f"watched; kept {knowledge['chosen']}; right {knowledge['right_before']:.3g} -> "
                           f"{knowledge['right_after']:.3g}; distance to the goal "
                           f"{knowledge['goal_before']:.4g} -> {knowledge['goal_after']:.4g}")
        return knowledge

    @staticmethod
    def _watched_reading(trainable) -> float | None:
        """Intention: the watched share right, or None when there is none or it cannot be read (never stops training)."""
        try:
            return trainable.watched_right()
        except Exception as exc:  # noqa: BLE001 — a reading beside the training, never its reason to fail
            logging.getLogger(__name__).warning("watched reading: %s: %s", type(exc).__name__, exc)
            return None

    def _watched_trainable(self, name: str):
        """Intention: the concept's held-back pieces as a set to read (never to train), or None with none held."""
        from ..pairs import targets
        from .tensegrity import PairTrainable
        held = self.held_once(name)
        if not held:
            return None
        pair = self.concepts.pairs[name]
        rows, labels = [], []
        for taken, is_it in held:
            x = self.piece_rows(taken)
            rows.append(x)
            labels += [0 if is_it else 1] * x.size(0)
        inputs = pair.seen(torch.cat([r.to(rows[0].device) for r in rows]))
        spreads = targets.normal(torch.tensor(labels), 2)
        return PairTrainable(pair.pair, inputs[:0], spreads[:0], inputs, spreads)

    @staticmethod
    def _worth_keeping(given: int, of_piece: list, knowledge: dict) -> list:
        """Which of the given pieces the map says are still worth training on.

        Intention: the map says what training each example did to the whole.
        A piece is kept while training it helps the others (its training
        lowered the rest of the set's loss), or while it is still answered
        wrong, its training does the others no harm, and its training was
        measured to lower its own loss — so it can still be learned. A piece
        answered right that helps nothing, a piece whose training only hurts
        the others, and a wrong piece its own training does not move are let
        go. So a set keeps what still teaches, and no count is set on how
        big it may be. (Measured 2026-09-20: without the last rule, pieces
        that could not be learned stayed for ever, and every round measured
        a bigger set than the one before.)
        """
        from .tensegrity.objective import undecided
        point = undecided(2)
        final = knowledge["final"]
        others = {e["example"]: e["on_others"] for e in knowledge["map"]["examples"]}
        own = {e["example"]: e["own"] for e in knowledge["map"]["examples"]}
        keep = []
        for p in range(int(given)):
            right, pull = Eye._piece_measure(p, of_piece, final, others, point)
            _, itself = Eye._piece_measure(p, of_piece, final, own, point)
            keep.append(bool(pull < 0.0 or (not right and pull <= 0.0 and itself < 0.0)))
        return keep

    @staticmethod
    def _piece_measure(p: int, of_piece: list, final: list, others: dict, point: float) -> tuple:
        """Intention: one given piece, from the map — whether all its rows end answered right, and what training it does to the rest of the set on average (below nought helps)."""
        where = [i for i, q in enumerate(of_piece) if q == p]
        right = all(final[i] < point for i in where)
        pull = sum(others.get(i, 0.0) for i in where) / max(len(where), 1)
        return right, pull

    @staticmethod
    def _teaching(given: int, of_piece: list, knowledge: dict) -> list:
        """How well each given piece teaches its concept, from the map: right, teaches, and its loss after.

        Intention: `teaches` is how much training the piece lowers the rest
        of the set's loss (the negative of its pull) — what the chat's
        teaching ledger keeps for whoever made the piece.
        """
        from .tensegrity.objective import undecided
        others = {e["example"]: e["on_others"] for e in knowledge["map"]["examples"]}
        out = []
        for p in range(int(given)):
            right, pull = Eye._piece_measure(p, of_piece, knowledge["final"], others, undecided(2))
            where = [i for i, q in enumerate(of_piece) if q == p]
            loss = sum(knowledge["final"][i] for i in where) / max(len(where), 1)
            out.append({"right": bool(right), "teaches": -float(pull), "loss": float(loss)})
        return out

    def block_set(self, name: str, pieces: list, made: int = 0) -> dict:
        """A concept's set taught as one weighted block, said the way `train_set` says what it did.

        Intention (build log 250): when the tensegrity map runs out of the
        time it was given before its first trial, the turn still teaches —
        the set, with `made` of each kind of made data for each piece that
        is the concept, as a weighted block until its mistake stops falling
        (eye/concept_blocks.py). Every piece is kept (nothing was measured
        that would let one go).
        """
        from .concept_blocks import fitted_block
        name = self.named(name)
        everything = list(pieces)
        if made:
            for taken, is_it in pieces:
                if is_it:
                    everything += self.made_from(taken, made)
        # Intention (Andrew, 2026-11-01; the area held_out_delta): the block is read on the held-back pieces too,
        # before and after, as train_set is — out of time is not out of measuring.
        try:
            watched = self._watched_trainable(name)
        except Exception as exc:  # noqa: BLE001 — a reading beside the training, never its reason to fail
            logging.getLogger(__name__).warning("watched reading: %s: %s", type(exc).__name__, exc)
            watched = None
        watched_before = self._watched_reading(watched) if watched is not None else None
        # Intention (Andrew, 2026-11-01; eye/keep_if_better.py): the block is kept only if the held-back share has
        # not fallen past its own noise; else the pair goes back to how it was.
        from .keep_if_better import restore, share_noise, snapshot, worse
        rows = int(watched.watched_inputs.size(0)) if watched is not None else 0
        noise = share_noise(watched_before, rows) if watched_before is not None else None
        pair = self.concepts.pairs[name].pair
        start = snapshot(pair) if noise is not None else None
        did = fitted_block(self, name, [(self.lesson(taken), bool(is_it)) for taken, is_it in everything])
        mistakes = did["mistakes"][:len(pieces)]
        watched_after = self._watched_reading(watched) if watched is not None else None
        gate, tried = "unmeasured", None
        compared_after = watched_after
        if noise is not None and watched_after is not None:
            gate = "kept"
            if worse(watched_before, watched_after, noise):
                if restore(pair, start):
                    gate, tried, watched_after = "rolled_back", watched_after, self._watched_reading(watched)
                else:
                    gate = "kept (could not restore)"
        from .keep_if_better import said_why
        return {"concept": name, "examples": len(pieces),
                # Intention (BUILD_LOG 2658): the gate's reason, from the numbers it compared.
                "held_out_why": said_why(gate, watched_before, compared_after, noise, rows),
                "watched": rows,
                "watched_right_before": watched_before,
                "watched_right_after": watched_after,
                "watched_right_tried": tried, "held_out_gate": gate, "held_out_noise": noise,
                "chosen": "a weighted block (out of time)",
                "goal_before": did.get("before"), "goal_after": did.get("after"),
                "right_before": did["right_before"], "right_after": did["right_after"],
                "map": {"together_differs": 0.0}, "keep": [True] * len(pieces),
                "pieces": [{"loss": float(m)} for m in mistakes], "rounds": 0, "block": did}

    def learn_raw(self, name: str, taken: Taken, by: str, made: int = RAW_MADE, most: int = 0,
                  limit: int = 0, seconds: float = 0.0) -> dict:
        """Raw concept training: one raw example of a concept, plus synthetic data, by tensegrity training.

        Intention: a name the Eye has no concept for becomes a synthetic pair
        first (a token given with no concept), then it learns from the raw
        example, its variations, void and near misses.
        """
        name = self.named(name)
        if name not in self.concepts.pairs:
            pair = self.concepts.add_synthetic(name, by)
            self.concept_activation.join(pair.name)
            self.growth.record("synthetic", pair.name, f"raw example given by {by} with no concept")
        # Intention (2026-10-09, fix 4.9, check C6): `seconds` is the time the
        # caller's turn has for it (0: no limit, as before). Out of time in the
        # map, it is taught as one weighted block instead, as the holders are
        # (build log 250), so the turn still teaches.
        from .tensegrity.trainable import TrainingBudgetExpired
        try:
            return self.train_set(name, [(taken, True)], made=made, most=most, limit=limit, seconds=seconds)
        except TrainingBudgetExpired:
            return self.block_set(name, [(taken, True)], made=made)

    # -- training hooks ---------------------------------------------------------

    def _through_head(self, taken: Taken, reality: bool = False, quiet: bool = True) -> Taken:
        """Intention (BUILD_LOG 816): the piece through the picture head (itself unless it is a picture a passed kind fires
        on); with `reality` (BUILD_LOG 820) also read by the head into its record, and unless `quiet` what it could not
        tell kept to learn from."""
        head = getattr(self, "picture_head", None)
        return head.through(self, taken, reality=reality, quiet=quiet) if head is not None else taken

    def lesson(self, taken: Taken, shown_as_is: bool = False) -> dict:
        """What every lesson on this piece reads: its first looks in the shared space, with the tags it carries, and its state.

        Intention (BUILD_LOG 816): a picture is read as the picture head makes it true, unless `shown_as_is` (the
        picture exactly as it was shown).

        Intention (Andrew, 2026-10-02: "one would be enough"): it depends
        only on the piece, not on the concept being taught, so a piece taught
        to many concepts is read once and the reading handed to each
        (`teach(..., ready=)`). Nothing in it learns, so sharing it changes
        no lesson.

        Intention (BUILD_LOG 2623): inside an open SidesOnce it is made once per piece and handed out again.
        """
        from .sides_read_once import made_once
        return made_once(taken, "lesson_as_is" if shown_as_is else "lesson",
                         lambda piece: self._lesson(piece, shown_as_is))

    def _lesson(self, taken: Taken, shown_as_is: bool = False) -> dict:
        """Intention: the reading of `lesson`, made now."""
        if not shown_as_is:
            taken = self._through_head(taken)
        sides = sides_of(taken)
        looks = first_looks(sides)
        first = len(looks)
        # Intention (Andrew, 2026-10-03 and 2026-10-25: "full size color
        # pictures"; BUILD_LOG 640): a picture's lesson reads every level of
        # its data, every colour, down to single pixels at its full size, not
        # only the whole picture's first 8x8 look. Pictures only — text and
        # web lessons are unchanged.
        if getattr(taken, "modality", "") == "picture":
            from .ladder.levels_down import levels_down
            looks = looks + levels_down([look for look in looks if look.side == "data"],
                                        sides["data"].shape)
        adapted, _ = self.concept_cycle.read_looks(sides, looks)
        empty = self.token_layer(taken, sides)[0]
        inputs = torch.cat([adapted, looks_seen(empty, looks, lambda look: sides[look.side].shape, adapted.device)], dim=1)
        # Intention (BUILD_LOG 2945): the state an activation node is taught on is the state it is asked on. A look's
        # first cycle reads every first look of the piece, its data and its metadata (concept_cycle.run); taught
        # on the data looks alone, a node learned a state no look ever shows it.
        state = self.concept_cycle.state(adapted[:first], empty, [])
        return {"inputs": inputs.detach(), "looks": len(looks), "state": state.detach().reshape(1, -1)}

    def teach(self, name: str, taken: Taken, is_it: bool, holdable: bool = False, rate: float = 1.0,
              ready: dict | None = None) -> dict:
        """One piece taught to one concept: it is this concept, or it is not.

        Intention: the concept pair learns every channel's whole look of
        both sides — the data, and its metadata, since the Eye looks at both
        and a concept must learn what the metadata does and does not tell it.
        When it is the concept, the activation layer learns that this piece's
        state activates it. (Landing heads on shared concepts is its own
        stage, `training.align_heads`: taught here on positives alone it
        pulled every piece to one place — measured 2026-09-19.) With
        `holdable` (pieces from the machine, never a person's word), every
        fifth piece is held back for measuring instead. `rate` is how many
        trains this lesson stands for (a weight on it).
        """
        name = self.named(name)
        self._take_refined(name)
        count = self.taught.get(name, 0) + 1
        self.taught[name] = count
        if holdable and count % HOLD_EVERY == 0:
            # Intention (BUILD_LOG 2676): past the cap the oldest held piece is kept (held_retired.py), never dropped.
            from .held_retired import HeldRetired
            HeldRetired.hold(self, name, (taken, bool(is_it)), HELD_PIECES)
            return {"held back": True}
        read = ready if ready is not None else self.lesson(taken)
        # Intention (Andrew, muse-463; BUILD_LOG 589): its subnetwork is held still while it learns.
        from .subnetwork_hold import SubnetworkHold
        with SubnetworkHold(self, name):
            said = {"concept": self.concepts.pairs[name].learn(read["inputs"], [bool(is_it)] * read["looks"], rate)}
        if is_it:
            said["activation"] = self.concept_activation.learn(read["state"], [name])
        elif hasattr(self.concept_activation, "refuse"):
            # Intention (BUILD_LOG 2253): a detached node has no "rest" to lose to, so it is told "no" where its pair
            # is not - the old layer learned that through the share it split; a node must be taught it.
            said["activation"] = self.concept_activation.refuse(read["state"], [name])
        return said

    def small_pairs(self) -> list:
        """Intention: the Eye's smaller networks — concept, hidden and synthetic pairs, the adapters, the activation layers and the meta pairs; everything but the master and the action side."""
        out = [c.pair for c in self.concepts.pairs.values()]
        out += [a.pair for a in self.adapters.pairs.values()]
        out += [layer.pair for layer in (self.concept_activation, self.action_activation) if layer.pair is not None]
        out += list(self.meta.pairs.values())
        return out

    def freeze_small(self, frozen: bool = True) -> int:
        """Hold the smaller networks still, so only the master and the action pairs learn.

        Intention (Andrew, 2026-10-01): "there should be a freezing of the
        smaller networks and have just the master train with the action
        network pairs to avoid that risk" — the risk being that the small
        pairs, taught alone, are changed by what the connection layer adds.
        Kept in the settings, so a saved Eye comes back the same way. A pair
        made while frozen (a new concept) is left free to learn.
        """
        self.settings["small_frozen"] = 1.0 if frozen else 0.0
        pairs = self.small_pairs()
        for pair in pairs:
            pair.frozen = bool(frozen)
        return len(pairs)

    def teach_rows(self, name: str, rows: torch.Tensor, is_it: list, weights: list = None) -> dict:
        """A concept taught on rows already read (`piece_rows`), all in one step.

        Intention: for callers that keep a small set and teach it together —
        a pair learns to tell things apart from a batch that holds both, and
        barely at all from one example at a time (measured 2026-09-19: one
        record a step left a decision at 50/50 after 100 outcomes; the same
        two records in one step were told apart in 60).
        """
        name = self.named(name)
        self._take_refined(name)
        pair = self.concepts.pairs[name]
        base = [1.0] * len(is_it) if weights is None else [float(x) for x in weights]
        # Intention (2026-11-07, design/plans/POPNET_REVIEW_2026-11-07.md 2-4): one row in HOLD_EVERY of EACH SIDE is
        # held back - the same rows every step, by their place in the set - and the pair is judged on those; the
        # taught rows' weights give each side half, so a class of 19 "is" rows against 173 "is not" is not taught
        # to say "not" (as concept_blocks.py already does for its blocks).
        held, taught = [], []
        count = {True: 0, False: 0}
        for i, it in enumerate(is_it):
            side = bool(it)
            (held if count[side] % HOLD_EVERY == HOLD_EVERY - 1 else taught).append(i)
            count[side] += 1
        seen = pair.seen(rows)
        labels = [IS if bool(is_it[i]) else IS_NOT for i in taught]
        pos = sum(base[i] for i in taught if is_it[i])
        neg = sum(base[i] for i in taught if not is_it[i])
        total = pos + neg
        w = torch.tensor([float(base[i] * total / (2.0 * (pos if is_it[i] else neg))) if (pos if is_it[i] else neg) > 0 else 0.0
                          for i in taught])
        # Intention (Andrew, muse-463; BUILD_LOG 589): its subnetwork is held still while it learns.
        from .subnetwork_hold import SubnetworkHold
        with SubnetworkHold(self, name):
            if held:
                pair.pair.hold_rows(seen[held], [IS if bool(is_it[i]) else IS_NOT for i in held])
            said = pair.pair.learn(seen[taught], labels, weights=w, holdable=[False] * len(taught))
        return dict(said or {}, held=len(held), taught=len(taught))

    def hold(self, name: str, taken: Taken, is_it: bool) -> None:
        """Intention: a machine piece held back from a concept for measuring (never a person's word)."""
        # Intention (BUILD_LOG 2676): past the cap the oldest held piece is kept (held_retired.py), never dropped.
        from .held_retired import HeldRetired
        HeldRetired.hold(self, self.named(name), (taken, bool(is_it)), HELD_PIECES)

    def teach_action(self, name: str, seen: Seen, choice: str, again: int = 0) -> dict:
        """One action taught: after this master answer, with nothing yet done, this is the choice.

        Intention: choosing rest teaches it to do nothing; any other choice
        also teaches the action side's layer to activate it.
        """
        # Intention (BUILD_LOG 2279): the order that worked on this look, for the master to build again - the
        # concepts that fired on it, in the order they fired, then this action.
        fired = list(dict.fromkeys(n for c in seen.cycles for n in c.get("fired", []) if n in self.concepts.pairs))
        return self.teach_action_on(name, seen.master, choice, before=fired, again=again)

    def company_steps(self, name: str, master: torch.Tensor) -> list:
        """The actions of an action's group that load before it, taken now as they would have been.

        Intention: THE SAME FOR THE ACTION SIDE (Andrew, 2026-09-26). An
        action taught alone is given what comes before it in the master's
        cascades: the other actions of its smallest group in the action
        hierarchy that load before it (relations/order.py), in load order,
        each choosing as it would, on what the ones before it chose.
        """
        group = self.action_hierarchy.company([name])
        order = self.action_relations.order
        before = order.of()

        def first(other: str) -> float:
            """Intention: how surely `other` loads before `name` (0 when unknown)."""
            if other in order.index and name in order.index:
                return float(before[order.index[other], order.index[name]])
            return 0.0
        steps = []
        for other in sorted((o for o in group if o in self.actions.pairs and first(o) > 0.0), key=lambda o: -first(o)):
            picked, strength = self.actions.pairs[other].choose(
                torch.cat([master, self.action_cycle.taken_vector(steps).to(master.device)]))
            if picked != REST and strength > 0.0:
                steps.append({"action": other, "choice": picked, "strength": strength})
        return steps

    def teach_action_on(self, name: str, master: torch.Tensor, choice: str, before: list = (),
                        again: int = 0) -> dict:
        """Intention: the same, from a master answer alone — how an action met by need is taught the answers it missed, with what its group takes before it in the master.
        `again` (BUILD_LOG 2384): more steps of the action pair alone on this same state, so a seldom choice is taught
        as often as rest; the activation layer and the order are taught once."""
        action = self.actions.pairs[name]
        inputs = torch.cat([master, self.action_cycle.taken_vector(
            self.company_steps(name, master)).to(master.device)]).reshape(1, -1)
        said = {"action": action.learn(inputs, [choice])}
        if again > 0:
            said["again"] = action.learn_again(inputs, [choice], again)
        if str(choice) != REST:
            state = self.action_cycle.state(master, [], [])
            said["activation"] = self.action_activation.learn(state.reshape(1, -1), [name])
            # Intention (BUILD_LOG 2279): the master's order learns where this action goes (`before`: what went first).
            said["order"] = self.teach_order(master, list(before) + [name])
        return said

    # -- growing, needs and making things --------------------------------------

    def grow(self, seconds: float = 0.0) -> list:
        """Intention: one round of growth (retire, merge, meta settings), each through the creation cycle (growing.py); `seconds` is what the holders' training has (#121)."""
        from .growing import grow
        return grow(self, seconds)

    def record_outside_action(self, seen: Seen, what: str, by: str) -> None:
        """Intention: after this conclusion, `by` had to do `what` — the Eye did not; recurring ones are proposed as needs."""
        self.needs.record(seen.master, what, by)

    def needed_actions(self) -> list:
        """Intention: needs that keep coming back and that no action pair meets."""
        return self.needs.proposals(set(self.actions.pairs))

    def approve_need(self, what: str, choices: list, choice: str, by: str, effect=None):
        """A person says yes to a proposed need: the action is made and taught the answers it missed.

        Intention: an action that touches the world is only made with a
        person's yes (authorised); `choice` is what it should have chosen
        after each recorded answer. The need is then met and let go.
        """
        action = self.need_action(what, choices, effect)
        for master in self.needs.answers_for(what):
            self.teach_action_on(action.name, master, choice)
        self.needs.met(what)
        self.growth.record("action", action.name, f"need approved by {by}")
        return action

    def produce(self, prompt: Taken, action: str, most: int) -> list:
        """Intention: output made step by step by one action pair (producer.py); `most` is the caller's own limit."""
        from .producer import produce
        return produce(self, prompt, action, most)

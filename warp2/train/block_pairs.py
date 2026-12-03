# WARP3/warp2/train/block_pairs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/block_pairs.py
#  Used by   : warp2/work/side/shared.py (Shared.pairs), warp2/work/side/pairs.py,
#              warp2/train/tests/test_block_pairs.py.
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (EyeBook — each domain is
#              a part of the WARP's one Eye), projects/behemoth_eye/pairs/
#              fronts.py (flat_features, VECTOR),
#              warp2/train/training_blocks.py (the blocks),
#              warp2/train/refined_sampling.py (RefinedDistributionSampler),
#              warp2/util.py (atomic_write_bytes); torch; (stdlib) json, pathlib.
#  Description:
#    Teaches the Eye from the training blocks. Each domain is a part of the
#    WARP's one Eye with two classes: what the block holds up as right, and
#    what it holds up as wrong. Every block is taught once, in order, then
#    the walk goes round again; the Eye as a whole sees every block too.
#    Refined distribution sampling draws minimal, non-repetitive swaths
#    balanced across types and levels, updating movement scores.
#    KEPT AS IT GOES (2026-11-08, BUILD_LOG 1453): the Eye is saved after
#    each domain is taught, when a save is due by its own measured cost
#    (eye/save_pace.py), so a turn that is stopped part way keeps what it
#    had already taught.
#    A DOMAIN IS NOT STARTED ONCE THE TURN IS OVER (2026-11-10, BUILD_LOG
#    1500): the domains the turn did not reach are not marked as taught.
#  User intention (Andrew, 2026-09-19):
#    This replaces the Eye and Master co-training. "rip all the eye parts
#    out ... replace it by positive and negative popup networks (one trained
#    normally and one trained on the inverse.) For every task and one pair
#    trained on everything." Then: "get the eye in place of the pop network
#    in all places where the master is the entire eye and all the rest are
#    just parts."
#    Andrew, 2026-09-26: "We need to build out a system that refines the
#    training down to what is useful for improvement. This should take the
#    current estamate of improvement and the training data should get a tag
#    that is updated that has the history of training that can be used to
#    give a score of sorts of how much the data moves things and what it
#    moves. This should give a sign of repetive data to where we can take a
#    swaft of all of the training types and levels with a tested distribution
#    that we can gather over time by random sampeling to where we can use the
#    least amount to get the most stable and improveing training."
# ============================================================================
"""Training blocks into pairs of pop networks, one domain per task."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from warp2.settings import number
from warp2.train.refined_sampling import RefinedDistributionSampler
from warp2.util import atomic_write_bytes

# Intention: how many blocks one turn teaches. Each block is two examples.
BLOCKS_PER_TURN = number("WARP3_BLOCKS_PER_TURN", 16, minimum=1)

# Intention: the two classes every block task answers in.
RIGHT, WRONG = "right", "wrong"


@dataclass
class PairsReceipt:
    """What one turn taught, in the words a person would read."""

    blocks: int
    pairs: int
    domains: list
    checked: dict
    walked_to: int
    of: int

    def as_dict(self) -> dict:
        """Intention: plain data for the journal."""
        return asdict(self)


def _side(block, which: str) -> list:
    """One side of a block — its right or its wrong — as tags for the Eye's web.

    Intention: the block's own features go with both sides, because they say
    what the block is about; only the side itself differs. A side that is a
    record becomes named numbers, each a tag; a side that is just words is
    one tag that says them, so the Eye reads its words as tokens joined in
    order (the web head), not as "said=word" numbers.
    """
    from projects.behemoth_eye.pairs.fronts import flat_features
    side = getattr(block, which)
    features = flat_features(side, which) if isinstance(side, dict) else {}
    features.update({f"about.{k}": float(v) for k, v in (block.features or {}).items()
                     if isinstance(v, (int, float))})
    features[f"domain={block.domain}"] = 1.0
    tags = [{"name": name, "weight": float(value), "holds": []} for name, value in features.items()]
    if not isinstance(side, dict):
        tags.append({"name": which, "weight": 1.0, "says": str(side), "holds": []})
    return tags


class BlockPairs:
    """Walks the training blocks and teaches each domain's pair."""

    def __init__(self, state_dir, ingestor) -> None:
        """Intention: the walk's place is kept beside the pairs, so a restart carries on."""
        self.state = Path(state_dir)
        self.ingestor = ingestor
        self.place_file = self.state / "models" / "pairs" / "blocks_walked.json"
        store = getattr(ingestor, "store", None)
        self.sampler = RefinedDistributionSampler(store=store)

    def _evidence(self):
        """Intention: the evidence store the answer blocks' digests name (warp2/record/evidence.py); None when there
        is none to read."""
        try:
            from warp2.record.evidence import Evidence
            from warp2.store.store import store_home
            return Evidence(store_home(self.state) / "evidence")
        except Exception:  # noqa: BLE001 — no evidence store is no words, not a stop
            return None

    @property
    def book(self):
        """Intention: the one Eye, looked up each time rather than held — so
        when the card is freed for training (warp2/models/free_card.py) no
        long-lived handle keeps the Eye on it; the lookup is one dict read."""
        from projects.behemoth_eye.eye.warp_eye import EyeBook
        return EyeBook(self.state)

    def _place(self) -> int:
        """Intention: how far the walk got; a missing or torn file starts it again."""
        try:
            return int(json.loads(self.place_file.read_text(encoding="utf-8"))["at"])
        except (OSError, ValueError, KeyError, TypeError):
            return 0

    def train_step(self, limit: int = 0) -> PairsReceipt:
        """Teach the next blocks in order, each domain to its own pair.

        Intention: every block once, then round again — not the same few
        "mains" every turn. The weight a block carries is how much it counts.
        Uses RefinedDistributionSampler to pull a balanced swath across types
        and levels, prioritizing blocks with high movement score and filtering
        repetitive data. Post-training, updates block history tags and KG store facts.
        The three parts (choose, teach, note) are the same here as in a child
        process (warp2/work/side/pairs_child.py), where the teaching runs.
        """
        chosen, by_domain, walked, of = self.choose(limit)
        checked = self.teach(by_domain)
        return self.note(chosen, by_domain, checked, walked, of)

    def choose(self, limit: int = 0) -> tuple:
        """(chosen blocks, {domain: (tags, labels, weights)}, where the walk gets to, how many blocks there are).

        Intention (Andrew, 2026-11-08 15:39: the program must not take the machine's whole memory): what is taught
        is chosen in the runner, which holds the blocks and the store; the rows are plain values, so the teaching can
        go to a child process whose memory ends with it.
        """
        count = int(limit or BLOCKS_PER_TURN)
        window = max(count * 8, 128)
        if hasattr(self.ingestor, "pull_from_kg"):
            blocks = self.ingestor.pull_from_kg(limit=window)
        else:
            blocks = self.ingestor.load_blocks(limit=window)
        at = self._place() % max(1, len(blocks)) if blocks else 0
        if blocks:
            chosen = self.sampler.sample_swath(blocks, count=count)
        else:
            chosen = []
        by_domain: dict = {}
        # Intention (BUILD_LOG 931): the real words and the grade as the label (warp2/train/block_sides.py).
        from warp2.train.block_sides import sides
        evidence = self._evidence()
        store = getattr(self.ingestor, "store", None)
        ctx = None
        if store is not None:
            from warp2.store.context import Context
            ctx = Context(store)
        for block in chosen:
            rows = by_domain.setdefault(str(block.domain or "general"), ([], [], []))
            context_tags = []
            if ctx is not None and getattr(block, "subject", None):
                from warp2.tags.dehydrate import as_formed
                sliced = ctx.slice(str(block.subject), budget=8, config={"terms": 0})
                context_tags = as_formed(sliced["items"])
            for tags, label, weight in sides(block, evidence, context_tags=context_tags):
                rows[0].append(tags)
                rows[1].append(label)
                rows[2].append(weight)
        by_domain = {d: rows for d, rows in by_domain.items() if rows[0]}
        return chosen, by_domain, at + len(chosen), len(blocks)

    def teach(self, by_domain: dict) -> dict:
        """Each domain's rows taught to its part of the Eye, the Eye saved; how each part does on what it held back.

        Intention: only the Eye is used here (`book`, the Eye of the state folder), so this runs the same in the
        runner or in a child process (a BlockPairs made there with no ingestor).
        """
        from projects.behemoth_eye.pairs.fronts import VECTOR
        book = self.book
        taught: list = []
        lessons: dict = {}
        for domain, (vectors, labels, weights) in sorted(by_domain.items()):
            # Intention (Andrew, 2026-11-10 17:10: "Put it in everywhere"; BUILD_LOG 1500): A DOMAIN IS NOT STARTED
            # ONCE THE TURN IS OVER. Its blocks keep their place in the walk's history (`note` marks only what was
            # taught), so they come round again. The first domain is always taught - a turn does some work.
            if taught and self._turn_is_over():
                break
            taught.append(domain)
            said = book.learn(f"blocks: {domain}", list(vectors), labels,
                              [RIGHT, WRONG], VECTOR, weights=weights)
            lessons[domain] = (said or {}).get("task") or {}
            # Intention (Andrew, 2026-11-08 20:24: "Make sure when it stops training that it keeps the training it had
            # already done"; BUILD_LOG 1453): saved after each domain when a save is due - a turn stopped part way (its
            # deadline, a restart, the machine reset) keeps every domain saved before it. Paced by the save's own
            # measured cost, so it costs no more than saving already does.
            book.save()
        # Intention (2026-11-22): each domain's check, with what its lesson did (steps, their seconds, rows) beside it
        # (EyePart.learn), so a part held at one answer can be seen to get too few steps.
        return {domain: dict(book.pair(f"blocks: {domain}", [RIGHT, WRONG], VECTOR).check(),
                             lesson=lessons.get(domain, {})) for domain in taught}

    @staticmethod
    def _turn_is_over() -> bool:
        """Intention: whether the turn this teaching runs inside has ended; no turn open is never over."""
        from projects.behemoth_eye.eye.turn_clock import current, over
        return over(current())

    def note(self, chosen: list, by_domain: dict, checked: dict, walked: int, of: int) -> PairsReceipt:
        """Where the walk got to, and each taught block's history tag; what the turn taught.

        Intention: after the teaching, wherever it ran — the walk moves on and the blocks' tags say how much they moved
        things only once the Eye has learned them.
        """
        self.place_file.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_bytes(self.place_file, json.dumps({"at": walked}).encode("utf-8"))
        # Intention: update training history tags with movement score and saturation detection
        for block in chosen:
            # Intention (BUILD_LOG 1500): a block whose domain the turn did not reach was not taught, so its history
            # is left as it was.
            if checked and str(block.domain or "general") not in checked:
                continue
            domain_res = checked.get(str(block.domain or "general"), {})
            normal_check = domain_res.get("normal", {}) if isinstance(domain_res, dict) else {}
            accuracy = float(normal_check.get("accuracy", 0.5)) if isinstance(normal_check, dict) else 0.5
            movement_mag = max(0.01, float(block.weight) * accuracy)
            gain = max(0.0, accuracy)
            moved_concepts = [block.subject] if getattr(block, "subject", None) else []
            if hasattr(block, "modalities") and block.modalities:
                for m in block.modalities:
                    if m not in moved_concepts:
                        moved_concepts.append(m)
            self.sampler.update_block_history(
                block=block,
                movement_magnitude=movement_mag,
                moved_concepts=moved_concepts,
                gain=gain,
            )

        reached = sorted(d for d in by_domain if not checked or d in checked)
        return PairsReceipt(blocks=len(chosen), pairs=len(reached) + (1 if reached else 0),
                            domains=reached, checked=checked,
                            walked_to=walked, of=of)

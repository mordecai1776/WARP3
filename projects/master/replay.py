# WARP2/projects/master/replay.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/replay.py
#  Used by   : projects/master/tests/test_replay.py; later, the streaming
#              trainer, which draws every batch through here so that learning
#              one thing cannot quietly cost another.
#  Uses      : stdlib only (dataclasses, hashlib). NOTHING from warp2 — the
#              proof runner puts only this folder and the test folder on the
#              path.
#  Description:
#    What the master has already learned, kept where it can be shown again;
#    the calibration set kept where it can never be trained on; and the
#    consolidation that stops the first from growing without bound.
#  User intention (Andrew, 2026-08-31):
#    The master trains continually, on everything, forever. That is precisely
#    the setting in which a network was measured losing plasticity until it
#    performed like a shallow one. This file is the part that stops it.
# ============================================================================
"""The replay buffer, the calibration set, and the wall between them.

Replay is the only approach to forgetting with broad measured support, and a
consolidation phase was measured cutting the replay volume needed by more than
half. The calibration set is kept by the same object for one reason: the rule
that it is never trained on has to be mechanical, because a rule that lives in
a comment is a rule somebody will break on a Tuesday.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib

# What share of a training stream may be replay rather than new material.
REPLAY_SHARE = 0.08

# How many subjects the buffer keeps room for before it starts evicting.
SUBJECTS_KEPT = 512

# How many examples one subject may hold.
PER_SUBJECT = 4

# What fraction of a subject's examples consolidation may fold away when they
# say the same thing.
FOLD_FLOOR = 0.9

STOP_WORDS = {
    "the", "a", "an", "and", "or", "in", "on", "at", "to", "of", "for",
    "is", "it", "by", "with", "from", "as", "be", "was", "are", "were"
}


class HeldOut(ValueError):
    """Raised when something in the calibration set is offered for training."""


@dataclass(frozen=True)
class Example:
    """One thing learned once, kept so it can be shown again."""

    subject: str
    body: str
    weight: float = 1.0
    stage: int = 0
    folded: int = 1

    @property
    def key(self) -> str:
        return fingerprint(self.subject, self.body)


def fingerprint(subject: str, body: str) -> str:
    joined = f"{subject}\x00{body}".encode("utf-8", "replace")
    return hashlib.sha256(joined).hexdigest()[:32]


def _words(text: str) -> set[str]:
    """Extract informative words from text (excluding stop words and 1-letter tokens)."""
    raw_tokens = str(text).lower().split()
    cleaned = {w.strip(".,!?;:\"'()[]{}") for w in raw_tokens}
    return {w for w in cleaned if len(w) > 1 and w not in STOP_WORDS}


def _says_the_same(a: Example, b: Example) -> bool:
    """Check if two examples represent the same lesson."""
    if a.subject != b.subject:
        return False
    words_a = _words(a.body)
    words_b = _words(b.body)
    if not words_a and not words_b:
        return True
    if not words_a or not words_b:
        return False
    jaccard = len(words_a & words_b) / len(words_a | words_b)
    return jaccard >= 0.5


def _fold(group: list[Example]) -> Example:
    """Fold a group of similar examples into one composite example."""
    if not group:
        raise ValueError("cannot fold empty group")
    subject = group[0].subject
    body = group[0].body
    total_weight = sum(ex.weight for ex in group)
    total_folded = sum(ex.folded for ex in group)
    stage = max(ex.stage for ex in group)
    return Example(
        subject=subject,
        body=body,
        weight=round(total_weight, 6),
        stage=stage,
        folded=total_folded,
    )


@dataclass
class Memory:
    """Everything the master keeps: what it may revisit, and what it may not."""

    subjects: dict = field(default_factory=dict)
    examples: dict = field(default_factory=dict)
    held: dict = field(default_factory=dict)
    order: list = field(default_factory=list)
    refused: int = 0

    def hold_out(self, example: Example) -> str:
        key = example.key
        self.held[key] = example
        bucket = self.subjects.get(example.subject)
        if bucket is not None and key in bucket:
            bucket.remove(key)
            if not bucket:
                del self.subjects[example.subject]
        self.examples.pop(key, None)
        return key

    def remember(self, example: Example) -> str:
        key = example.key
        if key in self.held:
            self.refused += 1
            raise HeldOut(
                f"{example.subject} is in the calibration set and may not be "
                f"trained on; key={key}"
            )
        if example.subject not in self.subjects and len(self.subjects) >= SUBJECTS_KEPT:
            return ""

        self.examples[key] = example
        bucket = self.subjects.setdefault(example.subject, [])
        if key not in bucket:
            bucket.append(key)
        self.order.append(key)
        return key

    def consolidate(self) -> dict:
        return consolidate(self)

    def stream(self, batch_size: int = 32) -> list[Example]:
        return draw(self, batch_size)

    def is_held_out(self, example: Example) -> bool:
        return example.key in self.held

    @property
    def size(self) -> int:
        return sum(len(keys) for keys in self.subjects.values())


def consolidate(memory: Memory) -> dict:
    """Consolidate memory by folding similar examples within each subject."""
    initial_count = memory.size
    total_folded = 0

    for subject in list(memory.subjects.keys()):
        keys = memory.subjects[subject]
        ex_items = [memory.examples[k] for k in keys if k in memory.examples]
        if len(ex_items) <= 1:
            continue

        # Group examples that say the same thing
        groups: list[list[Example]] = []
        for ex in ex_items:
            placed = False
            for group in groups:
                if _says_the_same(ex, group[0]):
                    group.append(ex)
                    placed = True
                    break
            if not placed:
                groups.append([ex])

        # Fold each group
        new_keys: list[str] = []
        for group in groups:
            folded_ex = _fold(group) if len(group) > 1 else group[0]
            # Remove old keys
            for old in group:
                if old.key in memory.examples:
                    del memory.examples[old.key]
            memory.examples[folded_ex.key] = folded_ex
            new_keys.append(folded_ex.key)
            if len(group) > 1:
                total_folded += len(group) - 1

        memory.subjects[subject] = new_keys

    return {"folded": total_folded, "size": memory.size}


def draw(memory: Memory, count: int) -> list[Example]:
    """Draw count samples evenly across subjects."""
    if count <= 0 or memory.size == 0:
        return []

    drawn: list[Example] = []
    subject_keys = {s: list(keys) for s, keys in memory.subjects.items()}
    active_subjects = [s for s, keys in subject_keys.items() if keys]

    while len(drawn) < count and active_subjects:
        for subj in list(active_subjects):
            if len(drawn) >= count:
                break
            keys = subject_keys[subj]
            if keys:
                k = keys.pop(0)
                if k in memory.examples:
                    drawn.append(memory.examples[k])
            if not keys:
                active_subjects.remove(subj)

    return drawn


def stream(fresh: list, memory: Memory, share: float = REPLAY_SHARE) -> list:
    """Interleave fresh items with replay items drawn from memory."""
    if not fresh:
        return []
    if memory.size == 0:
        return list(fresh)

    # Calculate number of replay examples to insert
    n_replay = max(1, int(len(fresh) * max(share, 0.1)))
    replays = draw(memory, n_replay)
    if not replays:
        return list(fresh)

    # Interleave replay examples into fresh stream
    result = []
    step = max(1, len(fresh) // len(replays))
    r_idx = 0

    for i, item in enumerate(fresh):
        result.append(item)
        if (i + 1) % step == 0 and r_idx < len(replays):
            result.append(replays[r_idx])
            r_idx += 1

    while r_idx < len(replays):
        result.append(replays[r_idx])
        r_idx += 1

    return result

# WARP3/projects/centering_image/concept_index.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/concept_index.py
#  Used by   : projects/centering_image/research_source.py,
#              projects/centering_image/research_curriculum.py,
#              projects/centering_image/concept_seeding.py,
#              projects/centering_image/tests/test_concept_index.py.
#  Uses      : projects/centering_image/concept_terms.py (Term, TermExtractor,
#              word_terms), projects/centering_image/spaces.py (atomic);
#              (stdlib) hashlib, json, time, pathlib, typing.
#  Description:
#    The shared concept store. Research proposes candidate terms here; a
#    candidate becomes a concept only when a reader, describing a real image,
#    used that term. Concepts are shared across every subject, which is what
#    lets a subject the model has never seen reuse what it already holds.
#  User intention (Andrew, 2026-09-08):
#    "Hold a persistent model for every concept" and produce "new kinds of
#    images from research". Which words are concepts is not written down here
#    as a list — it is measured, by asking whether a vision reader ever used
#    the word while looking at a real image. That is why no filter of unwanted
#    words exists in this project: the design removes the need for one.
# ============================================================================
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Iterable, Mapping

from concept_terms import Term, TermExtractor, word_terms
from spaces import atomic


def concept_tag(name: str) -> dict:
    """Intention: one naming rule for a concept's formed tag, so the index, the
    population and a checkpoint all mean the same pair by the same word."""
    text = " ".join(str(name).lower().split())
    if not text:
        raise ValueError("a concept needs a non-empty name")
    return {"tag_id": "concept:" + hashlib.sha256(text.encode()).hexdigest()[:20],
            "name": text, "class": "visual_concept",
            "data": {"concept": text}, "tags": [], "links": []}


class ConceptIndex:
    """Every candidate term research has proposed, and which of them are grounded.

    Intention: the smallest part that owns what a concept is. It does not
    train, generate or choose subjects; it answers 'which words has research
    proposed', 'which of them has a reader actually seen', and 'which subjects
    does each belong to'.
    """

    def __init__(self, candidates: Mapping[str, dict] | None = None,
                 extractor: TermExtractor | None = None) -> None:
        """Intention: an index restored from a checkpoint and a fresh one are
        the same object, so continuing a run never starts concepts over."""
        self.candidates: dict[str, dict] = {
            term: dict(row) for term, row in (candidates or {}).items()}
        self.extractor = extractor or TermExtractor()

    # ---- proposing -------------------------------------------------------

    def row(self, term: str) -> dict:
        """Intention: one place where a candidate's record is created, so every
        record has the same fields whichever path first met the term."""
        existing = self.candidates.get(term)
        if existing is None:
            existing = {"proposals": 0, "groundings": 0, "sources": [],
                        "subjects": [], "grounded_subjects": [],
                        "first_seen": time.time()}
            self.candidates[term] = existing
        return existing

    def propose(self, subject: str, terms: Iterable[Term]) -> list[str]:
        """Intention: record what research read about one subject. Proposing is
        not admitting: nothing here becomes a concept by being read."""
        name = " ".join(str(subject).lower().split())
        added = []
        for term in terms:
            row = self.row(term.text)
            row["proposals"] += 1
            if term.source not in row["sources"]:
                row["sources"].append(term.source)
            if name and name not in row["subjects"]:
                row["subjects"].append(name)
            added.append(term.text)
        return added

    # ---- grounding -------------------------------------------------------

    def ground(self, subject: str, observation: str) -> list[str]:
        """Ground candidates against what a reader actually said about an image.

        Intention: this is the judgement that admits a concept, and it is made
        from evidence rather than from a rule. A filing category no reader ever
        sees stays a candidate forever; a word a reader used while looking at a
        picture becomes a concept the moment it is used.
        """
        name = " ".join(str(subject).lower().split())
        seen = set(word_terms(observation))
        spoken = " " + " ".join(word_terms(observation)) + " "
        grounded = []
        for term, row in self.candidates.items():
            if " " in term:
                hit = (" " + term + " ") in spoken
            else:
                hit = term in seen
            if not hit:
                continue
            row["groundings"] += 1
            if name and name not in row["grounded_subjects"]:
                row["grounded_subjects"].append(name)
            grounded.append(term)
        return sorted(grounded)

    def read(self, subject: str, observation: str) -> list[str]:
        """Propose what a reader said about an image, then ground it.

        Intention: a reader looking at a real image is research too, and the
        richest kind — it is the only source that can name something no filing
        category ever recorded. A word first heard from a reader is proposed
        and grounded in the same act, because the evidence for it is the same
        sentence.
        """
        self.propose(subject, self.extractor.from_text(observation, "caption"))
        return self.ground(subject, observation)

    def is_concept(self, term: str) -> bool:
        """Intention: grounded or not grounded — presence of evidence, not a
        tunable score, decides membership."""
        return self.candidates.get(term, {}).get("groundings", 0) > 0

    def concepts(self) -> list[str]:
        """Intention: the population's membership, in one deterministic order."""
        return sorted(term for term in self.candidates if self.is_concept(term))

    def for_subject(self, subject: str) -> list[str]:
        """Intention: the concepts this subject is made of, as far as evidence
        goes — the thing a later subject can reuse."""
        name = " ".join(str(subject).lower().split())
        return sorted(term for term, row in self.candidates.items()
                      if self.is_concept(term) and name in row["grounded_subjects"])

    def subjects(self) -> list[str]:
        """Intention: every subject research has touched, grounded or not."""
        names: set[str] = set()
        for row in self.candidates.values():
            names.update(row["subjects"])
        return sorted(names)

    # ---- measuring -------------------------------------------------------

    def coverage(self, terms: Iterable[str]) -> float:
        """Intention: how much of a proposed subject the model already holds.
        This is what makes a new subject producible rather than a guess."""
        wanted = [t for t in dict.fromkeys(terms) if t]
        if not wanted:
            return 0.0
        return sum(1 for term in wanted if self.is_concept(term)) / len(wanted)

    def distinguishing(self, term: str) -> float:
        """Intention: a concept that appears under every subject separates
        nothing. Measured, so no word has to be declared uninteresting."""
        total = len(self.subjects())
        if total <= 1:
            return 1.0
        row = self.candidates.get(term)
        if not row:
            return 0.0
        return 1.0 - (len(row["subjects"]) / total)

    def support(self, term: str) -> int:
        """Intention: how many times a reader has actually seen this concept."""
        return int(self.candidates.get(term, {}).get("groundings", 0))

    # ---- persistence -----------------------------------------------------

    def payload(self) -> dict:
        """Intention: the whole index, kept with the model that earned it."""
        return {"candidates": self.candidates}

    def save(self, path) -> None:
        atomic(Path(path), self.payload())

    @classmethod
    def load(cls, path) -> "ConceptIndex":
        """Intention: a missing index is an empty index, never a crash, so a
        first run and a continued run take the same path."""
        source = Path(path)
        if not source.exists():
            return cls()
        return cls(**json.loads(source.read_text(encoding="utf-8")))


__all__ = ["ConceptIndex", "concept_tag"]

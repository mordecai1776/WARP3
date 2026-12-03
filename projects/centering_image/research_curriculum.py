# WARP3/projects/centering_image/research_curriculum.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/research_curriculum.py
#  Used by   : projects/centering_image/experiment.py,
#              projects/centering_image/tests/test_research_curriculum.py.
#  Uses      : projects/centering_image/concept_index.py (ConceptIndex);
#              (stdlib) dataclasses, typing.
#  Description:
#    Chooses the next subject from what research has grounded rather than from
#    a written list. A proposal is a combination of concepts the model already
#    holds that has never been a subject before, ranked by how much of it the
#    model already holds.
#  User intention (Andrew, 2026-09-08):
#    "training on being able to produce new kinds of images from research."
#    A new kind of image is a combination that has not been seen, made of
#    parts that have. The fixed SUBJECTS list is the hard limit this removes:
#    what can be learned next stops being something a person typed in.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from concept_index import ConceptIndex

# Intention: the sources that describe a picture, as opposed to the source that
# files one. concept_terms.py tags every term with where it was read from, and
# this is the only place that difference is used.
DESCRIBING_SOURCES = frozenset({"description", "caption", "object_name", "title"})


@dataclass(frozen=True, slots=True)
class SubjectProposal:
    """One proposed next subject and the measured reason it was proposed.

    Intention: a proposal carries its own justification, so a run records why
    it learned what it learned instead of only what it learned.
    """

    subject: str
    kind: str
    coverage: float
    support: int
    specificity: float
    known_terms: tuple[str, ...]
    new_terms: tuple[str, ...]
    reason: str


class ResearchCurriculum:
    """Proposes the next subject from grounded concepts and open candidates.

    Intention: the smallest part that answers 'what should be learned next'.
    It reads the index and proposes; it does not research, generate or train.
    """

    def __init__(self, index: ConceptIndex) -> None:
        """Intention: the curriculum owns no state of its own — everything it
        decides from is the shared index, so two callers cannot disagree."""
        self.index = index

    def single_concepts(self) -> list[str]:
        """Intention: only one-word concepts compose into a new phrase; a
        multi-word concept is already a composition and pairing two of them
        would describe two pictures rather than one."""
        return [term for term in self.index.concepts() if " " not in term]

    def headness(self, term: str) -> int:
        """How often readers put this word last in a phrase, less how often first.

        Intention: which word names the thing and which one describes it is
        measured from how readers actually spoke, not from a part-of-speech
        list. In 'red apple' and 'blue sky' the named thing is last; a word
        readers more often put last is behaving as the thing.

        Counted by how many times each phrase was actually grounded rather
        than by how many phrases exist, because two words can fall next to
        each other once by accident — 'teapot lit', from 'a white teapot lit
        from one side' — and a phrase that means something recurs while an
        accident does not. A word whose evidence is still tied is left out of
        both roles rather than guessed at.
        """
        last = first = 0
        for concept in self.index.concepts():
            words = concept.split()
            if len(words) < 2:
                continue
            if words[-1] == term:
                last += self.index.support(concept)
            if words[0] == term:
                first += self.index.support(concept)
        return last - first

    def compositions(self) -> list[tuple[str, str]]:
        """Pair a describing concept with a named thing, from different subjects.

        Intention: a new kind of image is a describing word the model holds put
        onto a thing the model holds, where the two were learned apart. Both
        roles are read off measured headness, so nothing here declares which
        words may describe and which may be described. Requiring the two to
        have been grounded under different subjects is what makes the pair a
        combination rather than a restatement of a subject already learned.
        """
        concepts = self.single_concepts()
        balance = {term: self.headness(term) for term in concepts}
        describing = [term for term in concepts if balance[term] < 0]
        things = [term for term in concepts if balance[term] > 0]
        pairs = []
        for first in describing:
            for second in things:
                left = set(self.index.candidates[first]["grounded_subjects"])
                right = set(self.index.candidates[second]["grounded_subjects"])
                if not left or not right or left == right:
                    continue
                pairs.append((first, second))
        return pairs

    def proposals(self, exclude: Iterable[str] = ()) -> list[SubjectProposal]:
        """Every subject worth proposing now, most producible first.

        Intention: ranking by coverage puts the combination the model can most
        nearly already draw at the front, so a new kind of image is attempted
        from a position of evidence rather than from nothing.
        """
        seen = {" ".join(str(name).lower().split()) for name in exclude}
        seen.update(self.index.subjects())
        found: dict[str, SubjectProposal] = {}

        for first, second in self.compositions():
            subject = f"{first} {second}"
            # Intention: a phrase readers have already grounded as one concept
            # is something the model holds, not a combination it has yet to
            # try, so it is not a new kind of image.
            if subject in seen or subject in found or self.index.is_concept(subject):
                continue
            terms = (first, second)
            found[subject] = SubjectProposal(
                subject=subject, kind="composition",
                coverage=self.index.coverage(terms),
                support=min(self.index.support(first), self.index.support(second)),
                specificity=self.index.distinguishing(second),
                known_terms=terms, new_terms=(),
                reason=(f"'{first}' describes and '{second}' is named; both are "
                        f"grounded under different subjects and have never been "
                        f"combined"))

        for term in sorted(self.index.candidates):
            if term in seen or term in found or self.index.is_concept(term):
                continue
            row = self.index.candidates[term]
            if not row["subjects"]:
                continue
            # Intention: a term read only out of a filing category is about how
            # an image was catalogued, not about what is in it, and asking the
            # model to draw one wastes a subject. A term that came from text
            # describing a picture is a thing somebody was looking at. This is
            # measured provenance, not a list of words that may not be tried.
            if not set(row["sources"]) & DESCRIBING_SOURCES:
                continue
            found[term] = SubjectProposal(
                subject=term, kind="open_candidate",
                coverage=self.index.coverage([term]),
                support=0,
                specificity=self.index.distinguishing(term),
                known_terms=(), new_terms=(term,),
                reason=(f"research proposed '{term}' while reading about "
                        f"{', '.join(row['subjects'][:3])} but no reader has "
                        f"named it yet"))

        # Intention: three measures, in the order they matter. Coverage first:
        # attempt what the model can most nearly already draw. Then specificity
        # of the thing being named — a word readers attach to every subject
        # (their own stock phrasing, or 'background') names nothing in
        # particular and is a poor thing to be asked to draw. Then the weakest
        # evidence in the pair, so a strong part cannot carry a barely seen one.
        return sorted(found.values(),
                      key=lambda p: (-p.coverage, -p.specificity, -p.support, p.subject))

    def choose(self, exclude: Iterable[str] = ()) -> SubjectProposal | None:
        """Intention: one subject, or an honest None when research has not yet
        grounded enough for the curriculum to have anything to say."""
        ranked = self.proposals(exclude)
        return ranked[0] if ranked else None


__all__ = ["ResearchCurriculum", "SubjectProposal", "DESCRIBING_SOURCES"]

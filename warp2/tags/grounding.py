# WARP3/warp2/tags/grounding.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/grounding.py
#  Used by   : warp2/store/store.py (every write is graded; a weaker write
#              never replaces a stronger one), warp2/store/context.py (what a
#              model is handed is weighted by it), warp2/train/dataset.py and
#              warp2/train/tag_skill.py (training rows weighted by it),
#              warp2/webs/proof.py (a thing's grade), the writers that say who
#              is speaking (warp2/ask/taking.py, warp2/gate/proof.py,
#              warp2/store/index.py, warp2/research/look.py,
#              warp2/make/agents/kg_plan.py).
#  Uses      : nothing but the store's own fields.
#  Description:
#    The KG's ground truth, and how sure everything else is. Every fact has a
#    grade, set when it is written and kept on it as a signature:
#      5 stated     — Andrew said it
#      4 proven     — a test passed on the exact bytes, or code read it
#                     exactly from the tree or the record (a digest, what a
#                     file holds and defines)
#      3 checked    — from a source whose bytes were kept
#      2 judged     — every model judged it right
#      1 one model  — one model's word
#      0 not known  — nothing says where it came from
#    5 and 4 are the ground truth: logic and known results. Everything else
#    is weighted by its grade. The writer that knows who is speaking says so
#    (store.as_source); otherwise the fact's own shape decides (rule).
#    A thing's grade is the best grade of what is true of it now.
#  User intention (Andrew, 2026-09-25): "the point of the kg model is to
#    ground things in logic and previous known results to where the kg has a
#    ground truth. It weights everything else off of levels of confidence of
#    the source."
# ============================================================================
from __future__ import annotations

STATED, PROVEN, CHECKED, JUDGED, ONE_MODEL, NOT_KNOWN = 5, 4, 3, 2, 1, 0
GROUND = PROVEN

NAMES = {STATED: "stated", PROVEN: "proven", CHECKED: "checked", JUDGED: "judged",
         ONE_MODEL: "one model", NOT_KNOWN: "not known"}

# Intention: the attributes that ARE a proof on exact bytes.
PROVING = frozenset({"proved_by", "verified_bytes", "verified_by", "proven_by", "proven_across",
                     "verified_artifact"})

# Intention: what code reads exactly out of the tree (warp2/store/index.py).
READ_RELATIONS = frozenset({"contains", "defines"})


def is_tree_path(subject: str) -> bool:
    """Intention: True for a path in the tree ("warp2/run.py", "warp2", "a.py::f"), False for a "kind:name" thing.

    A path has no "kind:" in front: either no colon at all, or the part before
    the first colon is itself a path (holds a "/" or a "."), as in "a.py::f".
    """
    subject = str(subject or "")
    if not subject:
        return False
    head, colon, _ = subject.partition(":")
    return not colon or "/" in head or "." in head


def rule(row: dict) -> int:
    """A fact's grade from its own shape, when no writer said who was speaking.

    Intention: only shapes whose source is certain are graded up; anything
    else is "not known", never guessed higher.
    """
    subject = str(row.get("subject") or "")
    attr, relation = str(row.get("attr") or ""), str(row.get("relation") or "")
    if attr == "user_intention":
        return STATED
    if attr in PROVING:
        return PROVEN
    # Intention (Andrew, 2026-09-25, "grade after review"): a finding and the
    # pages behind it are "not known" until every model's review passes them
    # (warp2/research/grade.py) — a search alone is not a check.
    if subject.startswith(("http://", "https://", "finding:")):
        return NOT_KNOWN
    if attr == "content_digest":
        return PROVEN
    # Intention (2026-09-25): "contains" and "defines" are an exact read only
    # when code read them out of the tree — a folder holding a file, a file
    # defining a function. The same words are also used by mined patterns
    # (action memory's motifs), which are not proof, so the subject has to be
    # a path in the tree for the shape to count.
    if relation in READ_RELATIONS and is_tree_path(subject):
        return PROVEN
    if attr == "told_by" and str(row.get("value") or "").startswith(("make:", "kg wiring")):
        return JUDGED
    if attr == "definition":
        return ONE_MODEL
    return NOT_KNOWN


def grade(row: dict, speaking=None) -> int:
    """Intention: the grade of a fact being written — the speaker's, when a writer said, else its shape's."""
    return int(speaking) if speaking is not None else rule(row)


def of(row: dict) -> int:
    """Intention: the grade a stored fact carries; older facts, written before grades, are graded by their shape."""
    kept = row.get("proof")
    if kept in (None, ""):
        return rule(row)
    # Intention (BUILD_LOG 2556): A GRADE OFF THE LADDER IS NOT A GRADE. Notes written before 2527 were kept at 40
    # on a ladder that ends at 5 (Andrew's word); read as is, one stood above his word and stopped assemble_webs
    # with KeyError 40 (2026-12-03 08:23 UTC). Such a fact is graded by its own shape, as an ungraded one is -
    # never guessed higher, and nothing kept is rewritten.
    level = int(kept)
    return level if NOT_KNOWN <= level <= STATED else rule(row)


def weight(level: int) -> float:
    """Intention: how much a grade counts, 1/6 to 1 — ground truth whole, the rest in steps below it."""
    return (1.0 + max(NOT_KNOWN, min(STATED, int(level)))) / (1.0 + STATED)


def of_thing(store, subject: str) -> int:
    """Intention: a thing's grade — the best grade of what is true of it now."""
    return max((of(f) for f in store.current(subject=subject)), default=NOT_KNOWN)


def spoken(level: int):
    """A method's writes graded as coming from this source — a decorator for methods that hold `self.store`.

    Intention: the writer says who is speaking once, where the method is
    written; a store without grades (a stand-in in a test) is written as is.
    """
    from functools import wraps

    def wrap(method):
        """Intention: wrap a method so what it writes to the store is marked with this level of grounding."""
        @wraps(method)
        def graded(self, *args, **kwargs):
            """Intention: run the method inside the store's source level, or plainly when there is no such store.
            """
            store = getattr(self, "store", None)
            if store is None or not hasattr(store, "as_source"):
                return method(self, *args, **kwargs)
            with store.as_source(level):
                return method(self, *args, **kwargs)
        return graded
    return wrap

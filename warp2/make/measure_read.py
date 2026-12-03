# WARP3/warp2/make/measure_read.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/measure_read.py
#  Used by   : warp2/capability/trial.py (the held-out test of a try),
#              warp2/make/eye_lessons.py (the judge's guesses before/after),
#              warp2/make/practice.py (the Eye answering passed work unseen).
#  Uses      : nothing but the book it is handed.
#  Description:
#    A read that only scores the Eye asks the book to change nothing
#    (EyeBook.read(..., measure=True), BUILD_LOG 2489): no pair sets the
#    reading aside for self-training and no use count moves. A book whose
#    read has no `measure` (an older book, a stand-in in a test) is read
#    plainly - it has nothing to set aside.
#    BUILD_LOG 2491 (Claude 827 asked, Muse 2855 carried it): these three
#    scoring reads still taught the Eye through the asides.
#  User intention (Andrew, his law as Muse 2852/2855 quote it): a self-test
#    is a measure and a store, never a training input.
# ============================================================================
from __future__ import annotations

import inspect


def takes_measure(read) -> bool:
    """Intention: True when this read can be told to change nothing. A read whose signature cannot be seen
    raises here (BUILD_LOG 2492): a caught error with False in its place would read plainly and teach the Eye
    from a score without anyone being told."""
    params = inspect.signature(read).parameters
    return "measure" in params or any(p.kind is p.VAR_KEYWORD for p in params.values())


def measure_read(book, task, inputs) -> list:
    """Intention: the book's reading of `inputs` for `task`, read to score only - nothing set aside, nothing counted."""
    if takes_measure(book.read):
        return book.read(task, inputs, measure=True)
    return book.read(task, inputs)

# WARP3/warp2/store/notes_in_context.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/notes_in_context.py
#  Used by   : warp2/store/context.py (Context.slice: the notes on what is in the slice); tests.
#  Uses      : warp2/store/notes.py (ABOUT, HOME, PARTS - a note is ordinary facts); warp2/store/helped.py (through
#              the record handed in: a note that helped this kind of work counts for more).
#  Description:
#    THE INFERENCE WEB REACHES THE MODEL COCKPIT HERE. For each thing a slice already holds, the notes written on
#    it (what it says, proves, does not prove, infers) are offered, and then the notes on those notes - the
#    layers above - each layer one fade step further off, until a layer has none. A note is named as what
#    brought its lines (`via`), so the outcome of the work is folded into that note's own record
#    (warp2/store/helped.py) and a note that helped brings a little more next time.
#  User intention (Andrew, 2026-12-01): the notes and the layers inferred from them "should then be the basis of
#    what is given from the kg to the model cockpit". (2026-12-03 21:47): "is that filling out the model cockpit".
#    BUILD_LOG 2601.
# ============================================================================
"""The notes on what a slice holds, layer by layer, for the context a model is given."""
from __future__ import annotations

from warp2.store import notes


class NotesFor:
    """Intention: the notes of the inference web on a set of things, each with the weight it comes in at."""

    def __init__(self, store, helped=None, fade: float = 1.0) -> None:
        """Intention: the store is only read; `fade` is what one layer further off is worth (the slice's own)."""
        self.store = store
        self.helped = helped
        self.fade = float(fade)

    def offer(self, bases: dict, kind: str = ""):
        """Intention: (fact, weight, note) for every part of every note on these things and on the layers above.

        `bases` is each thing with the weight it holds in the slice. A note comes in one fade step below what it
        is about, so a note never passes the thing itself. A note reached twice comes at its better weight.
        """
        layer = {str(thing): float(weight) for thing, weight in bases.items() if thing}
        seen: set = set()
        while layer:
            above: dict = {}
            for thing in sorted(layer):
                for note in self._notes_on(thing):
                    weight = layer[thing] * self.fade * self._helped(note, kind)
                    if note in seen or above.get(note, 0.0) >= weight:
                        continue
                    above[note] = weight
            for note in sorted(above):
                seen.add(note)
                for fact in self._parts(note):
                    yield fact, above[note], note
            layer = above

    def _notes_on(self, thing: str) -> list:
        """Intention: the names of the notes written on one thing."""
        return sorted({str(row["subject"]) for row in self.store.current(relation=notes.ABOUT, obj=thing)
                       if str(row.get("subject") or "").startswith(notes.HOME + ":")})

    def _parts(self, note: str) -> list:
        """Intention: the four parts of a note that were written, as the store's own facts."""
        return [row for row in self.store.current(subject=note) if row.get("attr") in notes.PARTS]

    def _helped(self, note: str, kind: str) -> float:
        """Intention: a note that has helped this kind of work counts for more; 1 when nothing is known."""
        if self.helped is None or not kind:
            return 1.0
        return float(self.helped.factor(note, kind))

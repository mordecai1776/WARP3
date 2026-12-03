# WARP3/warp2/work/side/kg_insight.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/kg_insight.py
#  Used by   : warp2/work/side/turns.py (ORDER); warp2/store/tests/test_a_turn_writes_notes_and_then_insight.py.
#  Uses      : warp2/work/side/step.py (Step); warp2/store/notes.py (the shape, and what is already written);
#              warp2/store/layers.py (which layer is the deepest, and whether it grew);
#              warp2/work/side/kg_notes.py (read_four, and the asking it is modelled on); warp2/room/mine.py.
#  Description:
#    EVERY LAYER AFTER THE FIRST: WHAT CAN BE SEEN THAT NO SINGLE NOTE SAID.
#    Andrew, 2026-12-01: "This should be followed by another layer that uses all of those notes to try to gleam
#    any new insight form the data. This should continue until nothing more can be inferred."
#    A turn takes several notes of the DEEPEST layer there is, asks what follows from them TOGETHER that none of
#    them says alone, and writes the answer as a note standing on all of them - so warp2/store/layers.py puts it
#    one layer further up without being told, and the web grows by itself.
#    AND IT STOPS BY ITSELF. "Until nothing more can be inferred" is the deepest layer standing still, which is a
#    thing this step MEASURES: `progress` is how much deeper the web got this turn. It is a learning step, so
#    when it stops going deeper its share falls away on its own and nobody has to decide the web is finished.
#    A turn that is handed back the same thing a note below it already said writes nothing: a layer that only
#    repeats the one under it is not a layer, and the asking says so.
#  User intention (Andrew, 2026-12-01): a layer over the notes, and another, until nothing more can be inferred.
#    BUILD_LOG 2500.
# ============================================================================
"""The turn that builds each layer after the first, and stops when the web stops getting deeper."""
from __future__ import annotations

from warp2.work.side.step import Step

# Intention: the asking is the notes' asking with one thing changed - what is wanted is what the notes do not
# say on their own. Saying so plainly is what keeps a layer from being a summary of the layer below it.
ASKING = """Here are several notes from one layer of a knowledge graph. Each was written about a different piece
of data.

Answer in four lines, each beginning with its word, about what follows from these notes TOGETHER:

SAYS: the shortest full accurate statement of what these notes together show that NONE OF THEM SAYS ALONE.
PROVES: what that proves. Write nothing after the word if it proves nothing.
DOES NOT PROVE: what it does not prove.
INFERS: what it infers beyond what it proves.

If nothing follows from them together that none of them says alone, write exactly: NOTHING FOLLOWS

Say nothing else. Here are the notes:

%s"""
NOTHING = "NOTHING FOLLOWS"


class KgInsightStep(Step):
    """Intention: one layer deeper into the inference web a turn, until it stops getting deeper."""

    verb = "infer_the_next_layer"
    sizes_itself = True
    target = "state:store"
    produced = ("state:store",)
    learning = True

    def progress(self, value) -> float | None:
        """Intention: HOW MUCH DEEPER THE WEB GOT. That is the whole of "until nothing more can be inferred":
        a turn that adds a layer is working, a turn that adds none is done, and the share follows on its own."""
        if not isinstance(value, dict):
            return None
        before, after = value.get("deepest_before"), value.get("deepest_after")
        if isinstance(before, int) and isinstance(after, int):
            return float(max(0, after - before))
        return None

    def body(self) -> dict:
        """Intention: the deepest layer read together, and what follows from it written one layer up."""
        from warp2.store import layers, notes
        from warp2.work.side.kg_notes import read_four
        store = getattr(getattr(self.shared, "loop", None), "store", None)
        if store is None:
            return {"asked": 0, "why": "no store on the loop"}
        ask = self.asker()
        if ask is None:
            return {"asked": 0, "why": "no model takes this work"}
        stands = layers.stands_on(store)
        held = layers.layers_of(stands)
        before = layers.deepest(held)
        top = self._deepest_notes(held, notes)
        if len(top) < 2:
            return {"asked": 0, "deepest_before": before, "deepest_after": before,
                    "why": "a layer of one note has nothing to be read together"}
        reading = top[:self._most()]
        said = read_four(ask(ASKING % self._as_lines(store, notes, reading)))
        if NOTHING in str(said["says"]).upper() or not said["says"]:
            return {"asked": len(reading), "wrote": 0, "deepest_before": before, "deepest_after": before,
                    "nothing_followed": True}
        over = notes.write(store, reading[0], self.by(), level=self.level(), **said)
        for more in reading[1:]:
            store.assert_fact(over, notes.ABOUT, more)
        after = layers.deepest(layers.layers_of(layers.stands_on(store)))
        self.shared.tell(f"The web: a note over {len(reading)} of layer {before}; the web is {after} deep now")
        return {"asked": len(reading), "wrote": 1, "note": over, "over": len(reading),
                "deepest_before": before, "deepest_after": after}

    @staticmethod
    def _deepest_notes(held: dict, notes) -> list:
        """Intention: the notes of the deepest layer there is, in order. Only notes - a thing that is not a note
        is data, and data is what the first layer is for."""
        deepest = max((layer for thing, layer in held.items()
                       if str(thing).startswith(notes.HOME + ":")), default=0)
        return sorted(thing for thing, layer in held.items()
                      if layer == deepest and str(thing).startswith(notes.HOME + ":"))

    @staticmethod
    def _as_lines(store, notes, which: list) -> str:
        """Intention: the notes as a model reads them - each one's four parts, named, and nothing else."""
        out = []
        for note in which:
            said = notes.read(store, note)
            out.append(f"--- {note}\nSAYS: {said[notes.SAYS]}\nPROVES: {said[notes.PROVES]}\n"
                       f"DOES NOT PROVE: {said[notes.DOES_NOT_PROVE]}\nINFERS: {said[notes.INFERS]}")
        return "\n".join(out)

    def asker(self):
        """Intention: where the words come from; a test hands in its own."""
        from warp2.makers.asker import model_asker
        return model_asker(getattr(self.shared, "loop", None), "build")

    def by(self) -> str:
        """Intention: who wrote it - the same name whichever model answered, because what contends here is the
        reading and not the model; which model said it is already on every fact it wrote."""
        return "maker:the fleet, together"

    def level(self) -> int:
        """Intention: who is speaking. A reading over readings is a claim, like the readings under it."""
        from warp2.tags import grounding
        # Intention (BUILD_LOG 2526): ONE MODEL'S WORD, by the ladder's own name. This reached for two names the
        # ladder never had and fell through to 40 - on a ladder that ends at 5, "Andrew said it". Every note
        # would have been written above his own word and weighed as ground truth in every context.
        return int(grounding.ONE_MODEL)

    def _most(self) -> int:
        """Intention: how many notes of a layer are read together - as many as the room allows. Nothing is set:
        with more room, a wider look at the layer, which is what finds what no single note says."""
        from warp2.room.mine import my_room
        try:
            room = int(my_room())
        except Exception:  # fault: ok - the room cannot be read here; two notes still make a layer
            return 2
        # Intention: a megabyte of room for each note read together, because what is held is their words; never
        # fewer than two, because one note read alone can say nothing that it does not already say.
        return max(2, room // (1024 * 1024))

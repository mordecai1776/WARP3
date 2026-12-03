# WARP3/warp2/store/context_reading.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/context_reading.py
#  Used by   : warp2/work/loop.py (pass_once: which reading builds the context,
#              and how it did afterwards).
#  Uses      : warp2/store/tagnet.py (choose, record_use with `under`),
#              warp2/models/fleet.py (Fleet.likely).
#  Description:
#    Which way of reading the graph builds a unit's context, learned three
#    ways at once: overall, for this kind of work, and for this model on this
#    kind of work - and, since 2026-12-01, for this model doing this TAG. The
#    narrow boards start from the broad ones.
#  User intention (Andrew, 2026-09-15, the lens web):
#    "have a system to adjust what is given to the model ... to adjust the
#    depth of each one so that the model gets what it needs to it in the
#    optimal amounts for first interaction and can adjust form there ... It
#    also changes with each model."
#    Andrew, 2026-09-18: fold the lens into the tag network, which already
#    learns the context reading by use. The lens's fixed rules keyed on model
#    names are gone; what a model needs is learned from how it did.
#    The old lens is in archive/2026-09-18_lens_folded_into_tagnet/.
# ============================================================================
from __future__ import annotations

BROAD = "context"


class ContextReading:
    """Pick the context reading for a unit, and record how it did.

    Intention: the model is only known for sure after the work is done. So
    the pick reads the board of the model likeliest to get it, and the record
    goes to the board of the model that actually did it. A wrong guess costs
    one pick; the learning always lands on the right model.
    """

    def __init__(self, tagnet, readings, fleet_of=None) -> None:
        """Intention: `readings` are ways of reading, not models. `fleet_of`
        is asked each time, because the loop can swap its fleet mid-run."""
        self.tagnet = tagnet
        self.readings = tuple(readings)
        self.fleet_of = fleet_of or (lambda: None)

    def boards(self, kind: str, model: str, tag: str = "") -> tuple:
        """The scoreboards for this work, narrowest first.

        Intention: each board's prior is the next one out, so the chain is
        read narrow to broad.
        Intention (Andrew, 2026-12-01: what the KG gives a model should have
        "its own system for data it needs for each model doing each tag that
        is tracked and recorded"; BUILD_LOG 2500): a board NARROWER THAN THE
        MODEL'S - this model, on this kind of work, doing THIS TAG. What a
        model needs to form one tag is not what it needs to form another, and
        the tag is known at the moment of asking, so it costs nothing to key
        on. Its prior is the model's own board, so a tag nobody has done yet
        starts from how that model does this kind of work rather than from
        nothing. Left out, the chain is exactly what it always was.
        """
        kind_board = f"{BROAD}:{kind}" if kind else ""
        model_board = f"{kind_board or BROAD}:{model}" if model else ""
        tag_board = f"{model_board or kind_board or BROAD}:tag={tag}" if tag else ""
        return tuple(board for board in (tag_board, model_board, kind_board, BROAD) if board)

    def pick(self, kind: str, stream: str = "", tag: str = ""):
        """Intention: choose on the narrowest board there is for this work - this model doing this tag, when the
        tag is known - from readings only."""
        fleet = self.fleet_of()
        model = fleet.likely(kind) if fleet is not None else ""
        chain = self.boards(kind, model, tag)
        return self.tagnet.choose(chain[0], stream=stream, under=chain[1:],
                                  among=self.readings)

    def record(self, reading: str, kind: str, model: str, used: int, worked: bool,
               tag: str = "") -> list:
        """One use, recorded on every board it belongs to.

        Intention: the broad board keeps learning too, so a new model or kind
        always has something current to start from. The tag's board is the
        narrowest of them and is recorded on like the rest, which is what
        makes "tracked and recorded" true of it and not only of the pick.
        """
        return [self.tagnet.record_use(reading, returned=used,
                                       chosen_rank=1 if used else None,
                                       worked=worked, purpose=board)
                for board in self.boards(kind, model, tag)]

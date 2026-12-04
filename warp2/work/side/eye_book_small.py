# WARP3/warp2/work/side/eye_book_small.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/eye_book_small.py
#  Used by   : warp2/work/side/turns.py (ORDER), warp2/work/side/tests/test_side_turns.py (the step count),
#              projects/behemoth_eye/eye/held_small/tests/test_the_book_keeps_itself_small.py.
#  Uses      : warp2/work/side/step.py (Step), projects/behemoth_eye/eye/held_small/door.py (door_of, PAIRS_FOLDER -
#              the Eye's book), warp2/house/held_small/door.py (the house's book) and warp2/tags/media/door.py (the
#              pictures' book) - BUILD_LOG 2234, projects/behemoth_eye/eye/held_small/upkeep.py (one_turn),
#              projects/behemoth_eye/eye/turn_clock.py (current, turn - the turn shared among the books),
#              warp2/room/eye_book_readback_job.py (owe - BUILD_LOG 2591); (stdlib) pathlib.
#  Description:
#    THE EYE'S BOOK KEPT SMALL, EVERY TURN IT GETS. One of the warp's own steps: in a child process (so its memory
#    ends with it), inside its turn's time, the pages nothing names are moved out whole and kept
#    beside the book (never deleted, BUILD_LOG 2223), the room saves leave is given back,
#    and the tensors are put in their least form (held_small/upkeep.py). It says it is behind - and so goes next -
#    when the book holds more room than tensors: then its pages are more than twice what it keeps.
#  User intention (Andrew, 2026-11-23 18:25: "it should not be possible for the tag system to produce things bigger
#    than they were before"; 18:28: "then fix it").
# ============================================================================
"""The warp's step that keeps the Eye's tensor book small."""
from __future__ import annotations

from pathlib import Path

from warp2.work.side.step import Step


def eye_book(state):
    """Intention: the Eye's tensor book (its pairs and its own files), opened through its one door."""
    from projects.behemoth_eye.eye.held_small.door import PAIRS_FOLDER, door_of
    return door_of(Path(state) / "models" / "eye" / PAIRS_FOLDER)._form().book


def house_book(state):
    """Intention (BUILD_LOG 2234): the house's tensor book (the outside models' weights), through its one door."""
    from warp2.house.held_small.door import door_of, small_home
    return door_of(small_home(state))._form().book


def media_book(state):
    """Intention (BUILD_LOG 2234): the pictures' (and sound's and video's) tensor book, through its one door."""
    from warp2.tags.media.door import media_door_of, media_home
    return media_door_of(media_home(state)).book


# Intention (Andrew, 2026-11-24 12:52: "It should be an entire system"; BUILD_LOG 2234): every tensor book the warp
# has, kept small by the same turn - the Eye's first (it changes most), then the house's, then the pictures'.
BOOKS = ("eye", "house", "media")


def opener(name: str):
    """Intention: the function that opens a book by its name - looked up when asked, so a stand-in put in its place
    (a test) is the one used."""
    return globals()[f"{name}_book"]


class EyeBookTurn:
    """Intention: one turn as a callable made of plain values (the state folder), so it crosses into a spawned child."""

    def __init__(self, state) -> None:
        """Intention: the state folder, kept as text."""
        self.state = str(state)

    def __call__(self) -> dict:
        """Intention: the turn done in the child (its clock is opened around it by the turn's door): each book gets
        what is left of the turn shared among the books still to come. The Eye's book's result is said at the top (as
        before); every book's under "books"."""
        from projects.behemoth_eye.eye.held_small.upkeep import one_turn
        from projects.behemoth_eye.eye.turn_clock import current, turn
        said = {}
        for at, name in enumerate(BOOKS):
            clock = current()
            left = clock.left() if clock is not None else None
            if left is not None and left <= 0.0:
                break
            with turn(None if left is None else left / (len(BOOKS) - at)):
                said[name] = one_turn(opener(name)(self.state))
        return {**said.get("eye", {}), "books": said}


class KeepEyeBookSmallStep(Step):
    """Intention: each turn, the Eye's tensor book's old pages kept aside, its room given back, and its tensors made smaller."""

    verb = "keep_eye_book_small"
    target = "eye:book"
    produced = ("state:models",)

    def child(self):
        """Intention: the turn in a child; none for a stand-in with no state."""
        if getattr(self.shared, "state", None) is None:
            return None
        return EyeBookTurn(self.shared.state)

    def body(self) -> dict:
        """Intention: run here only when no child was wanted (a stand-in loop); the same work."""
        value = EyeBookTurn(self.shared.state)()
        self.after_child(value)
        return value

    def behind(self) -> bool:
        """Intention: behind when the book's room is more than the tensors it keeps - its pages more than twice what it
        holds - so it goes next; a book that cannot be looked at says no."""
        try:
            book = eye_book(self.shared.state)
            with book.one_at_a_time:
                kept = int(book.index.execute("SELECT COALESCE(SUM(bytes), 0) FROM tensor").fetchone()[0])
            return book.room() > kept
        except Exception:  # fault: ok - a book that cannot be looked at now is not called behind; its turn comes anyway
            return False

    def after_child(self, value) -> None:
        """Intention: what the turn gave back, said in the thread - only when it gave something back."""
        if not isinstance(value, dict):
            return
        # Intention (BUILD_LOG 2591; Codex 768 via Muse 3041): the first tensor this turn upgraded is owed a read-back
        # by a fresh process once this turn's process has ended (warp2/room/eye_book_readback_job.py). Owing it is a
        # small file written; a failure to write it is said and never stops the step.
        try:
            from warp2.room.eye_book_readback_job import owe
            owe(self.shared.state, value)
        except Exception as error:  # fault: ok - the read-back is evidence; the turn's own work is already kept
            self.shared.tell(f"Eye's book: the read-back of this turn's first upgraded tensor could not be owed ({error}).")
        freed = int(value.get("pages_before", 0)) - int(value.get("pages_after", 0))
        if freed <= 0 and not value.get("gain_bytes") and not value.get("room_given_back"):
            return
        gb = 1024 ** 3
        self.shared.tell(f"Eye's book: pages {value['pages_before'] / gb:.2f} GB -> {value['pages_after'] / gb:.2f} GB; "
                         f"{value.get('room_given_back', 0) / gb:.2f} GB of room given back, "
                         f"{value.get('upgraded', 0)} tensors made smaller by {value.get('gain_bytes', 0) / gb:.2f} GB.")

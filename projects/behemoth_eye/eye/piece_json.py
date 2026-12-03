# WARP3/projects/behemoth_eye/eye/piece_json.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/piece_json.py
#  Used by   : projects/behemoth_eye/eye/warp_eye.py (WarpEye._json_if_changed:
#              every JSON file beside the Eye); eye/concept_web_parts.py
#              (Sections); eye/save_pace.py (ChangedFiles.write_pieces takes
#              the pieces); eye/tests/test_the_save_is_written_in_pieces.py.
#  Uses      : stdlib json.
#  Description:
#    A JSON FILE GIVEN OUT PIECE BY PIECE. The save made each file's whole
#    text in memory before writing it. Measured 2026-11-12 on one real Eye
#    turn (state/control/commands/out/ramwatch_1536.txt): the turn held
#    5.9 GB, and the save took it to 8.3 GB - concept_web.json (621 MB) and
#    hierarchy.json (186 MB) made whole as text, then as bytes, beside the
#    file read whole to compare. Here the same bytes come out one member at
#    a time: the file's sections, and each member of a section, each let go
#    once it is written. The bytes are exactly those json.dumps gives.
#    Sections is a file whose sections are MADE one at a time too: each is
#    asked for when its turn comes and let go after it.
#    Raw (BUILD_LOG 2214) is a member whose JSON bytes are already made - a
#    section kept from the last write - given out as they are; it is told
#    where in the file its bytes began and how many there were, so the next
#    write can find them again.
#  User intention (Andrew, 2026-11-11 21:31): "I am noticing that the ram
#    save does not come from a smooth premise. It works in chunks of time and
#    not in the moment and that can cost so much over time. We need to work
#    in that direction even if we need to breake things into smaller parts"
#    (BUILD_LOG 1574.)
# ============================================================================
"""JSON given out a piece at a time, the same bytes json.dumps gives."""
from __future__ import annotations

import json


def _whole(value) -> bytes:
    """Intention: one member as json.dumps writes it."""
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def _key(key) -> bytes:
    """Intention: one key exactly as json.dumps writes it (a number or a truth as a key becomes its word)."""
    return json.dumps({key: 0}, ensure_ascii=False)[1:-4].encode("utf-8")


class Sections:
    """A file whose sections are made one at a time: (name, maker) in the file's order.

    Intention: a maker is called when its section's turn comes, and what it made is let go once written. A maker
    may hand back a list, a dict, a plain value, or something that gives its members one by one (written as a list).
    """

    def __init__(self, makers) -> None:
        """Intention: the sections, in order, each with what makes it."""
        self.makers = list(makers)


class Raw:
    """A member whose JSON bytes are already made, given out as they are.

    Intention (BUILD_LOG 2214; save_phases.jsonl 2026-11-23: hierarchy.json's 452 MB of relations made again in
    ~100 s of every save while the relations had not moved): `chunks` gives the bytes, in order, exactly as the
    member's JSON; `told(start, length)` is called once they are all out, with where in the file they began.
    """

    def __init__(self, chunks, told=None) -> None:
        """Intention: the bytes to give out, and who to tell where they went (or no one)."""
        self.chunks = chunks
        self.told = told


class PieceJson:
    """One value's JSON, a piece at a time."""

    def __init__(self, value) -> None:
        """Intention: the value to write; nothing is made yet. `at` counts the bytes given out so far."""
        self.value = value
        self.at = 0

    @property
    def once(self) -> bool:
        """Intention: whether the pieces can be gone over only once (a file whose sections are made as it goes)."""
        return isinstance(self.value, Sections)

    def pieces(self):
        """Intention: the bytes of the file, in order - its sections, and each member of a section, one by one;
        `at` counted as they go (BUILD_LOG 2214), so a Raw member knows where it began."""
        self.at = 0
        inner = self._sections(self.value) if isinstance(self.value, Sections) else self._of(self.value, members=True)
        for piece in inner:
            self.at += len(piece)
            yield piece

    def _raw(self, value: Raw):
        """Intention (BUILD_LOG 2214): made bytes given out as they are; then told where they began and how long."""
        start, length = self.at, 0
        for chunk in value.chunks:
            length += len(chunk)
            yield chunk
        if value.told is not None:
            value.told(start, length)

    def _sections(self, sections: Sections):
        """Intention: each section made, written member by member, and let go before the next is made."""
        yield b"{"
        first = True
        for name, maker in sections.makers:
            yield (b"" if first else b", ") + _key(name) + b": "
            first = False
            yield from self._of(maker(), members=False)
        yield b"}"

    def _of(self, value, members: bool):
        """Intention: a dict or a list written one member at a time (its members' own members too when `members`);
        anything else whole."""
        if isinstance(value, Raw):
            yield from self._raw(value)
        elif isinstance(value, Sections):
            yield from self._sections(value)
        elif isinstance(value, dict):
            yield b"{"
            first = True
            for key, inner in value.items():
                yield (b"" if first else b", ") + _key(key) + b": "
                first = False
                yield from self._of(inner, members=False)
            yield b"}"
        elif isinstance(value, (list, tuple)) or (not isinstance(value, (str, bytes, int, float, bool, type(None)))
                                                  and hasattr(value, "__next__")):
            yield b"["
            first = True
            for inner in value:
                if not first:
                    yield b", "
                first = False
                # A flat relation row or edge is one record, not the entire nested section.
                # Keep the fast JSON encoder for such records; descend into nested containers.
                values = inner.values() if isinstance(inner, dict) else inner if isinstance(inner, (list, tuple)) else None
                if values is not None and all(isinstance(v, (str, int, float, bool, type(None))) for v in values):
                    yield _whole(inner)
                else:
                    yield from self._of(inner, members=False)
            yield b"]"
        else:
            yield _whole(value)

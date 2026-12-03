# WARP3/warp2/store/notes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/notes.py
#  Used by   : warp2/store/tests/test_a_note_says_what_it_proves_and_what_it_does_not.py; the turn that writes
#              notes over the bottom layer, the turn that infers a layer above them, and the judging system
#              that picks between contenders (warp2/make/judges.py).
#  Uses      : warp2/store/store.py (assert_fact, current, as_source - a note is ordinary facts and nothing
#              new); warp2/tags/grounding.py (of_thing - what the store grades a contender at);
#              warp2/store/layers.py (a note's layer is one above what it is about, for free);
#              (stdlib) hashlib.
#  Description:
#    A NOTE ABOUT ONE PIECE OF DATA, AND THE FOUR THINGS IT HAS TO SAY.
#    Andrew, 2026-12-01: "the inference layers that start with notes about each piece of data and give the
#    shortest full accurate description of what in in there followed by what it proves what it doesn't and what
#    it infers."
#    So a note holds exactly four things and is refused without the first:
#      * SAYS           - the shortest full accurate description of what is in there
#      * PROVES         - what it proves
#      * DOES NOT PROVE - what it does not
#      * INFERS         - what it infers
#    IT IS ORDINARY FACTS AND NOT A NEW SHAPE. The note is a subject; it `derives` the data it is about, which is
#    one of the store's own ten relations; its four parts are attribute facts. Three things then come free and
#    none of them had to be built here: every fact is GRADED AS IT IS WRITTEN, so the confidence tags are
#    already on it; the tag system sees it like any other subject, so the upkeep that redoes tags redoes these;
#    and because it `derives` the data, warp2/store/layers.py puts it one layer above without being told.
#    A CONTENDER IS JUST ANOTHER NOTE. "all models propose corrections with that becoming a contender for what
#    should be there" - so a note's name carries WHO WROTE IT. One maker writing twice about the same data
#    improves its own note; a second maker writing about it stands beside the first, and `notes_on` gives them
#    all with what each is worth. Nothing had to be invented for contending, and the judging system that already
#    picks between several models' answers is the thing that picks here too.
#    WHAT IS NOT HERE: nothing in this file decides what a note should SAY. That is the maker's work, and this
#    is only the shape it has to come in, so that a reader can trust what it finds.
#  User intention (Andrew, 2026-12-01): the inference layers over the kept-compressed bottom layer, with
#    confidence tags redone in upkeep and every model's correction a contender. BUILD_LOG 2499.
# ============================================================================
"""A note about one piece of data: what is in it, what it proves, what it does not, and what it infers."""
from __future__ import annotations

import hashlib

# Intention: the four things a note says, named once here so a writer and a reader cannot spell them apart.
SAYS = "says"
PROVES = "proves"
DOES_NOT_PROVE = "does_not_prove"
INFERS = "infers"
PARTS = (SAYS, PROVES, DOES_NOT_PROVE, INFERS)
# Intention: who wrote it, which is what makes one note a contender against another rather than a replacement.
BY = "by"
ABOUT = "derives"
HOME = "note"


def name_for(about: str, by: str) -> str:
    """Intention: a note's own name, made from what it is about and who wrote it, so the same maker writing again
    about the same data improves ITS OWN note while another maker's note stands beside it.

    The names are hashed short because what a note is about can be a long path and a subject is read by people.
    """
    short = hashlib.blake2b(f"{about}\n{by}".encode("utf-8"), digest_size=8).hexdigest()
    return f"{HOME}:{short}"


def write(store, about: str, by: str, says: str, proves: str = "", does_not_prove: str = "",
          infers: str = "", level: int | None = None) -> str:
    """Intention: one note written, and its name back. A note with nothing to say about what is in the data is
    refused - that part is the whole reason a note exists, and an empty one would be read as a real reading.

    The parts that are empty are simply not written: a note that proves nothing says so by having no `proves`,
    which is read back as empty, rather than by a word standing in for silence.

    `level` is WHO IS SPEAKING, and it is what makes a note contend. Given, every fact of the note is graded as
    coming from that source (`as_source`), so `notes_on` can put the contenders in order and the judging system
    has something to choose on. Left out, the note is written ungraded - which is right for a note nobody is
    standing behind yet, and `notes_on` says so by giving its confidence as nothing.
    """
    if not str(says).strip():
        raise ValueError("a note must say what is in the data; the other three parts may be empty")
    note = name_for(about, by)
    if level is None:
        _put(store, note, about, by, says, proves, does_not_prove, infers)
        return note
    with store.as_source(int(level)):
        _put(store, note, about, by, says, proves, does_not_prove, infers)
    return note


def _put(store, note: str, about: str, by: str, says: str, proves: str, does_not_prove: str,
         infers: str) -> None:
    """Intention: the facts of one note, written in one place so the graded and ungraded ways cannot differ in
    what they write - only in what the store grades it at."""
    # Intention (BUILD_LOG 2526): A NOTE SAYS WHAT KIND OF THING IT IS, like everything else in the KG. Without it
    # a count by kind said there were none, the Library's "by type" could not show them, and the retiring gate -
    # which tells gathered data from the machine's own guesses by kind - could not see a note as either.
    store.assert_fact(note, "has", attr="kind", value=HOME)
    store.assert_fact(note, ABOUT, about)
    store.assert_fact(note, "has", attr=BY, value=str(by))
    for part, text in ((SAYS, says), (PROVES, proves), (DOES_NOT_PROVE, does_not_prove), (INFERS, infers)):
        if str(text).strip():
            store.assert_fact(note, "has", attr=part, value=str(text))


def read(store, note: str) -> dict:
    """Intention: a note's four parts and who wrote it, as plain text, with a part never written read as empty -
    so a reader has the same four questions answered for every note there is."""
    out = {part: "" for part in PARTS}
    out[BY] = ""
    for row in store.current(subject=note):
        # Intention: a row's ATTRIBUTE NAME is under "attr"; "key" is the fact's own identity and reading that
        # by mistake finds no part at all, which is exactly what it did the first time this was run.
        attr = row.get("attr")
        if attr in out:
            out[attr] = "" if row.get("value") is None else str(row.get("value"))
    return out


def about(store, note: str) -> list:
    """Intention: what this note is about - what it was made from. More than one when a note was written over
    several pieces of data at once, which is what the layers above the first are made of."""
    return sorted(row["object"] for row in store.current(subject=note, relation=ABOUT) if row.get("object"))


def notes_on(store, data: str) -> list:
    """Intention: EVERY note on this piece of data, which is the contenders for what should be there - each with
    its name, who wrote it, and WHAT THE STORE GRADES IT AT. Best graded first, and by name after that so the
    order never depends on the order they were written.

    The grade is the store's own (`grounding.of_thing` - the best grade of what is true of the note now) and not
    a number this file works out. Every fact is graded as it is written, so the worth of a contender is already
    there; reading a row's `confidence` field instead finds nothing, because that field is what a WRITER passed
    and the grade is kept apart from it.
    """
    from warp2.tags import grounding
    out = []
    for row in store.current(relation=ABOUT, obj=data):
        note = row["subject"]
        held = read(store, note)
        out.append({"note": note, BY: held[BY], "grade": int(grounding.of_thing(store, note)), **held})
    out.sort(key=lambda one: (-one["grade"], one["note"]))
    return out


def written_on(store) -> set:
    """Intention: every piece of data that already has a note, in one question - what a turn takes away from the
    layer it is working so it never writes the same note twice."""
    return {row["object"] for row in store.current(relation=ABOUT) if str(row["subject"]).startswith(HOME + ":")
            and row.get("object")}


def without_a_note(store, data) -> list:
    """Intention: the pieces of data with no note at all yet, in order - what the next turn is for."""
    held = written_on(store)
    return sorted(one for one in data if one not in held)


def says_about(store, notes) -> dict:
    """Intention: what a turn can say about the notes in its own words."""
    full = 0
    for note in notes:
        held = read(store, note)
        if all(held[part] for part in PARTS):
            full += 1
    return {"notes": len(list(notes)), "all_four_parts": full}

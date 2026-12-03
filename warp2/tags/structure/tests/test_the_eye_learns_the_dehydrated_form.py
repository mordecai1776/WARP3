# WARP3/warp2/tags/structure/tests/test_the_eye_learns_the_dehydrated_form.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/tests/test_the_eye_learns_the_dehydrated_form.py
#  Used by   : CHECK_FIXES.bat; bench/vm_tests.py.
#  Uses      : warp2/tags/structure/{lessons,web_tags,made_of}.py;
#              warp2/work/side/dehydrated_lessons.py (spread, progress); (stdlib) pathlib, tempfile.
#  Description:
#    THAT THE LESSON IS HONEST. The whole worth of teaching the Eye the dehydrated form rests on one thing: the
#    lesson must hold only what was knowable BEFORE the part, and the right answer must be the way that actually
#    won on it. These tests hold that line, and hold the parts of a web tag to being the form and the filled
#    places the book itself gives. No Eye is loaded here - a stand-in stands where it goes, because what is being
#    checked is what it is TOLD, not what it learns.
#  User intention (Andrew, 2026-12-01): "have the eye training on the dehydrated form" - and his standing rule
#    that every change gets its tests. BUILD_LOG 2483.
# ============================================================================
"""That the dehydrated lessons tell the Eye only what was knowable, and the right answer that really won."""
from __future__ import annotations

import tempfile
from pathlib import Path

from warp2.tags.structure import lessons, web_tags
from warp2.tags.structure.made_of import Made
from warp2.work.side.dehydrated_lessons import DehydratedLessonsStep, better_form, spread, whole_tags


class StandInEye:
    """Intention: an Eye that only remembers what it was told, so a test can read it back."""

    class Concepts:
        """Intention: the parts the Eye knows of, and what each was said to be."""

        def __init__(self) -> None:
            """Intention: none known yet."""
            self.pairs: dict = {}

        def define(self, name, what_it_is, where_from) -> None:
            """Intention: a part made, with what it is written down."""
            self.pairs[f"warp:{name}"] = (what_it_is, where_from)

    def __init__(self) -> None:
        """Intention: nothing taught yet."""
        self.concepts = self.Concepts()
        self.sets: list = []

    def named(self, name) -> str:
        """Intention: the Eye's own name for a part the warp asked for."""
        return f"warp:{name}"

    def train_set(self, name, pieces, limit=1, seconds=0.0) -> dict:
        """Intention: the lessons taken, and a plain pair of readings back."""
        self.sets.append((name, list(pieces)))
        return {"right_before": 0.5, "right_after": 0.75}


class StandInWarp:
    """Intention: the warp's door to the Eye, keeping each piece as the words it was handed."""

    def __init__(self) -> None:
        """Intention: a stand-in Eye and nothing else."""
        self.eye = StandInEye()

    def piece(self, array, modality):
        """Intention: the piece as it came, so a test can read what the Eye was shown."""
        return (modality, array)


class StandInBook:
    """Intention: a book of web tags, held the way the real book holds them - A LIST, where a tag IS its place in
    the list. It is a list here on purpose: asked for a key instead of an index, the real book quietly answered
    nothing for every tag in the record, and a stand-in dict would have hidden that."""

    def __init__(self, tags: list) -> None:
        """Intention: `tags` is [(form, ((place, value), ...)), ...] - the shape the real book gives."""
        self.web_tags = list(tags)


def nothing_in_common(how_many: int, seed: int = 99) -> list:
    """Intention: numbers with no pattern of any kind, made the same way every time so a measurement is exact.
    A stream that merely climbs is not patternless - the step way says a climbing stream almost for nothing."""
    out, at = [], seed
    for _ in range(how_many):
        at = (1103515245 * at + 12345) % (2 ** 31)
        out.append(at)
    return out


def test_a_lesson_holds_nothing_of_the_answer():
    """Intention: the Eye is shown the kind and what last stood there. If the way it is meant to call were in
    the words, it would be reading the answer off its own question and would learn nothing."""
    said = lessons.said({"kind": "53:4", "last": 11, "part": 12, "way": "in its kind", "chances": [0.1, 0.2, 0.3]})
    text = repr(said)
    assert "53:4" in text and "11" in text
    for way in ("plain", "in its kind", "after its kind's last"):
        assert way not in text


def test_a_part_nothing_could_have_said_is_no_lesson_but_is_still_learned_from():
    """Intention: where no way could have said a part - its value never met AND no step to reach it by - there is
    no right answer to learn. It must still move the counts on, or every later lesson would be told a history
    that never happened."""
    made = Made(lambda thing: (("only", thing),))
    rows = lessons.rows_of(made, ["a", "b", "c"])     # words: no value met, and no step between words
    assert rows == []
    assert made.last["only"] == "c"                   # and every one of them was learned from
    again = lessons.rows_of(made, ["a", "b", "c"])
    assert len(again) == 3                            # met before now, so each is a lesson


def test_a_part_never_met_is_a_lesson_when_its_step_could_have_said_it():
    """Intention: Andrew's idea makes a lesson where there was none. A number nobody has seen is still said by
    the step from the last one, so there IS a right answer - and it is the step way."""
    made = Made(lambda thing: (("clock", thing),))
    rows = lessons.rows_of(made, range(0, 400, 7))
    assert len(rows) >= 50                            # new values all the way through, and lessons all the same
    assert all(row["way"] == "by its kind's step" for row in rows[10:])
    assert len(made.first.met) == len(range(0, 400, 7))   # not one value was ever met twice


def test_the_right_answer_is_the_way_that_really_won_on_that_part():
    """Intention: the lesson's way must be the way the dehydration itself would have trusted at that moment -
    asked before the part is learned from, never after."""
    made = Made(lambda thing: (("slot", str(thing % 4)),))
    rows = lessons.rows_of(made, range(40))
    checking = Made(lambda thing: (("slot", str(thing % 4)),))
    for thing in range(40):
        for kind, part in checking.parts_of(thing):
            fresh = checking.first.new(part)
            says = checking.says_for(kind, part, fresh=fresh)
            checking.mixed.said(says)
            if fresh and checking.step(kind, part) is None:
                checking.learned(kind, part)
                continue
            best = checking.mixed.names[max(range(len(says)), key=lambda at: says[at])]
            row = rows.pop(0)
            assert row["way"] == best and row["part"] == part
            checking.learned(kind, part)
    assert rows == []


def test_a_web_tag_is_its_form_and_the_places_it_fills():
    """Intention: Andrew's rule - a web tag is not an atom. Its parts are which form it has and one part a
    filled place, each place in the kind of that place of that form, so two tags of different forms never teach
    each other."""
    book = StandInBook([(53, ((4, 11), (9, 2))), (53, ((4, 11), (9, 5))), (12, ((0, 1),))])
    made_of = web_tags.parts_of(book)
    assert made_of(0) == ((web_tags.WHICH_FORM, 53), ("53:4", 11), ("53:9", 2))
    assert made_of(1)[1] == made_of(0)[1]                 # same place of the same form - comparable
    assert made_of(2)[1][0] != made_of(0)[1][0]           # a different form's place is a different kind


def test_a_tag_the_book_does_not_hold_is_one_whole_part():
    """Intention: nothing in the record may become unsayable because the book is missing a tag. It says itself,
    plainly, as a thing of one part with no kind."""
    made_of = web_tags.parts_of(StandInBook([]))
    assert made_of(4096) == ((None, 4096),)
    assert web_tags.parts_of(StandInBook([(1, ())]))(-1) == ((None, -1),)   # and not Python's last-item lookup


def test_the_lessons_are_taken_evenly_across_the_segment():
    """Intention: the first lessons of a segment are the ways' cold start, where every way is still guessing.
    Taking only those would teach the Eye the cold start and nothing of the rest."""
    rows = list(range(1000))
    picked = spread(rows, 5)
    assert picked == [0, 200, 400, 600, 800]
    assert spread(rows, 0) == rows and spread(rows, 5000) == rows
    assert len(spread(rows, 997)) == 997


def test_nothing_waiting_teaches_nothing_and_makes_no_part():
    """Intention: a turn with no lesson must not make the Eye a part it has nothing to put in - an empty part
    would answer questions it was never taught."""
    warp = StandInWarp()
    said = lessons.teach(warp, [], seconds=0.0)
    assert said["taught"] == 0 and warp.eye.concepts.pairs == {} and warp.eye.sets == []


def test_the_part_is_made_the_first_time_with_what_it_is():
    """Intention: a part of the Eye is a concept of its own with its meaning written down, not a nameless holder
    - and it is made once, not again on every turn."""
    warp = StandInWarp()
    rows = [{"kind": "53:4", "last": 1, "part": 2, "way": "plain", "chances": [0.3, 0.2, 0.1]}]
    lessons.teach(warp, rows)
    held = warp.eye.concepts.pairs[warp.eye.named(lessons.NAME)]
    assert held[0] == lessons.WHAT_IT_IS and held[1] == "the dehydration"
    lessons.teach(warp, rows)
    assert len(warp.eye.concepts.pairs) == 1 and len(warp.eye.sets) == 2


def test_the_way_asked_about_is_the_one_that_won_most():
    """Intention: the Eye is taught a yes or no, so one way has to be the thing asked about. It is the way that
    won most often in these lessons, which is the one there is most to learn about."""
    rows = ([{"kind": "a", "last": 1, "part": 2, "way": "in its kind", "chances": []}] * 7
            + [{"kind": "a", "last": 1, "part": 3, "way": "plain", "chances": []}] * 2)
    warp = StandInWarp()
    said = lessons.teach(warp, rows)
    assert said["asked_about"] == "in its kind"
    yeses = [bool(yes) for _piece, yes in warp.eye.sets[0][1]]
    assert sum(yeses) == 7 and len(yeses) == 9


def test_where_it_got_to_goes_round_the_record_and_counts_the_round():
    """Intention: when every segment has been read it starts again at the oldest, and says which round it is on -
    so a reader can tell a first pass from a tenth without any step having to be told how many to do."""
    with tempfile.TemporaryDirectory() as folder:
        state = Path(folder)
        assert lessons.where_it_got_to(state) == {}
        lessons.keep_where_it_got_to(state, {"segments_read": 3, "segments": 3, "round": 1})
        held = lessons.where_it_got_to(state)
        assert held["segments_read"] == 3
        names = ["a", "b", "c"]
        assert names[held["segments_read"] % len(names)] == "a"       # round again, at the oldest
        assert held["segments_read"] // len(names) + 1 == 2           # and it is the second round


def test_a_turn_that_taught_nothing_keeps_the_step_its_old_score():
    """Intention: it is a learning step, so its share follows how much the part is still getting better. A turn
    with no readings must say None and not zero, or one quiet turn would read as a step that has stopped."""
    assert DehydratedLessonsStep.progress(None, {"right_before": 0.5, "right_after": 0.75}) == 0.25
    assert DehydratedLessonsStep.progress(None, {"taught": 0}) is None
    assert DehydratedLessonsStep.progress(None, None) is None
    assert DehydratedLessonsStep.progress(None, {"right_before": 0.8, "right_after": 0.6}) == 0.0


def test_which_form_the_eye_is_taught_on_is_read_and_not_assumed():
    """Intention: the Eye must be taught on the form the record would actually use, which is whichever one
    measures smaller. On the live record's web tags that turned out to be the WHOLE tag - 388,786 bits against
    509,178 as its parts - so a package that assumed the split would have taught the Eye about a representation
    the record does not use. (Read as whole ENTRIES rather than tags the answer goes the other way: there the
    fields win by 2.7 times. Which is the point - it is read, not assumed.)"""
    # Intention: the SAME tag stream both times - scrambled over a wide range, as a real segment's are - so the
    # only thing that differs is whether the places repeat. Anything else and the two readings would not be
    # comparable.
    tags = [value % 4000 for value in nothing_in_common(600)]
    never = StandInBook([(1, ((0, at), (1, at * 7 + 1), (2, at * 13 + 2))) for at in range(4000)])
    made_of, how = better_form(never, tags)
    assert how["better"] == "whole" and made_of is whole_tags
    assert how["whole_bits"] < how["parts_bits"] and how["parts_a_thing"] == 4.0
    # Intention: and where the places DO repeat, the same reading picks the split instead - nothing is assumed.
    repeating = StandInBook([(1, ((0, at % 3), (1, at % 4), (2, at % 5))) for at in range(4000)])
    made_of, how = better_form(repeating, tags)
    assert how["better"] == "its parts" and made_of is not whole_tags
    assert how["parts_bits"] < how["whole_bits"]


def test_a_whole_tag_is_one_part_of_no_kind():
    """Intention: the whole form has to be the SAME arithmetic with one kind for everything, or the two numbers
    would differ by more than whether the tag was taken apart."""
    assert whole_tags(781) == ((None, 781),)


class TrainingBudgetExpired(TimeoutError):
    """Intention: stands for the Eye's own out-of-time error, matched by name as the real one is."""


class OutOfTimeEye(StandInEye):
    """Intention: an Eye whose map runs out of time before its first round, as the live one did 2026-12-02."""

    def __init__(self) -> None:
        """Intention: nothing taught yet, and no block taught yet."""
        super().__init__()
        self.blocks: list = []

    def train_set(self, name, pieces, limit=1, seconds=0.0) -> dict:
        """Intention: the map out of time, with the examples kept - the Eye's own words."""
        raise TrainingBudgetExpired("eye training budget exhausted; examples retained")

    def block_set(self, name, pieces, made=0) -> dict:
        """Intention: the lessons taken as one block."""
        self.blocks.append((name, list(pieces)))
        return {"right_before": 0.5, "right_after": 0.6}


def test_a_turn_out_of_time_still_teaches_as_a_block():
    """Intention (BUILD_LOG 2514): out of time before the first round, the turn still teaches - as one weighted
    block - and says so, instead of the whole turn failing and the same segment failing again next turn."""
    warp = StandInWarp()
    warp.eye = OutOfTimeEye()
    rows = [{"kind": "1:0", "last": 3, "part": 4, "way": "plain", "chances": [0.1]},
            {"kind": "1:0", "last": 4, "part": 5, "way": "in its kind", "chances": [0.2]},
            {"kind": "1:0", "last": 5, "part": 6, "way": "plain", "chances": [0.3]}]
    said = lessons.teach(warp, rows, seconds=1.0, limit=1)
    assert len(warp.eye.blocks) == 1 and len(warp.eye.blocks[0][1]) == 3
    assert said["taught"] == 3 and said["taught_as"].startswith("block")
    assert said["right_after"] == 0.6


def test_any_other_failure_still_goes_on_up():
    """Intention: only the Eye's out-of-time is caught; a real fault is never hidden as a block."""
    warp = StandInWarp()

    def broken(name, pieces, limit=1, seconds=0.0):
        raise ValueError("a real fault")
    warp.eye.train_set = broken
    try:
        lessons.teach(warp, [{"kind": "1:0", "last": 1, "part": 2, "way": "plain", "chances": [0.1]}])
    except ValueError:
        return
    raise AssertionError("a real fault was hidden")

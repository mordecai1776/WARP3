# WARP3/warp2/builders/tests/test_the_record_is_read_whole_and_part_by_part.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/builders/tests/test_the_record_is_read_whole_and_part_by_part.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/builders/{entries,by_area}.py.
#  Description:
#    Two things the scoreboard could not do, both measured on 2026-12-18:
#      * of 2,763 numbered headings it read 2,705 and missed 49, among them
#        every entry from 3017 to 3064 - those are written "## 3044 - a title
#        (2026-12-18, Claude session)", with no dot after the number, and the
#        reader needed the dot. A heading it cannot read is a build nobody is
#        scored for.
#      * one worker signed itself five ways ("Claude", "Claude, hourly run",
#        "Claude, chat session", "Claude, 2026-12-08", "Claude, asked by
#        Andrew") and each was scored as a different builder.
#    And one thing it could not answer: who should answer for ONE PART of the
#    tree. by_area keeps the same entries and the same marks part by part.
#  User intention (Andrew, 2026-12-17 21:58): "see what you are all best at
#    and segregate models to continuous task such as one for the gui one for
#    model research and one for another part."
# ============================================================================
from __future__ import annotations

from warp2.builders.by_area import ByArea, area_of
from warp2.builders.entries import Entry, how_of, worker_of


class _Named:
    """Intention: an entry that names whichever files a test wants, without a tree behind it."""

    def __init__(self, number: int, author: str, files) -> None:
        """Intention: its number, who wrote it, and the parts of the tree it names."""
        self.number = number
        self.author = author
        self._files = list(files)

    @property
    def worker(self) -> str:
        """Intention: the one worker this author line belongs to."""
        return worker_of(self.author)

    def files(self, root=None):
        """Intention: the files this entry names."""
        return list(self._files)


def _read(line: str) -> Entry:
    """Intention: one heading read the way the record reader reads it."""
    from warp2.builders.entries import HEADING
    found = HEADING.match(line)
    assert found, f"not read at all: {line}"
    number, title, date, author = found.groups()
    return Entry(int(number), title.strip(), (author or "Claude").strip(), date or "", "", 1)


def test_a_heading_with_a_dot_after_its_number_is_read_as_before():
    """Intention: the shape the reader was written for still reads the same."""
    said = _read("## 997. The thing was done - 2026-10-30 (Antigravity)")
    assert said.number == 997 and said.date == "2026-10-30" and said.worker == "Antigravity"


def test_a_heading_with_no_dot_after_its_number_is_read_too():
    """Intention: every entry from 3017 to 3064 is written this way and none of them was read."""
    said = _read("## 3044 - the house takes whatever weights a repository has (2026-12-18, Claude session)")
    assert said.number == 3044 and said.worker == "Claude" and said.how == "2026-12-18, session"


def test_one_worker_signing_itself_five_ways_is_one_worker():
    """Intention: five author lines were five builders with five scores; they are one builder now."""
    for said in ("Claude", "Claude, hourly run", "Claude, chat session", "Claude, 2026-12-08",
                 "Claude, asked by Andrew"):
        assert worker_of(said) == "Claude"
    assert worker_of("Antigravity, hourly run") == "Antigravity"
    assert worker_of("the gate") == "the gate"


def test_what_the_author_said_besides_the_worker_is_kept():
    """Intention: naming the worker must not lose how it was working."""
    assert how_of("Claude, hourly run") == "hourly run"
    assert how_of("Antigravity, hourly run") == "hourly run"
    assert how_of("Claude") == ""


def test_an_author_naming_no_known_worker_is_given_back_as_written():
    """Intention: an unknown name is never guessed into a known one."""
    assert worker_of("somebody new") == "somebody new"


def test_a_part_of_the_tree_is_the_first_two_steps_of_a_path():
    """Intention: the parts are the shape the tree already has, not a list someone wrote once."""
    assert area_of("warp2/house/text_runner.py") == "warp2/house"
    assert area_of("projects/behemoth_eye/eye/space.py") == "projects/behemoth_eye"
    assert area_of("design/tests/test_andrews_design.py") == "design/tests"
    assert area_of("CHECK_FIXES.bat") == "CHECK_FIXES.bat"


def _by_area(tmp_path):
    """Intention: four entries over two parts, one of them marked, with no tree or state behind them."""
    entries = [_Named(1, "Claude, hourly run", ["warp2/house/a.py"]),
               _Named(2, "Claude", ["warp2/house/b.py", "warp2/tags/c.py"]),
               _Named(3, "Antigravity", ["warp2/house/d.py"]),
               _Named(4, "Codex", ["warp2/tags/e.py"])]
    return ByArea(tmp_path, tmp_path / "state", entries=entries, marks={3: [("UNDONE", "undone by 9")]})


def test_the_same_entries_are_counted_part_by_part(tmp_path):
    """Intention: an entry naming two parts did work in both, so it counts in both."""
    counts = _by_area(tmp_path).counts()
    assert counts["Claude"]["warp2/house"] == {"entries": 2, "held": 2, "marked": 0}
    assert counts["Claude"]["warp2/tags"] == {"entries": 1, "held": 1, "marked": 0}
    assert counts["Antigravity"]["warp2/house"] == {"entries": 1, "held": 0, "marked": 1}


def test_who_should_answer_for_a_part_is_whoever_has_held_the_most_there(tmp_path):
    """Intention: the answer comes from the record, and a marked entry is not held work."""
    best = _by_area(tmp_path).best_at("warp2/house")
    assert [row["worker"] for row in best] == ["Claude", "Antigravity"]
    assert best[0]["held"] == 2 and best[1]["held"] == 0
    assert _by_area(tmp_path).best_at("warp2/nothing") == []


def test_a_part_is_scored_the_same_way_the_whole_tree_is(tmp_path):
    """Intention: one score, read in one place - a part uses scores.Score.of, not a sum of its own."""
    from warp2.builders.scores import Score
    by = _by_area(tmp_path)
    assert by.score_in("Claude", "warp2/house") == Score.of(2, 0)
    # the same number whether the reading is handed in or made again
    assert by.score_in("Claude", "warp2/house", by.counts()) == Score.of(2, 0)
    assert by.best_at("warp2/house")[0]["score"] == by.score_in("Claude", "warp2/house")
    assert by.score_in("Antigravity", "warp2/house") == Score.of(1, 1)
    assert by.score_in("Codex", "warp2/house") == 0.0


def test_adding_up_the_parts_says_so_plainly(tmp_path):
    """Intention: an entry that named two parts is in both, so the sum is bigger than the entries written."""
    added = _by_area(tmp_path).whole("Claude")
    assert added["entries"] == 3 and added["counts_an_entry_once_per_part"] is True

# WARP3/warp2/builders/tests/test_a_part_of_the_tree_is_given_to_whoever_keeps_it.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/builders/tests/test_a_part_of_the_tree_is_given_to_whoever_keeps_it.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/builders/{owners,brief,notes}.py.
#  Description:
#    Nine workers, one set of rules, no part of their own - so the same part
#    gets rebuilt by three hands and nobody answers for it. A part is now
#    given to whoever has HELD the most work in it (installed work no later
#    entry came back to), re-measured every time, with both counts kept so
#    nobody has to take it on trust. A part nobody has held work in is given
#    to nobody and says so. Owning is not a fence: everyone may still change
#    any part; the owner is the one that has to keep it - its pieces the best
#    that can be there, and still doing what their notes say they are for. A
#    part whose package states no intention says that too, because a part
#    nobody ever said the purpose of cannot be kept to its purpose.
#  User intention (Andrew, 2026-12-17 21:58): "segregate models to continuous
#    task ... where when we build that model makes sure the parts of that part
#    it is looking into is the best that can be there and follows the
#    intentions of why it is there."
# ============================================================================
from __future__ import annotations

from warp2.builders.brief import Brief
from warp2.builders.notes import header_of
from warp2.builders.owners import Owners


class _Reading:
    """Intention: a part-by-part reading handed in, so no record or tree is needed."""

    def __init__(self, rows) -> None:
        """Intention: {part: [{worker, held, entries, score}]}, best first."""
        self.rows = rows

    def areas(self):
        """Intention: the parts this reading names."""
        return list(self.rows)

    def best_at(self, area):
        """Intention: who has held the most in one part."""
        return list(self.rows.get(area, []))


def _owners(tmp_path, rows):
    """Intention: an Owners over a tree that holds nothing but what a test puts in it."""
    return Owners(tmp_path, tmp_path / "state", by_area=_Reading(rows))


def test_a_part_goes_to_whoever_has_held_the_most_in_it(tmp_path):
    """Intention: held work, not entries written - a worker with more entries and none held does not get the part."""
    owners = _owners(tmp_path, {"warp2/house": [{"worker": "Claude", "held": 11, "entries": 96, "score": 0.8},
                                                {"worker": "Codex", "held": 0, "entries": 120, "score": 0.0}]})
    given = owners.give_out("2026-12-18")
    assert given["warp2/house"]["worker"] == "Claude"
    assert "held the most work here (11 of 96 entries)" in given["warp2/house"]["why"]
    assert owners.owner_of("warp2/house") == "Claude"


def test_a_part_nobody_has_held_work_in_is_given_to_nobody(tmp_path):
    """Intention: no owner is guessed from entries alone."""
    owners = _owners(tmp_path, {"warp2/ui": [{"worker": "Codex", "held": 0, "entries": 14, "score": 0.0}]})
    given = owners.give_out("2026-12-18")
    assert given["warp2/ui"]["worker"] == ""
    assert given["warp2/ui"]["why"] == "nobody has held work in this part yet"
    assert owners.owner_of("warp2/ui") == ""


def test_a_part_changes_hands_when_another_worker_passes_its_owner(tmp_path):
    """Intention: re-measured every time, with both counts and the day it changed kept."""
    owners = _owners(tmp_path, {"warp2/tags": [{"worker": "Claude", "held": 9, "entries": 83, "score": 0.7}]})
    owners.give_out("2026-12-01")
    owners._by_area = _Reading({"warp2/tags": [{"worker": "Antigravity", "held": 12, "entries": 20, "score": 0.9},
                                               {"worker": "Claude", "held": 9, "entries": 83, "score": 0.7}]})
    given = owners.give_out("2026-12-18")
    assert given["warp2/tags"]["worker"] == "Antigravity"
    assert given["warp2/tags"]["was"] == {"worker": "Claude", "held": 9}
    assert given["warp2/tags"]["since"] == "2026-12-18" and "taken over from Claude" in given["warp2/tags"]["why"]


def test_an_owner_that_stays_keeps_the_day_it_was_given_the_part(tmp_path):
    """Intention: "since" says how long it has answered for the part, not when it was last counted."""
    rows = {"warp2/room": [{"worker": "Claude", "held": 23, "entries": 74, "score": 0.9}]}
    owners = _owners(tmp_path, rows)
    owners.give_out("2026-12-01")
    again = owners.give_out("2026-12-18")
    assert again["warp2/room"]["since"] == "2026-12-01"


def test_the_parts_one_worker_answers_for_are_read_back(tmp_path):
    """Intention: a worker's own list, for its brief."""
    owners = _owners(tmp_path, {"warp2/house": [{"worker": "Claude", "held": 2, "entries": 3, "score": 0.5}],
                                "warp2/ui": [{"worker": "Antigravity", "held": 1, "entries": 1, "score": 0.5}]})
    owners.give_out("2026-12-18")
    assert owners.areas_of("Claude") == ["warp2/house"]
    assert owners.areas_of("Antigravity") == ["warp2/ui"]
    assert owners.areas_of("Grok") == []


def test_a_header_is_read_as_its_fields(tmp_path):
    """Intention: a part says what it is there for in the words whoever built it wrote."""
    part = tmp_path / "warp2" / "thing"
    part.mkdir(parents=True)
    (part / "__init__.py").write_text(
        "# WARP3/warp2/thing/__init__.py\n"
        "#  Pathway   : WARP3/warp2/thing/__init__.py\n"
        "#  Description:\n"
        "#    What the thing does.\n"
        "#  User intention (Andrew, 2026-01-01): \"keep the thing small\"\n"
        "#    and never let it grow.\n"
        "from __future__ import annotations\n", encoding="utf-8")
    said = header_of(part / "__init__.py")
    assert said["Description"] == "What the thing does."
    # the field's name and whatever stands between it and its colon are dropped; the words said are kept
    assert said["User intention"] == '"keep the thing small" and never let it grow.'
    assert header_of(part / "nothing.py") == {}


def test_the_rule_lines_that_box_a_header_are_not_its_words(tmp_path):
    """Intention: a brief said "...how well it did". ==========================" because the box was read as words."""
    part = tmp_path / "warp2" / "boxed"
    part.mkdir(parents=True)
    (part / "__init__.py").write_text(
        "# =====================\n"
        "#  Pathway   : x\n"
        "#  User intention: keep it plain\n"
        "# =====================\n"
        "from __future__ import annotations\n", encoding="utf-8")
    assert header_of(part / "__init__.py")["User intention"] == "keep it plain"


def test_a_brief_carries_each_parts_own_stated_intention(tmp_path):
    """Intention: the words a worker is handed say what the part is for, unreworded."""
    part = tmp_path / "warp2" / "thing"
    part.mkdir(parents=True)
    (part / "__init__.py").write_text("#  Pathway   : x\n#  User intention: keep the thing small\n", encoding="utf-8")
    owners = _owners(tmp_path, {"warp2/thing": [{"worker": "Claude", "held": 4, "entries": 9, "score": 0.6}]})
    owners.give_out("2026-12-18")
    brief = Brief(owners)
    assert brief.intention_of("warp2/thing") == "keep the thing small"
    words = brief.words("Claude")
    assert "warp2/thing (held 4 of 9 entries here, since 2026-12-18)" in words
    assert "it is there for: keep the thing small" in words
    assert "Everyone may still change any part" in words


def test_a_part_that_states_no_intention_says_so_in_the_brief(tmp_path):
    """Intention: a part nobody ever said the purpose of cannot be kept to its purpose - that is worth seeing."""
    (tmp_path / "warp2" / "quiet").mkdir(parents=True)
    owners = _owners(tmp_path, {"warp2/quiet": [{"worker": "Claude", "held": 1, "entries": 1, "score": 0.5}]})
    owners.give_out("2026-12-18")
    words = Brief(owners).words("Claude")
    assert "NOTHING IS STATED - ask Andrew what this part is for" in words


def test_entries_that_name_no_file_are_a_part_of_nothing(tmp_path):
    """Intention: "(no part named)" was handed an owner like any folder; it is not a part of the tree."""
    owners = _owners(tmp_path, {"(no part named)": [{"worker": "Claude", "held": 525, "entries": 525, "score": 1.0}],
                                "warp2/house": [{"worker": "Claude", "held": 2, "entries": 3, "score": 0.5}]})
    given = owners.give_out("2026-12-18")
    assert "(no part named)" not in given and "warp2/house" in given


def test_a_file_in_a_folder_is_work_in_that_folder_not_a_part_of_its_own(tmp_path):
    """Intention: design/ANDREW_DESIGN.md was given an owner as though it were a package."""
    from warp2.builders.by_area import area_of
    assert area_of("design/ANDREW_DESIGN.md") == "design"
    assert area_of("design/tests/test_x.py") == "design/tests"
    assert area_of("warp2/house/text_runner.py") == "warp2/house"


def test_a_worker_with_no_part_is_told_so_plainly(tmp_path):
    """Intention: no part yet is not a refusal - work anywhere, and a part comes from holding work in it."""
    owners = _owners(tmp_path, {})
    owners.give_out("2026-12-18")
    assert "answers for no part of the tree yet" in Brief(owners).words("Grok")

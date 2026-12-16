# WARP3/warp2/webs/tests/test_meaning_steps_say_their_memory.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_meaning_steps_say_their_memory.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/webs/meaning_webs.py, warp2/webs/home.py.
#  Description:
#    Each step of a meaning-webs write says how much memory the process held
#    after it (GB), beside its seconds - in the turn's record and on the live
#    note - so the step that grows the runner (26 GB seen 2026-12-16) is seen.
#  User intention (Andrew, 2026-11-26 20:36): "it should not ever have to paws
#    for ram" - measure where the memory goes before fixing it (BUILD_LOG 3008).
# ============================================================================
from __future__ import annotations

STEPS = ("read_tags", "find_concepts", "read_standing", "clear_and_index", "gather_members",
         "match_names", "write_rows", "drop_gone_and_link", "carry_order", "commit")


def _small_terms(state):
    """Intention: a tiny term table, enough for one meaning web."""
    from warp2.webs.home import db
    con = db(state)
    with con:
        con.executemany("INSERT INTO term VALUES (?, ?)",
                        [(f"s{i}", t) for i in range(6) for t in (["kind:a", "kind:b"] if i < 4 else ["kind:a"])])
    con.close()


def test_the_record_names_each_steps_memory(tmp_path):
    """Intention: every step has a memory reading in GB in the record, in the steps' order."""
    from warp2.webs import meaning_webs
    _small_terms(tmp_path / "state")
    said = meaning_webs.write(tmp_path / "state")
    held = said["private_gb_after_step"]
    assert tuple(held) == STEPS
    assert all(isinstance(v, float) and v > 0 for v in held.values())


def test_the_live_note_carries_the_memory(tmp_path):
    """Intention: the live note names each finished step's memory, so a long write shows which step grew it."""
    import json
    from warp2.webs import meaning_webs
    _small_terms(tmp_path / "state")
    meaning_webs.write(tmp_path / "state")
    note = json.loads((tmp_path / "state" / "webs" / "meaning_step_now.json").read_text(encoding="utf-8"))
    assert list(note["private_gb_after_step"]) == list(STEPS)


def test_an_unreadable_memory_is_left_out_not_filled(tmp_path, monkeypatch):
    """Intention: when memory cannot be read the step keeps its seconds and has no memory line - none made up."""
    from warp2.webs import meaning_webs
    monkeypatch.setattr(meaning_webs, "own_private_gb", lambda: None)
    clock = meaning_webs.PartClock()
    clock.mark("a")
    assert clock.memory_dict() == {} and "a" in clock.as_dict()

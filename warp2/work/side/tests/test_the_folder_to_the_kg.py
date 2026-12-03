# WARP3/warp2/work/side/tests/test_the_folder_to_the_kg.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_folder_to_the_kg.py
#  Used by   : pytest (and WARP3/CHECK_FIXES.bat).
#  Uses      : warp2/work/side/to_the_kg.py (ToTheKg, ToTheKgStep, folder_of),
#              warp2/work/side/turns.py (ORDER), warp2/corpus/convert/state_text.py
#              (file_back), warp2/store/store.py (Store, store_home).
#  Description:
#    A file put in WARP3/to_the_kg/ is dehydrated into the KG's corpus, given
#    back byte for byte, named in the KG, and taken out of the folder; his
#    design is sent in once per change, each version under its own name; the
#    step is in the warp's turn order and is behind while the folder holds a
#    file. (BUILD_LOG 2258) Every file is dehydrated first - one that is not
#    text as its very bytes - never only compressed; a file whose part would
#    be bigger waits in the folder for the next turn.
#  User intention (Andrew, 2026-11-26): "Let's build a folder for all the new
#    ones from this side to go and dehydrated and compressed to the kg from
#    there." BUILD_LOG 2257. "Always dehydrated then compressed never just
#    compressed" - BUILD_LOG 2258.
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from warp2.corpus.convert.state_text import file_back
from warp2.store.store import Store, store_home
from warp2.work.side.to_the_kg import ToTheKg, ToTheKgStep, folder_of


def _tree(tmp_path, design=b"# his words\n" * 50):
    """Intention: a WARP3 with his design and a state folder."""
    root, state = tmp_path / "WARP3", tmp_path / "WARP3" / "state"
    (root / "design").mkdir(parents=True)
    state.mkdir()
    (root / "design" / "ANDREW_DESIGN.md").write_bytes(design)
    return root, state


def test_a_file_in_the_folder_goes_into_the_kg_proved_and_named(tmp_path):
    """Intention: the order - a handoff dropped in the folder is in the KG's corpus, the same bytes, named, gone."""
    root, state = _tree(tmp_path)
    handoff = ("# handoff\n" + "the warp is running and every step was ok\n" * 300).encode()
    (folder_of(root) / "2026-11-26-claude-handoff.md").write_bytes(handoff)
    done = ToTheKg(root, state)()
    assert done["did"] == "kept in the kg" and done["files_kept"] == 2 and done["left_in_folder"] == 0
    assert done["design_sent"].startswith("ANDREW_DESIGN-") and done["design_sent"].endswith(".md")
    assert file_back(state, "to_the_kg/2026-11-26-claude-handoff.md") == handoff
    assert not (folder_of(root) / "2026-11-26-claude-handoff.md").exists()
    store = Store(store_home(state))
    try:
        told = {str(f["attr"]): f["value"] for f in store.current(subject="to_the_kg/2026-11-26-claude-handoff.md")
                if f.get("attr")}
    finally:
        store.close()
    assert told["kind"] == "kept_file" and int(told["bytes"]) == len(handoff)
    print(f"\n  [OK] {done['files_kept']} files into the KG; corpus {done['corpus_bytes']} bytes")


def test_his_design_is_sent_once_per_change_each_version_kept(tmp_path):
    """Intention: unchanged - not sent again; changed - sent again under a new name, the old one still in the KG."""
    root, state = _tree(tmp_path)
    first = ToTheKg(root, state)()["design_sent"]
    assert ToTheKg(root, state)()["design_sent"] == ""
    (root / "design" / "ANDREW_DESIGN.md").write_bytes(b"# his words\n" * 50 + b"- a new order\n")
    import time
    time.sleep(1.1)
    second = ToTheKg(root, state)()["design_sent"]
    assert second and second != first
    assert file_back(state, f"to_the_kg/{first}") == b"# his words\n" * 50
    assert file_back(state, f"to_the_kg/{second}").endswith(b"- a new order\n")
    print(f"\n  [OK] design sent as {first}, then {second}")


def test_the_step_is_in_the_turn_order_and_behind_while_the_folder_holds_a_file(tmp_path):
    """Intention: the warp runs it each turn; it asks for the next turn while there is something to bring in."""
    from warp2.work.side.turns import ORDER
    assert ToTheKgStep in ORDER
    root, state = _tree(tmp_path)
    step = ToTheKgStep(SimpleNamespace(root=root, state=state, tell=lambda _said: None))
    assert step.behind()                                    # the design not sent yet
    step.body()
    assert not step.behind()
    (folder_of(root) / "note.md").write_text("a note from this side\n", encoding="utf-8")
    assert step.behind()
    print("\n  [OK] in ORDER; behind while the folder holds a file")


def test_every_file_is_dehydrated_first_never_just_compressed(tmp_path):
    """Intention (Andrew, 2026-11-26: "Always dehydrated then compressed never just compressed"; BUILD_LOG 2258): a
    file that is not text, dropped beside text, is dehydrated into the text corpus as its very bytes - nothing is
    kept by the keeper of what is not text alone - and its part is coded (compressed) after."""
    from warp2.corpus.convert.state_text import text_parts
    root, state = _tree(tmp_path)
    picture = bytes(range(256)) * 40 + b"\x00\x01\x02" * 500
    (folder_of(root) / "measurement.bin").write_bytes(picture)
    (folder_of(root) / "notes.md").write_bytes(b"the same measured line again\n" * 2000)
    done = ToTheKg(root, state)()
    assert done["left_in_folder"] == 0 and done["files_kept"] == 3
    parts = text_parts(state, "to_the_kg")
    assert parts.type_of("to_the_kg/measurement.bin") == "bytes"
    assert file_back(state, "to_the_kg/measurement.bin") == picture
    assert not (state / "corpus" / "kinds" / "to_the_kg").exists(), "nothing was only compressed"
    print(f"\n  [OK] a file that is not text dehydrated as bytes; corpus {done['corpus_bytes']} bytes")


def test_a_file_whose_part_would_be_bigger_waits_and_is_not_just_compressed(tmp_path):
    """Intention: alone and not made smaller by its part, a file stays in the folder (never put in bigger, never only
    compressed) and is tried again next turn, with what came in beside it."""
    import os
    root, state = _tree(tmp_path)
    ToTheKg(root, state)()                                    # his design sent and kept first
    noise = os.urandom(3000)
    (folder_of(root) / "noise.bin").write_bytes(noise)
    first = ToTheKg(root, state)()
    assert first["left_in_folder"] == 1 and (folder_of(root) / "noise.bin").exists()
    assert not (state / "corpus" / "kinds" / "to_the_kg").exists()
    (folder_of(root) / "log.md").write_bytes(b"a line said many times over\n" * 3000)
    second = ToTheKg(root, state)()
    assert second["left_in_folder"] == 0 and file_back(state, "to_the_kg/noise.bin") == noise
    print("\n  [OK] the lone file waited; with the next file it was dehydrated in")

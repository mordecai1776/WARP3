# WARP3/warp2/tags/dehydrated/tests/test_a_form_four_segment_lives_in_its_own_file.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/test_a_form_four_segment_lives_in_its_own_file.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/tags/dehydrated/whole_lane.py (WholeLane), warp2/corpus/convert/kg.py (keep_kg),
#              warp2/tags/dehydrated/small_to_deep.py (send_small); the small lane of
#              test_a_segment_is_kept_as_ratio_sets_and_opens_to_the_very_bytes.py.
#  Description:
#    THE CORPUS PATH, PROVEN FOR FORM 4 (the proof BUILD_LOG 2504/2505 said had to come before form 4 is asked
#    for). A lane asked for form 4 writes it; the turn's own next steps - the KG's corpus taking in segments and
#    the sending of small files away - are then run over it; and whatever those two do, every line of every
#    segment still comes back byte for byte, and a segment the corpus does not hold still has its own file.
#  User intention (Andrew, 2026-12-02 16:50): "then get started and do them all"; (2026-11-12): "The small form
#    of the kg should be the only thing there"; "all should be saved so none are lost".
# ============================================================================
from __future__ import annotations

from warp2.corpus.convert.kg import keep_kg, kg_parts
from warp2.tags.dehydrated.small_to_deep import send_small
from warp2.tags.dehydrated.tests.test_a_segment_is_kept_as_ratio_sets_and_opens_to_the_very_bytes import _lane
from warp2.tags.dehydrated.whole_lane import WholeLane


def _written(tmp_path):
    """Intention: a small record written by a lane asked for form 4; the lane, the originals, its record."""
    tags, originals = _lane(tmp_path)
    lane = WholeLane(tags, say=lambda _text: None, form=4)
    said = lane.run()
    assert said["done"] == len(originals) and not said["stopped"]
    return lane, originals, lane.record()


def test_a_lane_asked_for_form_4_reads_every_line_back(tmp_path):
    lane, originals, done = _written(tmp_path)
    assert all(done[name]["format"] in (2, 4) for name in originals)      # the smallest that opened back
    for name, raw in originals.items():
        assert b"".join(lane.read(name)) == raw


def test_after_the_corpus_and_the_sending_every_line_still_comes_back_and_nothing_unheld_is_freed(tmp_path):
    lane, originals, done = _written(tmp_path)
    taken = keep_kg(lane.home, say=lambda _line: None)
    sent = send_small(lane.home, tmp_path / "deep")
    assert not sent["why"], sent
    parts = kg_parts(lane.home)
    for name in originals:
        small = done[name]["small"]
        in_corpus, has_file = parts.holds(small), (lane.home / small).exists()
        assert in_corpus or has_file, f"{name}: neither in the corpus nor in its own file"
        if small in taken["left_as_they_are"]:
            assert has_file, f"{name}: left out of the corpus and its file was taken away"
    print("\n  formats written:", sorted(done[name]["format"] for name in originals), "| left out of the corpus:",
          len(taken["left_as_they_are"]), "| taken in:", taken["segments"], "| files sent away:", sent["sent"])
    fresh = WholeLane(lane.tags, say=lambda _text: None, form=4)           # a new reader, nothing remembered
    for name, raw in originals.items():
        assert b"".join(fresh.read(name)) == raw

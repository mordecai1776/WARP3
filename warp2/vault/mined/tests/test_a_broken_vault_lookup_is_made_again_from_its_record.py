# WARP3/warp2/vault/mined/tests/test_a_broken_vault_lookup_is_made_again_from_its_record.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/tests/test_a_broken_vault_lookup_is_made_again_from_its_record.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/vault/mined/{dig,home,points,small}.py; numpy.
#  Description:
#    BUILD_LOG 3001. On the PC a part's blocks file was found all zeros (part
#    207943, written 2026-12-14), and every read that reached it failed
#    ("cannot reshape array of size 3713 into shape (4,newaxis)") - and a
#    zeroed block whose size happened to split in four would have read back
#    wrong points with no error at all. A block must hold just the points the
#    look-up says; a broken look-up is moved aside into broken/ (kept) and the
#    part made again from its record, so the reads give the right places.
#  User intention (Andrew, 2026-11-20 05:38): "Look for ways to keep the vault small and still hold
#    where numbers are in the generation" - the record is what the look-up is made again from.
# ============================================================================
"""A broken look-up of a vault part is caught, kept aside, and the part is made again from its record."""
from __future__ import annotations

import numpy as np
import pytest

from warp2.vault.mined import points, small
from warp2.vault.mined.dig import dig
from warp2.vault.mined.home import mined_home


def _vault(tmp_path):
    """Intention: a small real vault, dug by the mine, with the points every part holds before anything breaks."""
    home = mined_home(tmp_path / "state")
    dig(home, 0.0)
    dig(home, 0.5)
    index = [i for i in points.indexes(home) if not points._plain(home, i)][-1]
    numbers, places = small.load(home, index, points.PLACE)
    assert numbers.size > 0
    return home, index, numbers, places


def _zero_blocks(home, index):
    """Intention: the blocks file of a part made all zeros, as found on the PC."""
    path = home / (small.BLOCKS % index)
    path.write_bytes(bytes(path.stat().st_size))


# Intention: checks that: a zeroed block is named broken not read as points.
def test_a_zeroed_block_is_named_broken_not_read_as_points(tmp_path):
    home, index, numbers, _ = _vault(tmp_path)
    _zero_blocks(home, index)
    with pytest.raises(small.BrokenLook):
        small.find(home, index, numbers[:3], points.PLACE)
    with pytest.raises(small.BrokenLook):
        small.load(home, index, points.PLACE)


# Intention: checks that: a read finds the right places after the part is made again.
def test_a_read_finds_the_right_places_after_the_part_is_made_again(tmp_path):
    home, index, numbers, places = _vault(tmp_path)
    want = {int(n): tuple(int(x) for x in p) for n, p in zip(numbers.tolist(), places.tolist())}
    _zero_blocks(home, index)
    found = points.find(home, numbers)
    for number in want:
        assert number in found
    aside = list((home / small.BROKEN).iterdir())
    assert any(path.name.startswith(small.BLOCKS % index) for path in aside)
    assert small.has_look(home, index)
    again, _ = small.load(home, index, points.PLACE)
    assert set(numbers.tolist()) <= set(again.tolist())


# Intention: checks that: a stream of blocks gives each number once across a mend.
def test_a_stream_of_blocks_gives_each_number_once_across_a_mend(tmp_path):
    home, index, numbers, _ = _vault(tmp_path)
    _zero_blocks(home, index)
    seen = np.concatenate([ns for ns, _, _ in points._small_blocks(home, index)])
    assert set(numbers.tolist()) <= set(seen.tolist())
    assert seen.size == np.unique(seen).size

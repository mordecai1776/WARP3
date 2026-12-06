# WARP3/projects/behemoth_eye/eye/tests/test_mix_receipt_names_its_population_and_save_start.py
#  Pathway   : pytest -> hierarchy.mixes and save_phases.SavePhaseLog.
#  Used by   : pytest.
#  Uses      : existing mix fixture book; SavePhases; SavePhaseLog; json/os.
#  Description: Build2737 - mix due and its relation-name population must share one save identity.
#  User intention: report measured evidence with its scope; do not infer a denominator from another population.
import json
import os

import pytest

from projects.behemoth_eye.eye.hierarchy.summary import mixes
from projects.behemoth_eye.eye.save_phases import SavePhases, SavePhaseLog
from projects.behemoth_eye.eye.tests.test_mixes_only_for_names_that_moved import _Book, _Clock


@pytest.mark.parametrize('work', [True, False])
def test_mix_total_uses_relation_names_even_when_work_is_deferred(work):
    """Intention: one moved name out of three is recorded against the same three, even on an ending save."""
    clock = _Clock(1000.0)
    book = _Book({'a': 1.0, 'b': 2.0, 'c': 1.0}, {}, 2, clock)
    before = {'mixes_sets': 1, 'mixes_looks': {'a': 1.0, 'b': 1.0, 'c': 1.0}, 'mixes_ended': 900.0}
    found = mixes(book, before, clock, work=work)
    assert found['mixes_total'] == 3 and found['mixes_due'] == 1
    assert book.asked == (['b'] if work else [])


def test_save_line_carries_explicit_start_pid_and_mix_population(tmp_path):
    """Intention: a persisted line ties a partial count to its same-save population/start and actual writer PID."""
    phase = SavePhases(clock=lambda: 10.0)
    mix = {'concepts': {'due': 1, 'total': 3, 'seconds': 0.1}}
    assert SavePhaseLog(tmp_path).add({'hierarchy_summary': 0.1}, mixes=mix, started_at=phase.started_at) == ''
    row = json.loads((tmp_path / 'save_phases.jsonl').read_text())
    assert row['mixes'] == mix and row['pid'] == os.getpid()
    assert row['started_at'] == phase.started_at and row['started_at'] <= row['at']

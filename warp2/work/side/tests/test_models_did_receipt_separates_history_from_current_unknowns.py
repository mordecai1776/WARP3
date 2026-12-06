# WARP3/warp2/work/side/tests/test_models_did_receipt_separates_history_from_current_unknowns.py
#  Pathway   : pytest -> eye_from_models.one_turn receipt; no production Eye or training data.
#  Used by   : pytest.
#  Uses      : eye_from_models.Progress/one_turn with stand-in lessons and book.
# Description: Build2722 - a historical score must not look like the current batch's before score.
# User intention: report score, previous score and delta; unmatched baselines stay unknown (hourly worker).
from types import SimpleNamespace

import pytest

from warp2.work.side import eye_from_models as source


@pytest.mark.parametrize('readings', [(None, None), (True, False, None)])
def test_receipt_keeps_historical_and_current_before_readings_separate(tmp_path, monkeypatch, readings):
    """Intention: historical success never fills null current readings; mixed batches count only known ones."""
    progress = source.Progress(tmp_path)
    for i in range(2):
        progress.note({'output': f'old{i}', 'kind': 'build'}, True)
    progress.keep()
    examples = [{'source': 'outputs', 'output': str(i), 'kind': 'build', 'passed': True}
                for i in range(len(readings))]
    monkeypatch.setattr(source, 'teach_one', lambda book, example: readings[int(example['output'])])
    monkeypatch.setattr(source, 'links_of', lambda example: [])
    book = SimpleNamespace(grow=lambda: [], warp=SimpleNamespace(save=lambda **kw: None))
    receipt = source.one_turn(tmp_path, 0.0, book=book, examples=examples)
    known = [x for x in readings if x is not None]
    assert receipt['right_before_scope'] == 'cumulative_history'
    assert receipt['right_before_known'] == 2 + len(known)
    assert receipt['right_before'] == (2 + sum(known)) / (2 + len(known))
    assert receipt['current_before_total'] == len(readings)
    assert receipt['current_before_known'] == len(known)
    assert receipt['current_right_before'] == (sum(known) / len(known) if known else None)
    assert [x['eye_was_right_before'] for x in receipt['answers']] == list(readings)

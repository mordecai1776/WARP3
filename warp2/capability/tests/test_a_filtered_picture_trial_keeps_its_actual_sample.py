# WARP3/warp2/capability/tests/test_a_filtered_picture_trial_keeps_its_actual_sample.py
# Pathway   : WARP3/warp2/capability/tests/test_a_filtered_picture_trial_keeps_its_actual_sample.py
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : capability trial/notes/sample_digest; numpy; stand-in picture/book/rate checker.
# Description: A held picture rejected by the exact-form door is absent from
#              the score digest and standard learners' test inputs alike.
# User intention: self-tests measure and store only; compare the actual unseen sample.
from types import SimpleNamespace

import numpy as np
import pytest

from warp2.capability import examples
from warp2.capability.notes import TaskNotes
from warp2.capability.sample_digest import sample_digest
from warp2.capability.trial import EyeTrial
from warp2.work.side.change_form import AsChanges


class _Picture:
    """Intention: tensor-shaped stand-in without importing torch or the Eye."""

    def __init__(self, number):
        """Intention: one distinguishable pixel value."""
        self.number = number

    def detach(self):
        """Intention: mimic the tensor read boundary."""
        return self

    def cpu(self):
        """Intention: no device work in this stand-in."""
        return self

    def numpy(self):
        """Intention: the picture's pixel value, in the trial's normalized range."""
        return np.full((3, 1, 1), self.number / 255)


class _Book:
    """Intention: no training, only deterministic reads of stand-in form bytes."""
    warp = SimpleNamespace(dehydrated_only=True)

    def learn(self, *args):
        """Intention: no production Eye is loaded or trained."""
        return {}

    def read(self, part, rows, measure=False):
        """Intention: answer from each accepted picture's own number."""
        return [{('a' if int(row[0]) % 2 == 0 else 'b'): 1.0} for row in rows]

    def save(self):
        """Intention: no model state exists to save."""


@pytest.mark.parametrize('rejected', [None, 1])
def test_rejected_held_picture_leaves_inputs_labels_and_digest_together(tmp_path, monkeypatch, rejected):
    """Intention: skip a middle held row, preserving identity and order of all remaining rows."""
    pairs = [(f'original-{i}', 'a' if i % 2 == 0 else 'b') for i in range(20)]
    rows = SimpleNamespace(read=lambda *args: {'features': [], 'rows': [], 'split': 'test'})
    monkeypatch.setattr(examples, 'shaped', lambda *args: {'kind': 'image', 'pairs': pairs})
    monkeypatch.setattr(EyeTrial, '_inputs', lambda *args: (list(range(20)), [_Picture(i) for i in range(20)], 'image'))
    monkeypatch.setattr(EyeTrial, '_parts_first', lambda *args: [])
    monkeypatch.setattr(EyeTrial, '_grown', lambda *args: [])
    monkeypatch.setattr(AsChanges, 'lessons', lambda self, arr: [] if int(arr.flat[0]) == rejected else [(str(int(arr.flat[0])).encode(), 'picture changes')])
    seen = {}
    expected = {'numbers': [0, 1, 2, 3], 'labels': ['a', 'b', 'a', 'b']} if rejected is None else {'numbers': [0, 2, 3], 'labels': ['a', 'a', 'b']}

    def check(kind, train_x, train_y, test_x, test_y, classes, guessing, eye):
        """Intention: retain the standard check's exact input-label correspondence."""
        seen['numbers'] = [x.number for x in test_x]
        seen['labels'] = list(test_y)
        assert seen == expected
        return {'verdict': 'stand-in comparison'}

    result = EyeTrial(tmp_path, TaskNotes(tmp_path), rows=rows, book=_Book(), rate=SimpleNamespace(check=check)).run({'id': 'picture'}, 'stand-in', 20, 1)
    assert seen == expected
    accepted = len(expected['numbers'])
    assert result['unseen'] == accepted and result['right'] == 1.0 and 'rate_error' not in result
    assert result['unseen_digest'] == sample_digest([f'original-{i}' for i in expected['numbers']], expected['labels'])
    assert result['held_sample'] == {'raw': 4, 'refused': 4 - accepted, 'accepted': accepted, 'standard_test': accepted}

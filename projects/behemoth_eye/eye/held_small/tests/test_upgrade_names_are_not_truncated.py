# WARP3/projects/behemoth_eye/eye/held_small/tests/test_upgrade_names_are_not_truncated.py
# Used by: pytest; CHECK_FIXES.bat.
# Uses: held_small.book, epochs, upkeep; numpy.
# Intention: every identity already produced by bounded upgrade work survives in its receipt.
import numpy as np

from projects.behemoth_eye.eye.held_small.book import TensorBook
from projects.behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs
from projects.behemoth_eye.eye.held_small.upkeep import Measures, Separating


def test_an_epoch_keeps_more_than_the_old_sixty_four_names(tmp_path):
    """Intention: the fixture crosses the former receipt cutoff; every changed tensor is named."""
    book = TensorBook(tmp_path / 'book', keep_back=False)
    try:
        for value in range(70):
            book.place(np.full((16, 16), value + .25, dtype=np.float32))
        before = {bytes(r[0]).hex(): r[1] for r in book.index.execute('SELECT tag, form FROM tensor')}
        epoch = ModelSeparationEpochs(book, max_tensors=70, time_budget_s=60.0).run_epoch()
        moved = {bytes(r[0]).hex() for r in book.index.execute('SELECT tag, form FROM tensor')
                 if r[1] != before.get(bytes(r[0]).hex(), 0)}
        assert len(moved) > 64
        assert {r['tag'] for r in epoch['upgraded_tensors']} == moved
        assert epoch['upgraded_tensors_not_named'] == 0
    finally:
        book.close()


def test_a_turn_keeps_names_across_epochs(tmp_path, monkeypatch):
    """Intention: combining epochs must retain identities even when their total crosses the old cutoff."""
    from projects.behemoth_eye.eye.held_small import epochs
    book = TensorBook(tmp_path / 'book', keep_back=False)
    names = [{'tag': f'{n:032x}', 'form': 1, 'bytes': 4} for n in range(40)]
    results = iter([dict(upgraded=40, inspected=40, gain_bytes=40, left_to_try=40,
                         upgraded_tensors=names, upgraded_tensors_not_named=0),
                    dict(upgraded=40, inspected=40, gain_bytes=40, left_to_try=0,
                         upgraded_tensors=[dict(r, tag=f'{int(r["tag"], 16)+40:032x}') for r in names],
                         upgraded_tensors_not_named=0)])
    monkeypatch.setattr(epochs.ModelSeparationEpochs, 'run_epoch', lambda self: next(results))
    try:
        work = Separating(book, Measures(book.home))
        work.do(True, 1.0)
        work.do(True, 1.0)
        assert len(work.done['upgraded_tensors']) == 80
        assert work.done['upgraded_tensors_not_named'] == 0
    finally:
        book.close()

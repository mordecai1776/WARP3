# WARP3/projects/behemoth_eye/eye/tests/test_looks_kept_at_master_use.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_looks_kept_at_master_use.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/use_looks.py (UseLooks, OwedLooked), eye/eye.py (Eye.use_looks,
#              Eye._renamed), eye/keeping.py (kept, restored), eye/used_by_master.py (UsedByMaster),
#              warp2/work/side/eye.py (EyeStep._birth_rows_said); torch.
#  Description:
#    BUILD_LOG 2813 (Muse 3373/3375): a pair with no birth rows that the master used keeps its OWN looks - the rows
#    it fired on (is) and the cascade's rows it did not fire on (is not), as many, every use kept - only when the master
#    is taught on that look; they go with a rename, are saved and come back, and the owed retrain is paid from them
#    (path "looked"). Fails on the old code: the Eye kept no looks and an owed hidden pair with no birth rows had no
#    path that could pay it.
#  User intention (Andrew, muse-468): "when the master uses the subnetwork, of any kind it should retrain that
#    network."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import keeping  # noqa: E402
from behemoth_eye.eye.concepts import CONCEPT_INPUT  # noqa: E402
from behemoth_eye.eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.use_looks import OwedLooked  # noqa: E402
from behemoth_eye.eye.used_by_master import UsedByMaster  # noqa: E402


def _eye_with_hidden():
    """Intention: an Eye with one hidden pair that has no birth rows (made before 2799's keeping)."""
    eye = Eye(slots=4, device="cpu")
    name = eye.concepts.add_hidden(["p1"]).name
    return eye, name


def _run(name: str, n: int):
    """Intention: a cascade where `name` fired on looks 0..n-1 of cycle 0 and not on looks n..2n-1."""
    rows = {(0, i): torch.randn(CONCEPT_INPUT) + (2.0 if i < n else -2.0) for i in range(2 * n)}
    return SimpleNamespace(rows=rows, fired_on={name: {(0, i) for i in range(n)}})


def test_looks_are_kept_only_when_the_master_used_that_look() -> None:
    """Intention: held at the look, kept at the master's use of the same piece, every use kept (none
    replaced), as many is-not rows as is rows; another piece keeps none."""
    eye, name = _eye_with_hidden()
    eye.use_looks.hold(eye, "piece 1", _run(name, 2))
    assert eye.use_looks.keep_used("piece 2", [name]) == [] and name not in eye.use_looks.rows
    eye.use_looks.hold(eye, "piece 3", _run(name, 2))
    assert eye.use_looks.keep_used("piece 3", [name]) == [name]
    inputs, labels = eye.use_looks.teaching(name)
    assert labels == [True, True, False, False] and inputs.shape == (4, CONCEPT_INPUT)
    run = _run(name, 3)
    run.rows.update({(1, i): torch.randn(CONCEPT_INPUT) for i in range(5)})
    eye.use_looks.hold(eye, "piece 4", run)
    eye.use_looks.keep_used("piece 4", [name])
    assert eye.use_looks.teaching(name)[1] == [True, True, False, False, True, True, True, False, False, False]
    assert eye.use_looks.count() == {"pairs": 1, "looks": 2, "rows": 10}


def test_a_pair_with_birth_rows_keeps_none_here() -> None:
    """Intention: a pair whose birth rows are kept is retrained from those; this book keeps nothing for it."""
    eye, name = _eye_with_hidden()
    eye.hidden_birth.record(name, torch.ones(1, CONCEPT_INPUT), torch.zeros(1, CONCEPT_INPUT))
    eye.use_looks.hold(eye, "piece 1", _run(name, 2))
    assert eye.use_looks.keep_used("piece 1", [name]) == []


def test_kept_looks_survive_rename_and_save_and_pay_the_owed_retrain() -> None:
    """Intention: renamed with the pair, saved and loaded, and the owed debt paid from them by path "looked"."""
    eye, name = _eye_with_hidden()
    eye.use_looks.hold(eye, "piece 1", _run(name, 2))
    eye.use_looks.keep_used("piece 1", [name])
    eye._renamed(name, "bear")
    assert "bear" in eye.use_looks.rows and name not in eye.use_looks.rows
    eye.use_looks.rename("bear", name)
    back = keeping.restored(keeping.kept(eye), "cpu")
    assert torch.allclose(back.use_looks.teaching(name)[0], eye.use_looks.teaching(name)[0])
    back.used_by_master = UsedByMaster({name: {"used": 1, "owed": 1, "retrained": 0}})
    paid = OwedLooked(back).pay(30.0)
    assert [p["concept"] for p in paid] == [name] and paid[0]["rows"] == 4
    assert back.used_by_master.rows[name] == {"used": 1, "owed": 0, "retrained": 1}


def test_the_receipt_names_the_looks_kept() -> None:
    """Intention: the train_eye line says how many looks are kept and which owed pairs have them."""
    from warp2.work.side.eye import EyeStep
    eye, name = _eye_with_hidden()
    eye.use_looks.hold(eye, "piece 1", _run(name, 1))
    eye.use_looks.keep_used("piece 1", [name])
    said = EyeStep._birth_rows_said(eye, owed=[name])
    assert said["use_looks"] == {"pairs": 1, "looks": 1, "rows": 2, "owed_with_looks": [name]}

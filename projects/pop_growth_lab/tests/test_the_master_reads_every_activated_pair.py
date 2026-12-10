# WARP3/projects/pop_growth_lab/tests/test_the_master_reads_every_activated_pair.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_the_master_reads_every_activated_pair.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : lab/master_over_pairs.py (Shared, Master, master_inputs, compared); lab/stacked.py (NAMES, every_set);
#              torch.
#  Description:
#    The master reads every concept's modality pairs and raw pair (nought for a modality not there) and which
#    modalities were there, and answers every concept at once. With stand-in pairs whose answers carry each
#    concept's truth, it learns to name every concept on instances never shown.
#  User intention (Andrew, 2026-12-07 16:16): "We also need all activated network pairs feed into the master".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pop_growth_lab.lab import master_over_pairs as module  # noqa: E402
from pop_growth_lab.lab.stacked import NAMES, every_set  # noqa: E402


class _Raw:
    """Intention: a stand-in raw pair - "is" by how much its modality answers, added, say so."""

    def __init__(self) -> None:
        """Intention: reads each modality's answer and its "there" one."""
        self.model = lambda rows: torch.stack([rows[:, :len(NAMES)].sum(1), -rows[:, :len(NAMES)].sum(1)], dim=1)


def _shared(names, truth):
    """Intention: instances whose modality pairs answer +1 where the concept is there and -1 where not."""
    shared = SimpleNamespace(names=list(names), is_it=truth)
    signs = truth.float() * 2 - 1
    shared.said = lambda kept: {n: signs[:, i:i + 1].repeat(1, len(NAMES)) for i, n in enumerate(names)}
    return shared


def test_the_master_reads_every_pair_and_which_modalities_were_there():
    """Intention: per concept, one answer a modality and the raw pair's; then one "there" a modality."""
    names = ["a_high", "b_high"]
    truth = torch.tensor([[True, False], [False, True], [True, True]])
    kept = {n: ({}, _Raw()) for n in names}
    shared = _shared(names, truth)
    rows = module.master_inputs(kept, shared.said(kept), (0, 2))
    assert rows.shape == (3, len(names) * (len(NAMES) + 1) + len(NAMES))
    assert rows[0, 1] == 0 and rows[0, 3] == 0 and rows[0, 0] == 1           # modalities not there read nought
    assert rows[0, -len(NAMES):].tolist() == [1.0, 0.0, 1.0, 0.0]


def test_the_master_names_every_concept_on_instances_never_shown():
    """Intention: taught on some instances, it names both concepts right on others, with all there or one."""
    names = ["a_high", "b_high"]
    draw = torch.Generator().manual_seed(3)
    taught, held = (torch.rand(40, 2, generator=draw) > 0.5 for _ in range(2))
    kept = {n: ({}, _Raw()) for n in names}
    master = module.Master(names, len(names) * (len(NAMES) + 1) + len(NAMES))
    assert master.teach(kept, _shared(names, taught)) >= 1
    said = module.compared(kept, master, _shared(names, held))
    assert all(said[n]["master_all"] == 1.0 and said[n]["master_one"] == 1.0 for n in names)
    assert len(every_set()) == 2 ** len(NAMES) - 1

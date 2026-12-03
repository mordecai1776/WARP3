# WARP3/projects/behemoth_eye/pairs/pop_source.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/pop_source.py
#  Used by   : pairs/pop_net.py.
#  Uses      : pairs/node_birth.py (reset_for_edits — WARP's own, see there);
#              projects/adaptive_layers_by_attention/src/adaptive_layers
#              (model.py PopUpGraphModel + build_model, adaptive.py the growth
#              controller, config.py, trainer.py the rebuild and optimizer
#              helpers); pairs/pop_config.toml (the tested run's config,
#              copied in 2026-10-09).
#  Description:
#    The one door to the pop network. Nothing here is rewritten: the network,
#    the controller that grows it and the helpers that rebuild it are the
#    ones the adaptive layers project designed and tested.
#  User intention (Andrew, 2026-09-19):
#    Every network in the Eye is "the popup network ... designed and tested in
#    the adaptive layers project".
# ============================================================================
"""The pop network, taken from the adaptive layers project unchanged."""
from __future__ import annotations

import sys
from pathlib import Path

# Intention: where the tested project lives, found from this file, so it works
# on any machine the tree is on.
PROJECTS = Path(__file__).resolve().parents[2]
SOURCE = PROJECTS / "adaptive_layers_by_attention" / "src"

# Intention: the settings the pop network was tested with. Run 0006 repeat 02
# is the best single-task pop run: MNIST, 9 classes, 0.9793 test accuracy in
# five epochs, ending at 31 active nodes. A task here is one thing, not a
# blend of datasets, so it starts from the run that was one thing. (Run 0021
# scored 0.9668 but kept a tenth of the classes, which is nearly one class.)
# Intention (2026-10-09, fix 4.10, check C12): a copy of that run's
# config.toml, kept inside the Eye (pairs/pop_config.toml), byte for byte.
# Read from the run folder, cleaning that folder up would stop every network
# in the Eye from building (136 test failures came from it missing).
TESTED_RUN = Path(__file__).resolve().parent / "pop_config.toml"

if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))


def _stand_in(name: str, why: str, **names) -> None:
    """Put a module in place that says why it is missing if anything uses it.

    Intention: THE PAIRS NEVER LOAD A DATASET OR WRITE A CONFIG FILE, but the
    tested project imports `torchvision` (for its datasets) and `tomli_w` (to
    save configs) at the top of files the pairs need. Installing torchvision
    beside a CUDA build of torch can replace that torch, so it is not asked
    for. Each stand-in raises, with this reason, the moment anything calls it
    — nothing is quietly faked.
    """
    import types

    def refuse(*_args, **_kwargs):
        raise RuntimeError(f"{name} is not installed: {why}")

    module = types.ModuleType(name)
    for attr in names:
        setattr(module, attr, refuse)

    def named(attr: str):
        """Intention: any ordinary name refuses when called; Python's own dunder lookups get a plain miss."""
        if attr.startswith("__"):
            raise AttributeError(attr)
        return refuse

    module.__getattr__ = named
    sys.modules[name] = module


try:
    import tomli_w  # noqa: F401
except ModuleNotFoundError:
    _stand_in("tomli_w", "the pairs never write a config file", dumps=None, dump=None)
try:
    import pandas  # noqa: F401
except ModuleNotFoundError:
    _stand_in("adaptive_layers.reports", "the pairs write no run reports")
try:
    import torchvision  # noqa: F401
except ModuleNotFoundError:
    _stand_in("adaptive_layers.data", "the pairs are taught by the warp, never from a dataset",
              build_dataloaders=None, build_co_dataloaders=None)

from adaptive_layers.adaptive import build_adaptive_controller  # noqa: E402
from adaptive_layers.config import load_config  # noqa: E402
from adaptive_layers.model import PopUpGraphModel, build_model  # noqa: E402
from adaptive_layers.trainer import (  # noqa: E402
    _build_optimizer,
    _reset_node_optimizer_state,
    _reset_optimizer_state_for_edit_events,
    _transfer_optimizer_state,
)

__all__ = ["PopUpGraphModel", "TESTED_RUN", "build_adaptive_controller", "build_model",
           "load_config", "build_optimizer", "reset_for_edits", "reset_node_state",
           "transfer_optimizer_state"]

# Intention: plain names for the tested helpers, so the rest of this package
# never reaches into another project's private names more than once.
build_optimizer = _build_optimizer
# Intention: NOT the trainer's own edit reset. That one zeroes every node an
# edit adds or pushes, right after the edit set it up, so each grown node was
# born dead (measured 2026-10-01; see pairs/node_birth.py). The tested helper
# is still imported above so the door shows what it replaces.
from .node_birth import reset_for_edits  # noqa: E402
reset_node_state = _reset_node_optimizer_state
transfer_optimizer_state = _transfer_optimizer_state

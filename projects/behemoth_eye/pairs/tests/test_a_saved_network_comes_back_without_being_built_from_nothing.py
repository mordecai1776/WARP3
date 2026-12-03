# WARP3/projects/behemoth_eye/pairs/tests/test_a_saved_network_comes_back_without_being_built_from_nothing.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_a_saved_network_comes_back_without_being_built_from_nothing.py
#  Used by   : pytest.
#  Uses      : pairs/pop_net.py (PopNet), pairs/mould.py (Mould, MOULD).
#  Description:
#    A saved network brought back from a copy of the last one built is the
#    same network, number for number, as one built from nothing and written
#    over: every tensor, what it answers, and everything it keeps of itself
#    (growth record, optimizer, controller, held-back rows) - for a vector
#    network and a picture network that have learned. A saved network of other settings, or one whose file lacks a
#    tensor or holds one of another shape, is built from nothing as before.
#    Networks of different names cast from one mould do not share weights.
#    And casting is quicker than building, measured here.
#  User intention (Andrew, 2026-11-09 23:15): "fix the popup network to[o]".
#    (BUILD_LOG 1498.)
# ============================================================================
from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs import mould as mould_file  # noqa: E402
from behemoth_eye.pairs.fronts import IMAGE, VECTOR  # noqa: E402
from behemoth_eye.pairs.mould import Mould, tensors_of  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402


def _taught(name, kind):
    """Intention: a network that has learned a few batches, and the batch."""
    torch.manual_seed(7)
    net = PopNet(name, 2, kind, device="cpu", width=12) if kind == VECTOR else PopNet(name, 2, kind, device="cpu")
    x = torch.randn(8, 12) if kind == VECTOR else torch.randn(8, 3, 32, 32)
    t = torch.tensor([[1.0, 0.0], [0.0, 1.0]] * 4)
    for _ in range(3):
        net.learn(x, t)
    return net, x, t


def _same(a, b):
    """Intention: every tensor of two networks equal, number for number."""
    one, two = tensors_of(a.model), tensors_of(b.model)
    assert one.keys() == two.keys()
    for name in one:
        assert torch.equal(one[name], two[name]), name


def _plain(thing):
    """Intention: a kept record with every tensor turned to plain numbers, so two records can be compared whole."""
    if isinstance(thing, torch.Tensor):
        return ("tensor", tuple(thing.shape), thing.detach().cpu().flatten().tolist())
    if isinstance(thing, dict):
        return {str(k): _plain(v) for k, v in thing.items()}
    if isinstance(thing, (list, tuple)):
        return [_plain(v) for v in thing]
    return thing


@pytest.mark.parametrize("kind", [VECTOR, IMAGE])
def test_a_network_cast_from_the_mould_is_the_same_as_one_built_from_nothing(kind, monkeypatch):
    """Intention: built (an empty mould) and cast (the mould filled by another name) give the same network: its
    tensors, its answer, and everything it keeps of itself."""
    net, x, t = _taught(f"first_{kind}", kind)
    kept = net.kept()
    monkeypatch.setattr(mould_file, "MOULD", Mould())
    built = PopNet.restore(kept, device="cpu")
    assert mould_file.MOULD.built_count == 1 and mould_file.MOULD.cast_count == 0
    # The mould is filled by a network of another name (another starting seed) and the same settings.
    fresh = Mould()
    monkeypatch.setattr(mould_file, "MOULD", fresh)
    twin = PopNet(f"other_{kind}", kept["classes"], kind, device="cpu", width=kept["width"],
                  config=built.config)
    fresh.keep(kept, twin.model)
    assert not all(torch.equal(v, tensors_of(built.model)[n]) for n, v in tensors_of(twin.model).items()), \
        "the twin starts from other weights, so sameness below is the saved weights' doing"
    cast = PopNet.restore(kept, device="cpu")
    assert fresh.cast_count == 1 and fresh.built_count == 1
    _same(built, cast)
    built.model.eval(), cast.model.eval()
    with torch.no_grad():
        assert torch.equal(built.model(x), cast.model(x))
    # Everything a network keeps of itself - growth record, optimizer, controller, held-back rows - is the same too.
    # (A lesson after is not compared: two networks both built from nothing do not learn the same batch to the same
    # numbers either - measured 2026-11-09.)
    assert _plain(built.kept()) == _plain(cast.kept())


def test_two_names_cast_from_one_mould_do_not_share_weights(monkeypatch):
    """Intention: each cast is its own copy - teaching one leaves the other and the mould as they were."""
    monkeypatch.setattr(mould_file, "MOULD", Mould())
    kept = PopNet("a", 2, VECTOR, device="cpu", width=12).kept()
    PopNet.restore(kept, device="cpu")
    one, two = PopNet.restore(kept, device="cpu"), PopNet.restore(kept, device="cpu")
    assert mould_file.MOULD.cast_count == 2
    before = {n: v.clone() for n, v in tensors_of(two.model).items()}
    held = {n: v.clone() for n, v in tensors_of(mould_file.MOULD.kept[VECTOR][1]).items()}
    one.learn(torch.randn(8, 12), torch.tensor([[1.0, 0.0], [0.0, 1.0]] * 4))
    for name, value in tensors_of(two.model).items():
        assert torch.equal(value, before[name]), name
    for name, value in tensors_of(mould_file.MOULD.kept[VECTOR][1]).items():
        assert torch.equal(value, held[name]), name


def test_other_settings_or_a_file_that_does_not_fill_the_mould_is_built_from_nothing(monkeypatch):
    """Intention: another width, a missing tensor, a tensor of another shape: no cast, and the build path is taken."""
    fresh = Mould()
    monkeypatch.setattr(mould_file, "MOULD", fresh)
    kept = PopNet("a", 2, VECTOR, device="cpu", width=12).kept()
    PopNet.restore(kept, device="cpu")
    assert fresh.cast(kept) is not None
    wider = PopNet("b", 2, VECTOR, device="cpu", width=20).kept()
    assert fresh.cast(wider) is None
    lacking = dict(kept, growth=dict(kept["growth"], state_dict=dict(kept["growth"]["state_dict"])))
    gone = next(iter(lacking["growth"]["state_dict"]))
    del lacking["growth"]["state_dict"][gone]
    assert fresh.cast(lacking) is None
    reshaped = dict(kept, growth=dict(kept["growth"], state_dict=dict(kept["growth"]["state_dict"])))
    reshaped["growth"]["state_dict"][gone] = torch.zeros(1)
    assert fresh.cast(reshaped) is None
    built = fresh.built_count
    PopNet.restore(wider, device="cpu")
    assert fresh.built_count == built + 1


def test_casting_is_quicker_than_building(monkeypatch):
    """Intention: measured here - bringing back a concept network (512 wide, as the Eye makes them) from the mould
    against building it."""
    kept = PopNet("a", 2, VECTOR, device="cpu", width=512).kept()
    runs = 40

    def timed():
        began = time.perf_counter()
        for _ in range(runs):
            PopNet.restore(kept, device="cpu")
        return (time.perf_counter() - began) / runs

    class Never(Mould):
        def cast(self, kept):
            return None

        def keep(self, kept, model):
            pass

    monkeypatch.setattr(mould_file, "MOULD", Never())
    built = timed()
    monkeypatch.setattr(mould_file, "MOULD", Mould())
    PopNet.restore(kept, device="cpu")
    cast = timed()
    print(f"\n  [OK] a concept network brought back: {built * 1000:.1f} ms built from nothing, {cast * 1000:.1f} ms cast")
    assert cast < built


def test_a_network_of_another_name_is_cast_from_the_mould_the_first_left(monkeypatch):
    """Intention (BUILD_LOG 1546): every network's seed comes from its name, and the seed was counted in what two
    networks must share - so on the PC no network was ever cast (measured 2026-11-12: 40 of 40 built from nothing).
    Two saved networks that differ only by name share the mould, and the second comes back the same as built."""
    first, _, _ = _taught("first_name", VECTOR)
    second, x, _ = _taught("second_name", VECTOR)
    kept_first, kept_second = first.kept(), second.kept()
    assert kept_first["config"]["seed"] != kept_second["config"]["seed"]
    monkeypatch.setattr(mould_file, "MOULD", Mould())
    built = PopNet.restore(kept_second, device="cpu")
    fresh = Mould()
    monkeypatch.setattr(mould_file, "MOULD", fresh)
    PopNet.restore(kept_first, device="cpu")
    cast = PopNet.restore(kept_second, device="cpu")
    assert fresh.built_count == 1 and fresh.cast_count == 1
    _same(built, cast)
    built.model.eval(), cast.model.eval()
    with torch.no_grad():
        assert torch.equal(built.model(x), cast.model(x))
    assert _plain(built.kept()) == _plain(cast.kept())
    assert cast.config.seed == built.config.seed


def test_a_vector_network_never_builds_a_picture_residual_extractor(monkeypatch):
    """Intention: a wide vector PopNet (such as master or concept_activation) uses ThroughFront directly and never
    allocates a 2D ResidualFeatureExtractor only to throw it away."""
    import adaptive_layers.model as adaptive_model
    called = []
    real_rfe = adaptive_model.ResidualFeatureExtractor
    monkeypatch.setattr(adaptive_model, "ResidualFeatureExtractor",
                        lambda *a, **k: (called.append((a, k)), real_rfe(*a, **k))[1])
    net = PopNet("wide_vector", 4, VECTOR, device="cpu", width=4096)
    assert called == []
    assert net.model.feature_dim == 4096
    out = net.logits(torch.randn(2, 4096))
    assert tuple(out.shape) == (2, 4)


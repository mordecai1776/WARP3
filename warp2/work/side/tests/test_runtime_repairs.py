# WARP3/warp2/work/side/tests/test_runtime_repairs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_runtime_repairs.py
#  Used by   : pytest.
#  Uses      : EyeStep, checkpoint loading, tensegrity.
#  Description:
#    Regression checks for the live runtime failures. Eye tests here need
#    the live Eye (projects/behemoth_eye) first on the import path.
#  User intention:
#    Correct Warp and get it running again.
# ============================================================================
from types import SimpleNamespace
import torch
import pytest


def test_checkpoint_metadata_stays_on_cpu(tmp_path):
    """Intention: CPU metadata and CUDA model weights must load separately."""
    from projects.behemoth_eye.eye.keeping import where_to_load, _prime_back
    from projects.behemoth_eye.eye.prime_space import PrimeSpace
    from projects.behemoth_eye.eye.space import SPACE_WIDTH
    prime = PrimeSpace(7)
    path = tmp_path / "metadata.pt"
    torch.save(dict(slots=prime.slots, settled=prime.settled, mass=1.0,
                    writers={}, learned={}), path)
    kept = torch.load(path, weights_only=False, map_location=where_to_load("cuda"))
    _prime_back(prime, kept)
    assert prime.view([("probe", torch.ones(SPACE_WIDTH), 1.0)]).device.type == "cpu"


def test_expired_trial_restores_the_starting_model():
    """Intention: timeout cannot retain an unmeasured trial."""
    from projects.behemoth_eye.eye.tensegrity.trainer import Tensegrity
    from projects.behemoth_eye.eye.tensegrity.trainable import TrainingBudgetExpired
    class Trial(Tensegrity):
        def _run(self, trainable, prior=None):
            self._base = 7
            trainable.value = 99
            raise TrainingBudgetExpired()
    class Model:
        value = 7
        def restore(self, value): self.value = value
    model = Model()
    with pytest.raises(TrainingBudgetExpired): Trial().run(model)
    assert model.value == 7


def test_pair_budget_expires_before_training():
    """Intention: expired work never starts another optimizer step, but can still be measured.

    Intention (2026-10-04): this test asked losses() to raise once time ran
    out. The live Eye (eye/tensegrity/trainer.py, Tensegrity._run) reads
    losses() AFTER the time runs out, to measure the best trial it keeps; a
    measure is not an optimizer step. So the old line failed against the
    live Eye and would break the trainer if it were made true. Only train()
    is held to the time; losses() must still answer.
    """
    from types import SimpleNamespace as NS
    from projects.behemoth_eye.eye.tensegrity.trainable import PairTrainable, TrainingBudgetExpired
    net = NS(logits=lambda x: torch.zeros(x.size(0), 2))
    pair = NS(normal=net, inverse=net, share=NS(share=0.5),
              learn_soft=lambda *a, **k: (_ for _ in ()).throw(AssertionError("a step ran after time was up")))
    trainable = PairTrainable(pair, torch.zeros(2, 2), torch.eye(2))
    trainable.deadline = 0.0
    with pytest.raises(TrainingBudgetExpired): trainable.train([0], [1.0])
    assert trainable.losses().shape == (2,)


def test_exhausted_eye_budget_does_not_start_unlimited_growth(tmp_path, monkeypatch):
    """Intention: zero remaining time means no growth, not unbounded growth."""
    from warp2.work.side.eye import EyeStep
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    from warp2.work.side.eye_needs import EyeNeeds
    from warp2.work.side.eye_names import EyeNames
    shared = SimpleNamespace(root=tmp_path, state=tmp_path, tell=lambda *a, **k: None)
    from contextlib import nullcontext

    class Eye:
        def grow(self, **kwargs): raise AssertionError("no budget left")
        # (BUILD_LOG 1001: the step runs its turn inside the Eye's clock; this stand-in has none to keep.)
        def within(self, seconds): return nullcontext()
    # (BUILD_LOG 2636: the turn reads the Eye's claims to share its time, 2026-11-07; this stand-in has none.)
    warp = SimpleNamespace(eye=Eye(), answers={}, train_pending=lambda **k: [], save=lambda: None, claims=lambda: [])
    monkeypatch.setattr(WarpEye, "for_state", lambda state: warp)
    monkeypatch.setattr(EyeNeeds, "run", lambda *a: {"asked": 0, "made": []})
    monkeypatch.setattr(EyeNames, "run", lambda *a: {})
    step = EyeStep(shared)
    monkeypatch.setattr(step, "_next_raw", lambda learned: None)
    monkeypatch.setattr(step, "_earned", lambda: 0.0)
    monkeypatch.setattr(step, "_watch", lambda *a: dict(pairs=0, kinds={}, megabytes=0, seconds=0))
    assert step.body()["growth"] == []


def test_growth_does_not_start_more_work_after_budget(monkeypatch):
    """Intention: holder training consumes the same budget as growth."""
    import projects.behemoth_eye.eye.growing as module
    times = iter([0.0, 2.0])
    monkeypatch.setattr(module.time, "monotonic", lambda: next(times))
    monkeypatch.setattr(module, "self_train", lambda eye: pytest.fail("budget exhausted"))
    eye = SimpleNamespace(growth=SimpleNamespace(known=None), train_held=lambda **k: [])
    assert module.grow(eye, seconds=1.0) == []

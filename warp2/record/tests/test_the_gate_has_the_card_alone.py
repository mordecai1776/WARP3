# WARP3/warp2/record/tests/test_the_gate_has_the_card_alone.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_the_gate_has_the_card_alone.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/record/card_turn.py, warp2/record/supervisor.py (through test_supervisor._supervisor),
#              run_tests.py (main, with its start-up tests swapped for one small file).
#  Description:
#    The start gate and the warp's steps take turns on the graphics card (BUILD_LOG 1471): a gate waits for the
#    steps already on the card and then holds it alone for its whole run; a step does not start while a gate is
#    waiting or holding; a mark whose holder is gone is not obeyed; a child inside a holder does not ask again;
#    two gates take turns. Every test fails on the old code (there was no turn at all).
#  User intention (Andrew): the start gate keeps the warp from going down on broken code, so it must judge the
#    code, not the machine (a deploy's gate failed 7 tests on "CUDA error: out of memory", BUILD_LOG 1470).
# ============================================================================
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

from warp2.record import heartbeat as heartbeat_mod
from warp2.record.card_turn import INSIDE_ENV, CardTurn, card_dir
from warp2.record.tests.test_supervisor import _supervisor

ROOT = Path(__file__).resolve().parents[3]


def _quick(monkeypatch, silent: float = 2.0) -> None:
    """Intention: a short silence and beat, so a test waits seconds, not minutes; and not inside any holder."""
    monkeypatch.setattr(heartbeat_mod, "SILENT_SECONDS", silent)
    monkeypatch.setattr(heartbeat_mod, "BEAT_SECONDS", 0.02)
    monkeypatch.delenv(INSIDE_ENV, raising=False)


def _later(seconds: float, do) -> threading.Thread:
    """Intention: do one thing after a while, beside the test."""
    thread = threading.Thread(target=lambda: (time.sleep(seconds), do()), daemon=True)
    thread.start()
    return thread


def _lists_the_card(folder: str) -> list:
    """Intention: a child step that says which marks are on the card while it runs (module level, so it crosses)."""
    return sorted(p.name for p in Path(folder).iterdir())


def test_a_gate_waits_for_the_running_step_then_has_the_card_alone(tmp_path, monkeypatch):
    """Intention: the gate does not start beside a step; it starts once the step ends, and says whom it waited for."""
    _quick(monkeypatch)
    turn = CardTurn(tmp_path, every=0.02)
    step, waited, _ = turn.step("train_chat")
    assert step is not None and waited < 0.5
    _later(0.6, step.take_away)
    began = time.monotonic()
    held, seconds, waited_for = turn.gate("deploy")
    assert time.monotonic() - began >= 0.5
    assert seconds >= 0.5 and waited_for and all(name.startswith("use.") for name in waited_for)
    assert turn.steps() == [] and any(name.startswith("gate.") for name in turn.gates())
    held.take_away()
    assert turn.gates() == []


def test_a_step_does_not_start_while_a_gate_waits_or_holds(tmp_path, monkeypatch):
    """Intention: a gate that asked is let in first; the step waits for it and says so."""
    _quick(monkeypatch)
    turn = CardTurn(tmp_path, every=0.02)
    held, _, _ = turn.gate("deploy")
    _later(0.6, held.take_away)
    began = time.monotonic()
    step, seconds, waited_for = turn.step("train_pairs")
    assert time.monotonic() - began >= 0.5 and seconds >= 0.5
    assert waited_for and waited_for[0].startswith("gate.")
    step.take_away()
    folder = card_dir(tmp_path)
    folder.mkdir(parents=True, exist_ok=True)
    wanted = folder / "wanted.1.1"
    wanted.write_text("start gate other\n", encoding="utf-8")
    _later(0.6, lambda: wanted.unlink())
    step, seconds, waited_for = turn.step("train_pairs")
    assert seconds >= 0.5 and waited_for == ["wanted.1.1"]
    step.take_away()


def test_a_mark_whose_holder_is_gone_is_not_obeyed(tmp_path, monkeypatch):
    """Intention: a crash never leaves the card shut: a mark older than the silence is not waited for."""
    _quick(monkeypatch, silent=1.0)
    folder = card_dir(tmp_path)
    folder.mkdir(parents=True)
    for name in ("gate.999.1", "use.999.2"):
        (folder / name).write_text("gone\n", encoding="utf-8")
        old = time.time() - 30
        os.utime(folder / name, (old, old))
    turn = CardTurn(tmp_path, every=0.02)
    step, seconds, waited_for = turn.step("learn_true_image")
    assert step is not None and waited_for == [] and seconds < 0.5
    step.take_away()
    held, seconds, waited_for = turn.gate("deploy")
    assert waited_for == [] and seconds < 0.5
    held.take_away()


def test_a_held_mark_is_kept_fresh_past_the_silence(tmp_path, monkeypatch):
    """Intention: a step longer than the silence still keeps its place (the mark is renewed while held)."""
    _quick(monkeypatch, silent=0.4)
    turn = CardTurn(tmp_path, every=0.02)
    step, _, _ = turn.step("assemble_webs")
    time.sleep(1.2)
    assert turn.steps(), "a held mark went stale while its holder was still there"
    step.take_away()
    assert turn.steps() == []


def test_inside_a_holder_nothing_is_asked_again(tmp_path, monkeypatch):
    """Intention: a child of a holder (or the gate's own pytest) never waits for the turn it is already in."""
    _quick(monkeypatch)
    turn = CardTurn(tmp_path, every=0.02)
    held, _, _ = turn.gate("deploy")
    monkeypatch.setenv(INSIDE_ENV, "1")
    assert turn.step("inside") == (None, 0.0, [])
    held.take_away()


def test_two_gates_take_turns(tmp_path, monkeypatch):
    """Intention: two deploys' gates asked at once never hold the card together."""
    _quick(monkeypatch)
    turn = CardTurn(tmp_path, every=0.02)
    spans = []

    def one(name):
        held, _, _ = turn.gate(name)
        began = time.monotonic()
        time.sleep(0.4)
        spans.append((began, time.monotonic()))
        held.take_away()

    threads = [threading.Thread(target=one, args=(n,)) for n in ("a", "b")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert len(spans) == 2
    first, second = sorted(spans)
    assert second[0] >= first[1] - 0.01, f"the two gates overlapped: {spans}"


def test_a_child_step_waits_for_the_gate_and_says_so(tmp_path, monkeypatch):
    """Intention: the supervisor's child step starts only after the gate has gone, carries its mark while it runs,
    and its outcome says the wait (not counted in its own seconds)."""
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=2.0, cancel_multiple=10)
    monkeypatch.delenv(INSIDE_ENV, raising=False)
    folder = card_dir(tmp_path)
    folder.mkdir(parents=True, exist_ok=True)
    wanted = folder / "wanted.1.1"
    wanted.write_text("start gate deploy\n", encoding="utf-8")
    _later(1.0, lambda: wanted.unlink())
    got = sup.run("lists_the_card", _lists_the_card, args=(str(folder),), isolate=True)
    assert got["outcome"] == "ok", got
    assert got["card_waited_for"] == ["wanted.1.1"] and got["card_wait_seconds"] >= 0.8
    assert [n for n in got["value"] if n.startswith("use.")], got["value"]
    assert not [n for n in got["value"] if n.startswith("wanted.")]
    assert sorted(p.name for p in folder.iterdir()) == []


def test_the_start_gate_holds_the_card_for_its_whole_run(tmp_path, monkeypatch):
    """Intention: run_tests --preflight waits for a running step, holds the card while its pytest runs, hands its
    pytest the inside mark, says the wait in its window, and lets the card go at the end."""
    import run_tests
    _quick(monkeypatch)
    probe = tmp_path / "test_probe.py"
    probe.write_text(
        "import os\nfrom pathlib import Path\n"
        "def test_inside_the_gate():\n"
        f"    assert os.environ.get({INSIDE_ENV!r}) == '1'\n"
        "    names = [p.name for p in Path('state/locks/card').iterdir()]\n"
        "    assert [n for n in names if n.startswith('gate.')], names\n"
        "    assert not [n for n in names if n.startswith('use.')], names\n",
        encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(run_tests, "PREFLIGHT_TESTS", (str(probe),))
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join([str(ROOT), os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep))
    turn = CardTurn(tmp_path / "state", every=0.02)
    step, _, _ = turn.step("train_chat")
    _later(0.8, step.take_away)
    code = run_tests.main(preflight=True)
    said = (tmp_path / "state" / "diagnostics" / "tests.out.txt").read_text(encoding="utf-8")
    assert code == 0, said
    assert "card turn: waited" in said and "use." in said
    assert turn.gates() == [] and turn.steps() == []

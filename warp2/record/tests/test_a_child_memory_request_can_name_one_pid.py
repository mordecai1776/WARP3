# WARP3/warp2/record/tests/test_a_child_memory_request_can_name_one_pid.py
#  Pathway   : pytest -> ChildCard.look -> answer_memory (stand-in).
#  Used by   : pytest.
#  Uses      : warp2.record.child_card; os; temporary control files.
#  Description: Build2731 - a shared child lane cannot identify which simultaneous worker takes a probe.
#  User intention: worker diagnostics must name actual PID/run and preserve unrelated active work.
import os
import json

from warp2.record.child_card import ChildCard
from warp2.control import inside


def test_only_the_named_child_answers_a_pid_request(tmp_path, monkeypatch):
    """Intention: other workers leave the target request alone; the named worker uses its own output lane."""
    control = tmp_path / 'control'
    control.mkdir()
    pid = os.getpid()
    request = control / f'memory.child.{pid}.request'
    request.write_text('labelled probe')
    calls = []
    monkeypatch.setattr(inside, 'answer_memory', lambda state, lane: calls.append(lane) or True)
    monkeypatch.setattr('warp2.record.child_card.os.getpid', lambda: pid + 1)
    assert ChildCard(control).look() is False
    assert not calls and request.exists()
    monkeypatch.setattr('warp2.record.child_card.os.getpid', lambda: pid)
    assert ChildCard(control).look() is True
    assert calls == [f'child.{pid}']


def test_pid_request_is_answered_before_a_generic_one(tmp_path, monkeypatch):
    """Intention: an exact ask reaches its worker even if an older generic request is also pending."""
    control = tmp_path / 'control'
    control.mkdir()
    (control / f'memory.child.{os.getpid()}.request').touch()
    (control / 'memory.child.request').touch()
    calls = []
    monkeypatch.setattr(inside, 'answer_memory', lambda state, lane: calls.append(lane) or True)
    assert ChildCard(control).look() is True
    assert calls == [f'child.{os.getpid()}']


def test_pid_route_writes_its_own_report_and_preserves_generic_request(tmp_path, monkeypatch):
    """Intention: a real answer_memory write keeps the PID label and cannot overwrite the shared child report."""
    control = tmp_path / 'control'
    control.mkdir()
    pid = os.getpid()
    request = control / f'memory.child.{pid}.request'
    request.touch()
    generic = control / 'memory.child.request'
    generic.write_text('another request')
    shared = control / 'memory.child.json'
    shared.write_text('old shared report')
    monkeypatch.setattr(inside, 'report', lambda: {'pid': pid, 'test_only': True})
    assert ChildCard(control).look() is True
    assert json.loads((control / f'memory.child.{pid}.json').read_text()) == {'pid': pid, 'test_only': True}
    assert (control / f'memory.child.{pid}.stacks.txt').exists()
    assert not request.exists()
    assert generic.read_text() == 'another request' and shared.read_text() == 'old shared report'

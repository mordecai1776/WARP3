# WARP2/warp2/store/tests/test_recovery.py
# Pathway   : WARP2/warp2/store/tests/test_recovery.py
# Used by   : pytest.
# Uses      : Store, Projection, Journal, subprocesses.
# Description: Atomic recovery, incremental replay and simultaneous startup regressions.
# User intention: Startup must recover promptly without overlapping rebuilds.
import os
from pathlib import Path
import subprocess
import sys
import pytest
from warp2.store.store import Store
from warp2.store.projection import Projection

ROOT = Path(__file__).resolve().parents[3]


def test_missing_suffix_recovers_without_rebuild(tmp_path, monkeypatch):
    s = Store(tmp_path / 'store')
    s.assert_fact('a', 'has', attr='name', value='before')
    original = s.view.apply
    monkeypatch.setattr(s.view, 'apply', lambda e: (_ for _ in ()).throw(RuntimeError('crash after journal append')))
    with pytest.raises(RuntimeError):
        s.assert_fact('b', 'has', attr='name', value='after')
    s.close()
    monkeypatch.setattr(Projection, 'rebuild', lambda *a: pytest.fail('full rebuild'))
    recovered = Store(tmp_path / 'store')
    assert recovered.current(subject='b')[0]['value'] == 'after'
    assert recovered.view.belongs_to()[1] == 2
    recovered.close()


def test_interrupted_rebuild_keeps_rows_and_checkpoint(tmp_path):
    s = Store(tmp_path / 'store')
    s.assert_fact('a', 'has', attr='name', value='retained')
    before = s.view.belongs_to()
    def broken():
        yield next(s.lane.entries())
        raise RuntimeError('interrupted replay')
    with pytest.raises(RuntimeError):
        s.view.rebuild(broken())
    assert s.current(subject='a')[0]['value'] == 'retained'
    assert s.view.belongs_to() == before
    assert s.search('retained')
    s.close()


def test_projection_failure_rolls_back_rows_and_cursor(tmp_path, monkeypatch):
    s = Store(tmp_path / 'store')
    s.assert_fact('a', 'has', attr='name', value='retained')
    before = s.view.belongs_to()
    monkeypatch.setattr(s.view, '_counted', lambda e: (_ for _ in ()).throw(RuntimeError('commit interrupted')))
    with pytest.raises(RuntimeError):
        s.assert_fact('b', 'has', attr='name', value='uncommitted')
    assert not s.current(subject='b')
    assert s.view.belongs_to() == before
    s.close()
    recovered = Store(tmp_path / 'store')
    assert recovered.current(subject='b')
    recovered.close()


def test_current_open_does_not_scan_history(tmp_path, monkeypatch):
    from warp2.record.journal import Journal
    s = Store(tmp_path / 'store')
    s.assert_fact('a', 'has', attr='name', value='present')
    s.close()
    monkeypatch.setattr(Journal, 'count', lambda *a: pytest.fail('counted archive'))
    monkeypatch.setattr(Journal, 'entries', lambda *a: pytest.fail('scanned archive'))
    s = Store(tmp_path / 'store')
    assert s.current(subject='a')
    s.close()


def test_rotation_catchup_and_duplicate_fts(tmp_path, monkeypatch):
    from warp2.record import journal
    monkeypatch.setattr(journal, 'ROTATE_AFTER_BYTES', 1)
    s = Store(tmp_path / 'store')
    s.assert_fact('a', 'has', attr='name', value='uniquealpha')
    s.assert_fact('a', 'has', attr='name', value='uniquealpha')
    assert len(s.search('uniquealpha')) == 1
    monkeypatch.setattr(s.view, 'apply', lambda e: (_ for _ in ()).throw(RuntimeError()))
    with pytest.raises(RuntimeError):
        s.assert_fact('b', 'has', attr='name', value='uniquebeta')
    s.close()
    monkeypatch.setattr(Projection, 'rebuild', lambda *a: pytest.fail('full rebuild'))
    recovered = Store(tmp_path / 'store')
    assert recovered.current(subject='b')
    recovered.close()


def test_simultaneous_open_and_writes(tmp_path):
    state = tmp_path / 'store'
    s = Store(state)
    s.assert_fact('initial', 'has', attr='name', value='initial')
    s.view.db.execute("DELETE FROM meta WHERE name='replay_version'")
    s.view.db.commit()
    s.close()
    script = '''from pathlib import Path
import sys
from warp2.store.store import Store
s=Store(Path(sys.argv[1]))
for i in range(15):
 s.assert_fact(sys.argv[2]+str(i), 'has', attr='name', value='parallel')
s.close()
'''
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    children = [subprocess.Popen([sys.executable, '-c', script, str(state), str(i)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=str(ROOT), env=env) for i in range(3)]
    for child in children:
        out, err = child.communicate(timeout=30)
        assert child.returncode == 0, out + err
    s = Store(state)
    assert len(s.current(attr='name')) == 46
    assert s.view.belongs_to()[1] == s.lane.count() == 46
    assert s.verify()['ok']
    s.close()


def test_duplicate_runner_never_builds(tmp_path, monkeypatch):
    from warp2 import run
    from warp2.record.locks import Lock
    # A separate process owns the lock; same-thread locks are intentionally reentrant.
    script = '''from pathlib import Path
import sys
from warp2.record.locks import Lock
with Lock(Path(sys.argv[1]).resolve() / 'runner'):
 print('ready', flush=True)
 sys.stdin.readline()
'''
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    child = subprocess.Popen([sys.executable, '-c', script, str(tmp_path)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=str(ROOT), env=env)
    try:
        assert child.stdout.readline().strip() == 'ready'
        monkeypatch.setattr(run, '_go_owned', lambda *a: pytest.fail('duplicate built'))
        assert run.go(tmp_path, tmp_path, 0) == 0
    finally:
        child.communicate('\n', timeout=10)
    assert child.returncode == 0

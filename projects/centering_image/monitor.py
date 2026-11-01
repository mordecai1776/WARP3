# WARP2/projects/centering_image/monitor.py
# Used by: gui.py, future experiment runner, tests/test_monitor.py.
# Uses: stdlib json, pathlib, datetime, os, tempfile.
# Description: One snapshot contract between the training runner and its observer.
# User intention: Show what the project is actually doing, using recorded evidence.
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from file_io import replace

PROJECT = Path(__file__).resolve().parent
STATE = PROJECT.parents[1] / 'state' / 'centering_image'
STAGES = ('generating', 'reading', 'deriving', 'training', 'evaluating', 'searching')
STATUSES = ('running', 'paused', 'completed', 'failed', 'stopped')


def validate(data):
    """Reject ambiguous payloads so malformed state cannot masquerade as progress."""
    if not isinstance(data, dict) or data.get('schema_version') != 1:
        raise ValueError('Expected a version 1 monitor snapshot')
    for key in ('run_id', 'task', 'message', 'updated_at'):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f'{key} must be nonempty text')
    stamp = datetime.fromisoformat(data['updated_at'].replace('Z', '+00:00'))
    if stamp.tzinfo is None:
        raise ValueError('updated_at must include its time zone')
    if data.get('status') not in STATUSES:
        raise ValueError('Unknown run status')
    if data.get('stage') not in STAGES:
        raise ValueError('Unknown training stage')
    attempt = data.get('attempt')
    if type(attempt) is not int or attempt < 0:
        raise ValueError('attempt must be a nonnegative integer')
    for key in ('readers', 'history', 'events'):
        if not isinstance(data.get(key, []), list) or any(
                not isinstance(row, dict) for row in data.get(key, [])):
            raise ValueError(f'{key} must be a list of records')
    metrics = data.get('metrics', {})
    if not isinstance(metrics, dict):
        raise ValueError('metrics must be a mapping')
    import math
    for row in [metrics, *data.get('history', [])]:
        for key in ('reader_acceptance', 'independent_accuracy'):
            value = row.get(key)
            if value is not None and (type(value) not in (int, float)
                    or not math.isfinite(value) or not 0 <= value <= 1):
                raise ValueError(f'{key} must be a finite fraction between 0 and 1')
    return data


def publish(run_dir, snapshot):
    """Runner-owned atomic publication; the GUI never writes experiment state."""
    data = dict(snapshot, schema_version=1,
                updated_at=datetime.now(timezone.utc).isoformat())
    validate(data)
    run_dir = Path(run_dir)
    if data['run_id'] != run_dir.name:
        raise ValueError('run_id must match its run directory')
    run_dir.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.monitor-', dir=run_dir)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(data, stream, ensure_ascii=False, allow_nan=False)
        replace(temporary, run_dir / 'monitor.json')
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def read_snapshot(state=STATE, selected=None, stale_seconds=30):
    """Read small status files off the UI thread; report stale or corrupt state."""
    state = Path(state)
    runs = sorted(state.glob('*/monitor.json'), key=lambda p: p.stat().st_mtime,
                  reverse=True) if state.exists() else []
    names = [p.parent.name for p in runs]
    path = next((p for p in runs if p.parent.name == selected), None) if selected else next(iter(runs), None)
    base = {'runs': names, 'run_dir': None, 'data': None, 'health': 'empty',
            'notice': 'Ready. Start a training run to generate images, read them with local models, and train the accumulated block.'}
    if path is None:
        if selected:
            base.update(health='error', notice=f'Run {selected} is no longer available.')
        return base
    try:
        if path.stat().st_size > 2_000_000:
            raise ValueError('Monitor snapshot exceeds 2 MB; keep full evidence in separate run files')
        data = validate(json.loads(path.read_text(encoding='utf-8')))
        if data['run_id'] != path.parent.name:
            raise ValueError('Run identity does not match its directory')
        stamp = datetime.fromisoformat(data['updated_at'].replace('Z', '+00:00'))
        age = max(0, (datetime.now(timezone.utc) - stamp).total_seconds())
        stale = data['status'] in ('running', 'paused') and age > stale_seconds
        return dict(base, run_dir=str(path.parent), data=data,
                    health='stale' if stale else data['status'], age=age,
                    notice=('Updates overdue — the last recorded activity is shown; the runner may have stopped.'
                            if stale else data['message']))
    except (OSError, ValueError, TypeError) as exc:
        return dict(base, health='error', notice=f'Cannot read {path.parent.name}: {exc}')


def image_path(run_dir, relative):
    """Only display an image contained by the selected run's evidence directory."""
    root = Path(run_dir).resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError('Image must be an existing file within this run')
    return path

# WARP2/projects/centering_image/controller.py
# Used by: gui.py.
# Uses: experiment.py subprocess, monitor.py, local per-run request files.
# Description: Explicit runner start/pause/resume/stop commands outside GUI rendering.
# User intention: Watch and control the continuous training process in the normal interface.
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from monitor import PROJECT, read_snapshot


def start(state, config, resume=None):
    """Launch the runner with visible configuration and a retained startup log."""
    config.validate()
    state = Path(state)
    current = read_snapshot(state)
    if current['health'] in ('running', 'paused'):
        raise ValueError('A run is already active; pause or stop it first.')
    launches = state/'launches'
    launches.mkdir(parents=True, exist_ok=True)
    identity = str(time.time_ns())
    path = launches/(identity+'.json')
    from dataclasses import asdict
    path.write_text(json.dumps(asdict(config)), encoding='utf-8')
    args = [sys.executable, '-B', str(PROJECT/'experiment.py'), '--state', str(state), '--config', str(path)]
    if resume:
        args += ['--resume', str(resume)]
    with (launches/(identity+'.log')).open('w', encoding='utf-8') as log:
        return subprocess.Popen(args, stdout=log, stderr=log, cwd=PROJECT,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)


def request(run_dir, command):
    """Requests affect only the selected run; the runner owns its response and saved state."""
    run_dir = Path(run_dir)
    if command not in ('pause', 'resume', 'stop') or not (run_dir/'monitor.json').is_file():
        raise ValueError('Select a real run and a supported command')
    if command == 'resume':
        (run_dir/'pause.request').unlink(missing_ok=True)
    else:
        (run_dir/(command+'.request')).touch()


def ensure_learning(state):
    """Opening the program resumes accumulated learning rather than waiting for a first task."""
    from experiment import Config
    current=read_snapshot(state)
    if current['health'] in ('running','paused'):
        return None
    data=current.get('data') or {}
    source=Path(current['run_dir'])/data['checkpoint'] if current.get('run_dir') and data.get('checkpoint') else None
    return start(state,Config(tasks=0),resume=source)

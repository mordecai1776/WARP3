# WARP2/projects/centering_image/spaces.py
# Used by: experiment.py, gui.py, controller.py.
# Uses: stdlib JSON and atomic file replacement; native tag identities.
# Description: Durable per-subject image spaces and a user request/feedback inbox.
# User intention: Each thing has its own image space, history, feedback and pace.
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import uuid
from file_io import replace


def atomic(path, data):
    """Readers see a complete record even while the worker updates it."""
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=path.parent,prefix='.writing-')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as stream:
            json.dump(data,stream,ensure_ascii=False,allow_nan=False)
        replace(name,path)
    finally:
        if os.path.exists(name): os.unlink(name)


def space_path(state, tag_id):
    """Content identity, not user-entered filenames, locates a subject's space."""
    return Path(state)/'spaces'/(hashlib.sha256(tag_id.encode()).hexdigest()+'.json')


def read_space(state, tag_id):
    """Return a subject's own retained state without modifying it."""
    path=space_path(state,tag_id)
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}


def update_space(state, tag, image=None, **changes):
    """Worker-owned subject record plus an append-only full image/event history."""
    path=space_path(state,tag['tag_id'])
    data=read_space(state,tag['tag_id']) or dict(tag=tag,images=[],pace_seconds=0,status='queued')
    data.update(changes,updated_at=time.time())
    if image:
        existing=next((i for i in data['images'] if i['path']==image['path']),None)
        if existing: existing.update(image)
        else: data['images'].append(image)
        data['images']=data['images'][-300:]
    atomic(path,data)
    with path.with_suffix('.jsonl').open('a',encoding='utf-8') as stream:
        stream.write(json.dumps(dict(time=time.time(),image=image,changes=changes))+'\n')
    return data


def list_spaces(state):
    """Each space remains accessible after its tag stops being the current task."""
    result=[]
    for path in (Path(state)/'spaces').glob('*.json'):
        try: result.append(json.loads(path.read_text(encoding='utf-8')))
        except (OSError,ValueError): continue
    return sorted(result,key=lambda d:d.get('updated_at',0),reverse=True)


def send(state, kind, **payload):
    """User controls enqueue explicit messages; they never edit model-owned evidence."""
    # Windows wall-clock resolution can put successive requests in the same tick.
    # Break those ties by monotonic arrival time before the random uniqueness suffix.
    identity=f'{time.time_ns()}_{time.perf_counter_ns():020d}_{uuid.uuid4().hex[:8]}'
    atomic(Path(state)/'inbox'/(identity+'.json'),dict(id=identity,kind=kind,**payload))
    return identity


def pending(state):
    """Acknowledged messages remain as history but cannot be trained on twice accidentally."""
    for path in sorted((Path(state)/'inbox').glob('*.json')):
        if not path.with_suffix('.ack').exists():
            try: yield path,json.loads(path.read_text(encoding='utf-8'))
            except (OSError,ValueError): continue


def acknowledge(path, result):
    """Record exactly how the worker handled the user's message."""
    atomic(Path(path).with_suffix('.ack'),dict(time=time.time(),result=result))

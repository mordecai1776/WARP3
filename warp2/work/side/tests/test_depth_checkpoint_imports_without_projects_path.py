# WARP3/warp2/work/side/tests/test_depth_checkpoint_imports_without_projects_path.py
# Used by: pytest; CHECK_FIXES.bat.
# Uses: depth_lessons._checkpoint_sha, held_small.door, subprocess.
# Intention: a normal worker imports the book checkpoint without adding projects to sys.path.
from pathlib import Path
import subprocess
import sys


def test_a_book_only_depth_checkpoint_is_hashed_without_an_extra_import_path(tmp_path):
    """Intention: a fresh worker with only the repository root reads a kept depth pair and hashes it."""
    root = Path(__file__).resolve().parents[4]
    script = '''
import hashlib, io, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import torch
from projects.behemoth_eye.eye.held_small.door import keep_home_only, read_home
from warp2.work.side.depth_lessons import _checkpoint_sha
p = Path(sys.argv[2]) / 'depth_action.pt'
keep_home_only(p, {'weights': torch.arange(6).reshape(2, 3)})
assert not p.exists()
kept = read_home(p)
assert kept is not None
b = io.BytesIO()
torch.save(kept, b)
assert _checkpoint_sha(p) == hashlib.sha256(b.getvalue()).hexdigest()
assert _checkpoint_sha(p.with_name('missing.pt')) is None
'''
    got = subprocess.run([sys.executable, '-I', '-c', script, str(root), str(tmp_path)],
                         capture_output=True, text=True)
    assert got.returncode == 0, got.stdout + got.stderr

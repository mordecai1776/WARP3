# Pathway: projects/behemoth_eye/eye/picture_observation.py
# Used by: painter.py, ladder/glimpse.py, warp2/work/side/picture_child.py.
# Uses: contextvars, hashlib, marshal, sys.
# Description: observed painter dimensions and identities of executed module code.
# User intention: measure image work without changing its lessons; codex-479.
"""Receipt-only observations; nothing here chooses training or canvas size."""
from contextvars import ContextVar
import hashlib
import marshal
import sys

_CURRENT = ContextVar("picture_observation", default=None)


def loaded_code_sha256() -> str:
    """Hash the caller's executing module code, without rereading mutable source files."""
    return hashlib.sha256(marshal.dumps(sys._getframe(1).f_code)).hexdigest()


class PictureObservation:
    """Collect distinct observed canvas sizes within this child turn only."""

    def __enter__(self):
        self.rows = []
        self.token = _CURRENT.set(self)
        return self

    def __exit__(self, *exc):
        _CURRENT.reset(self.token)

    def kept(self) -> dict:
        return {"identity_kind": "executed_module_code_sha256", "canvases": list(self.rows)}


def note_canvas(kind, size, painter_code, glimpse_code) -> None:
    """Record dimensions passed to the painter; absent calls remain unobserved."""
    observation = _CURRENT.get()
    if observation is None:
        return
    row = {"kind": kind, "height": int(size[0]), "width": int(size[1]),
           "painter_code_sha256": painter_code, "glimpse_code_sha256": glimpse_code}
    if row not in observation.rows:
        observation.rows.append(row)

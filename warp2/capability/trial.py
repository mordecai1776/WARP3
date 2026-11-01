# WARP2/warp2/capability/trial.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/capability/trial.py
#  Used by   : warp2/work/side/capability.py, warp2/capability/tests.
#  Uses      : warp2/capability/examples.py (HubRows, shaped),
#              warp2/capability/notes.py (TaskNotes),
#              projects/behemoth_eye/eye/warp_eye.py (EyeBook — the WARP's one
#              Eye, a part per task), warp2/refine/modality.py (_fetch — a
#              picture's bytes); torch, PIL (only when a try runs).
#  Description:
#    One try of the Eye at one task on one dataset: the examples are split
#    four to one, the Eye's part for the task learns the four and is asked
#    the one it has not seen, and what it got right is set against what
#    always giving the commonest answer would get. The try is written down
#    whatever happens — a dataset that could not be read, or a shape the Eye
#    cannot take, is a note too.
#  User intention (Andrew):
#    2026-09-24: "try to get the eye to do it and take notes on how it does."
# ============================================================================
from __future__ import annotations

import io
import time
from collections import Counter

# Intention: the side a picture is read at — small, so a try costs seconds,
# and the same for every picture so one part reads them all alike.
PICTURE_SIDE = 32


class EyeTrial:
    """One try of the Eye at a task, and its note."""

    def __init__(self, state_dir, notes, rows=None, book=None, fetch=None) -> None:
        """Intention: keep the state folder, the notes, the hub rows and the optional book and fetch a trial
        uses.
        """
        from warp2.capability.examples import HubRows
        self.state_dir = state_dir
        self.notes = notes
        self.rows = rows or HubRows()
        self._book = book
        self._fetch = fetch

    def book(self):
        """Intention: the one Eye, opened only when a try reaches it."""
        if self._book is None:
            from projects.behemoth_eye.eye.warp_eye import EyeBook
            self._book = EyeBook(self.state_dir)
        return self._book

    def _picture(self, cell):
        """Intention: a viewer picture cell ({src: …}) as a 3×side×side tensor in 0..1, or None."""
        import numpy as np
        import torch
        from PIL import Image
        src = cell.get("src") if isinstance(cell, dict) else None
        if not src:
            return None
        fetch = self._fetch
        if fetch is None:
            from warp2.refine.modality import _fetch as fetch
        try:
            with Image.open(io.BytesIO(fetch(src))) as image:
                small = image.convert("RGB").resize((PICTURE_SIDE, PICTURE_SIDE))
                array = np.asarray(small, dtype=np.float32) / 255.0
        except Exception:
            return None
        return torch.from_numpy(array.transpose(2, 0, 1).copy())

    def _inputs(self, kind: str, values: list) -> tuple:
        """Intention: each value as the Eye takes it; a picture that could not be had is dropped (its index is not kept)."""
        if kind == "image":
            made = [(i, self._picture(v)) for i, v in enumerate(values)]
            return [i for i, t in made if t is not None], [t for _, t in made if t is not None], "image"
        tags = [[{"name": "text", "weight": 1.0, "says": str(v)[:600], "holds": []}] for v in values]
        return list(range(len(values))), tags, "vector"

    def run(self, task: dict, dataset: str, wanted: int, seed: int) -> dict:
        """Read, shape, learn, ask, compare, note. Returns the note."""
        from warp2.capability.examples import shaped
        began = time.monotonic()
        base = {"task": task["id"], "dataset": dataset, "wanted": int(wanted)}
        read = self.rows.read(dataset, wanted, seed)
        if "why" in read:
            return self.notes.add(dict(base, said=read["why"], shape="unread"))
        shape = shaped(read["features"], read["rows"])
        if "why" in shape:
            return self.notes.add(dict(base, said=shape["why"], shape="not yet"))
        kept, inputs, kind = self._inputs(shape["kind"], [v for v, _ in shape["pairs"]])
        labels = [shape["pairs"][i][1] for i in kept]
        if len(set(labels)) < 2 or len(labels) < 5:
            return self.notes.add(dict(base, said=f"only {len(labels)} usable examples", shape="thin"))
        cut = max(1, len(labels) // 5)
        train_x, train_y, test_x, test_y = inputs[cut:], labels[cut:], inputs[:cut], labels[:cut]
        classes = sorted(set(labels))
        part = f"task: {task['id']}"
        # Intention: the Eye's own names for the two kinds of part
        # (projects/behemoth_eye/pairs/fronts.py IMAGE, VECTOR).
        eye_kind = "image" if kind == "image" else "vector"
        book = self.book()
        book.learn(part, train_x, train_y, classes, eye_kind)
        read_back = book.read(part, test_x)
        guessed = [max(shares, key=shares.get) for shares in read_back]
        right = sum(g == t for g, t in zip(guessed, test_y)) / len(test_y)
        guessing = Counter(test_y).most_common(1)[0][1] / len(test_y)
        book.save()
        seconds = round(time.monotonic() - began, 1)
        over = right - guessing
        said = (f"the Eye got {right:.0%} of {len(test_y)} unseen {shape['kind']} examples right "
                f"against {guessing:.0%} for always guessing the commonest — "
                + ("it is learning this" if over > 0 else "no better than guessing yet"))
        return self.notes.add(dict(base, shape=shape["kind"], examples=len(labels), classes=len(classes),
                                   right=round(right, 4), guessing=round(guessing, 4),
                                   seconds=seconds, split=read.get("split", ""), said=said))

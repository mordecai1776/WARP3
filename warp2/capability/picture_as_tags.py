# WARP3/warp2/capability/picture_as_tags.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/capability/picture_as_tags.py
#  Used by   : warp2/capability/trial.py (EyeTrial.run - a picture task tried on
#              an Eye that takes only the dehydrated form).
#  Uses      : warp2/work/side/web_tag_form.py (AsWebTags: the web-tag book the
#              picture lessons use); torch (the pictures come as tensors).
#  Description:
#    A TRIAL'S PICTURES AS WEB TAGS. The trial reads each picture as a small
#    tensor. An Eye started again on the dehydrated form refuses that. Here
#    each picture is written against the web-tag book and given as its
#    windows of web tags - several rows for one picture. For teaching, every
#    window carries its picture's label. For the unseen test, a picture's
#    answer is its windows' answers added together.
#  User intention (Andrew, 2026-09-24): "try to get the eye to do it and take
#    notes on how it does"; 2026-12-03 23:01: "do not leave things like that
#    form not on". BUILD_LOG 2640.
# ============================================================================
"""A trial's pictures given to the Eye as windows of web tags, and a picture's answer read from its windows."""
from __future__ import annotations


class PictureAsTags:
    """One trial's pictures written against the web-tag book."""

    def __init__(self, state, form=None) -> None:
        """Intention: the state folder whose web-tag book is used; a test hands in its own form."""
        if form is None:
            from warp2.work.side.web_tag_form import AsWebTags
            form = AsWebTags(state)
        self.form = form

    def windows(self, picture) -> list:
        """Intention: one picture (a 3 x side x side tensor in 0..1) as its windows of web tags."""
        import torch
        array = (picture.detach().float().cpu().clamp(0, 1) * 255).round().to(torch.uint8).numpy()   # fault: ok a byte's range, as the Eye's own picture pieces are made
        return self.form.lessons(array)

    def rows(self, pictures: list, labels: list) -> tuple:
        """Intention: (every window of every picture, its picture's label beside each) - what the Eye is taught."""
        rows, said = [], []
        for picture, label in zip(pictures, labels):
            windows = self.windows(picture)
            rows += windows
            said += [label] * len(windows)
        return rows, said

    @staticmethod
    def answer(shares: list):
        """Intention: a picture's answer from its windows' answers - each class's share added over the windows; None
        when no window said anything."""
        total: dict = {}
        for one in shares:
            for name, share in (one or {}).items():
                total[name] = total.get(name, 0.0) + float(share)
        return max(total, key=total.get) if total else None

    def keep(self):
        """Intention: the web-tag book kept, with what this trial added to it."""
        return self.form.keep()

# WARP3/warp2/work/side/picture_pull.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/picture_pull.py
#  Used by   : warp2/work/side/turns.py (one of the side steps; the web lane
#              owns it — warp2/work/lanes.py WEB_STEPS).
#  Uses      : warp2/work/side/asked.py (_requests: the pictures asked for),
#              warp2/ask/media.py (extract_visual_subject), warp2/ask/visual.py
#              (VisualLearning: the ledger and its lock), warp2/ask/
#              picture_datasets.py (one page of a labelled dataset),
#              warp2/record/locks.py (Lock), warp2/record/stop.py (Halt),
#              warp2/work/cadence.py (SHARE), warp2/work/side/step.py.
#  Description:
#    Labelled pictures pulled for every picture a person is waiting on, in
#    the web lane, beside the picture rounds: a page of the next dataset, and
#    more pages for the cadence's share of the time since this step last ran
#    (2026-10-04), its pictures merged into the ledger under the ledger's lock
#    (waited for, held only for the merge, never while downloading). The round's own search
#    still pulls a page too; this one keeps pulling between rounds.
#  User intention (Andrew, 2026-10-03): "can we speed that up" — a page a
#    round was about 100 pictures every 15 minutes.
# ============================================================================
"""Pictures for what a person is waiting on, pulled in the web lane."""
from __future__ import annotations

import time

from warp2.work.side.step import Step


class PicturePullStep(Step):
    """One page of a labelled picture dataset for each picture asked for."""

    verb = "pull_pictures"
    target = "state:visual_learning"
    produced = ("state:visual_learning",)

    def subjects(self) -> list:
        """Intention: the subjects of the pictures a person is waiting on, each once, in the order asked."""
        from warp2.ask.media import extract_visual_subject
        from warp2.work.side.asked import _requests
        try:
            folder = _requests(self.shared)
        except Exception:
            folder = None
        waiting = folder.waiting("request") if folder else []
        out = []
        for _, asked in waiting:
            subject = extract_visual_subject(str(asked.get("subject") or ""))
            if subject and subject not in out:
                out.append(subject)
        return out

    def _mark_path(self):
        """Intention: when this step last finished, kept beside the ledger."""
        return self.shared.state / "visual_learning" / "pull_pictures.last"

    def _share(self) -> float:
        """This turn's time for more pages: the step's even share of the time since it last finished; nought the first time.

        Intention (2026-10-04, review): the whole time since it last finished
        was its allowance, and the cadence waits about twenty times a step's
        cost before its next turn, so each turn grew about twenty times longer
        than the last — hours, with research waiting. Now a turn takes the
        cadence's own share of the whole (its time over its time plus the
        wait): wait x share / (1 - share).
        """
        from warp2.work.cadence import SHARE
        try:
            gap = max(0.0, time.time() - float(self._mark_path().read_text(encoding="utf-8")))
        except (OSError, ValueError):
            return 0.0
        return gap * float(SHARE) / (1.0 - float(SHARE))

    def _mark(self) -> None:
        """Intention: this step finished now."""
        path = self._mark_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{time.time():.3f}", encoding="utf-8")

    def _merge(self, learning, new: dict) -> int:
        """New references merged into the ledger under its lock (waiting for it, never giving up on pictures already downloaded); how many dataset scores were cleared.

        Intention (2026-10-04, review): a wait of a tenth of a second lost a
        page whenever a round held the ledger — the pictures on disk, not in
        the ledger, and the page counted as read.
        """
        from warp2.ask.picture_datasets import unread_scores_cleared
        from warp2.record.locks import Lock
        with Lock(learning.path, forever=True):
            data = learning._load()
            for ident, ref in new.items():
                data["references"].setdefault(ident, ref)
            # Intention (2026-10-03): dataset pictures given 0.0 for "not
            # read" before have it taken off (picture_datasets).
            cleared = unread_scores_cleared(data["references"])
            if new or cleared:
                learning._save(data)
        return cleared

    def _page(self, learning, subject: str) -> tuple:
        """Intention: one page pulled for a subject against the ledger as it is now, and merged; (what the pull said, how many were new)."""
        from warp2.ask.picture_datasets import PictureDatasets
        known = {"references": dict(learning._load()["references"])}
        before = set(known["references"])
        got = PictureDatasets(learning).pull(subject, known)
        new = {k: v for k, v in known["references"].items() if k not in before}
        self._merge(learning, new)
        return got, len(new)

    def body(self) -> dict:
        """Intention: a page pulled per subject, then more for this turn's share; downloads outside the lock, the merge inside it; stops when ALL_STOP is raised."""
        from warp2.ask.visual import VisualLearning
        from warp2.record.stop import Halt
        subjects = self.subjects()
        if not subjects:
            return {"pulled": 0, "why": "no picture is asked for"}
        learning = VisualLearning(self.shared.root, self.shared.state)
        halt = Halt(self.shared.state)
        said = {}
        share = self._share()
        began = time.monotonic()
        for subject in subjects:
            got, _ = self._page(learning, subject)
            said[subject] = {"dataset": got.get("dataset", ""), "added": got.get("added", 0),
                             "others": dict(got.get("others", {})), "why": got.get("why", ""), "pages": 1}
            # Intention (Andrew, 2026-10-03: "then lets get them done"): more
            # pages, for this turn's share (`_share`).
            while got.get("dataset") and time.monotonic() - began < share and not halt.raised():
                got, _ = self._page(learning, subject)
                one = said[subject]
                one["added"] += got.get("added", 0)
                for label, n in (got.get("others") or {}).items():
                    one["others"][label] = one["others"].get(label, 0) + n
                one["pages"] += 1
        self._mark()
        added = sum(one["added"] for one in said.values())
        others = sum(sum(one["others"].values()) for one in said.values())
        if added or others:
            self.shared.tell(f"Pictures pulled: " + "; ".join(
                f"{s} {one['added']} from {one['dataset']} (+{sum(one['others'].values())} other labels, {one['pages']} pages)"
                for s, one in said.items() if one["dataset"]))
        return {"pulled": added, "others": others, "by_subject": said}

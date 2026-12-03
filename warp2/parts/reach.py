# WARP3/warp2/parts/reach.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/reach.py
#  Used by   : warp2/work/side/proofs.py (ProofStep — the proofs a change can
#              reach are run again, and nothing else).
#  Uses      : warp2/store/store.py (`verified_by` — what is proven and when;
#              `depends_on` — what each file's parts use); stdlib datetime,
#              json, pathlib.
#  Description:
#    Which proofs a change can reach. A proof binds an artifact and its test
#    by their bytes, so a change to either one is already seen. A change to a
#    file EITHER OF THEM USES is not: the test still reads as proven while the
#    code under it moved. This finds those — a proven pair, a file it depends
#    on, changed since the pair was last checked — so only they are run again.
#  User intention (Andrew, 2026-09-23): "how they interact" and "how they work
#    in groups"; and performance — only the tests a change can reach are run.
# ============================================================================
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

KEPT = "reach.json"


def _when(text: str) -> float:
    """Intention: an ISO time as seconds, 0 when it cannot be read."""
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


class Reach:
    """The proven pairs a change has reached and not been checked against."""

    def __init__(self, root, store, state_dir) -> None:
        """Intention: keep the root and store, and load the pairs already checked from the state folder."""
        self.root = Path(root)
        self.store = store
        self.path = Path(state_dir) / "parts" / KEPT
        try:
            self.checked = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.checked = {}

    def uses(self) -> dict:
        """{file: every file its parts depend on}, read once from the KG."""
        out: dict = {}
        for subject, obj in self.store.pairs("depends_on"):
            here, there = str(subject).split("::", 1)[0], str(obj).split("::", 1)[0]
            if there and there != here and there.endswith(".py"):
                out.setdefault(here, set()).add(there)
        return out

    def stale(self) -> list:
        """[(artifact, test, [files changed since])], the most-changed first.

        Intention: a pair is judged from the later of when it was proven and
        when it was last checked here, so a pair checked and still true is not
        checked again until something it uses moves again.
        """
        uses = self.uses()
        out = []
        for fact in self.store.current(attr="verified_by"):
            artifact, test = str(fact["subject"]), str(fact["value"])
            since = max(_when(fact.get("valid_from", "")), float(self.checked.get(artifact, 0.0)))
            moved = []
            for used in sorted(uses.get(artifact, set()) | uses.get(test, set())):
                if used in (artifact, test):
                    continue
                try:
                    if (self.root / used).stat().st_mtime > since:
                        moved.append(used)
                except OSError:
                    continue
            if moved:
                out.append((artifact, test, moved))
        return sorted(out, key=lambda row: (-len(row[2]), row[0]))

    def done(self, artifact: str) -> None:
        """Intention: remember when this pair was checked, so it waits for the next change."""
        self.checked[artifact] = datetime.now(timezone.utc).timestamp()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.checked), encoding="utf-8")
        except OSError:
            pass

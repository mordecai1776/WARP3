# WARP2/warp2/store/web_keeper.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/web_keeper.py
#  Used by   : warp2/work/side/webs.py (the keep_webs step),
#              warp2/store/tests/test_web_keeper.py.
#  Uses      : warp2/store/web_membership.py (which web a fact is in),
#              warp2/store/karma.py (the run's balance), warp2/store/
#              tagnet.py + context_reading.py (what the lens has learned),
#              warp2/util.py (atomic_write_bytes);
#              (stdlib) datetime, json, pathlib.
#  Description:
#    One reading of the webs, taken every pass:
#      * how much each web holds, and how much arrived since the last pass;
#      * the two webs whose content is a reading of the machine itself are
#        written down — the run's net strain and balance (karma), and which
#        context reading is favoured for each kind of work (lens). They are
#        written as ordinary attribute facts, so an unchanged reading is a
#        no-op and a changed one leaves the old value in the record as its
#        own history;
#      * which webs are starved: a web that has had nothing new for longer
#        than its own usual gap between arrivals, by more than the spread of
#        those gaps. No fixed number decides it — each web is judged against
#        itself.
#    What the keeper reads about the webs is kept beside the machine's own
#    knowledge (state/knowledge/webs.json), NOT in the fact store, so
#    counting the webs never changes what the webs hold.
#  User intention (Andrew, 2026-09-20): "We need to make sure there are
#    systems to fill out each web that run each run."
# ============================================================================
"""One reading of the webs, each pass."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from warp2.store import web_membership as membership
from warp2.util import atomic_write_bytes

# Intention: how many arrival times to keep per web. Enough to know a web's
# own rhythm, few enough that the file stays small.
REMEMBERED = 12


class WebKeeper:
    """Reads every web each pass, writes what only a reading can know."""

    def __init__(self, store, state_dir) -> None:
        """Intention: the store to read and write, and where the keeper's own reading lives."""
        self.store = store
        self.path = Path(state_dir) / "knowledge" / "webs.json"

    def read(self) -> dict:
        """Intention: the last reading, or an empty one."""
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _write(self, kept: dict) -> None:
        """Intention: the keeper's own file, made when it is first needed."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # Intention (check G3): written whole and moved into place.
        atomic_write_bytes(self.path, json.dumps(kept, indent=1).encode("utf-8"))

    def keep(self) -> dict:
        """One pass: count, write the two readings, and say which webs are starved."""
        now = datetime.now(timezone.utc).isoformat()
        kept = self.read()
        since = str(kept.get("at") or "")
        held = membership.counts(self.store)
        new = membership.counts(self.store, since) if since else {n: 0 for n in membership.WEBS}

        wrote = {}
        wrote.update(self._keep_karma())
        wrote.update(self._keep_lens())
        if wrote:
            # Intention: the two readings above are themselves facts, so they
            # are counted in this pass's arrivals like anything else.
            held = membership.counts(self.store)

        webs = {}
        for name in membership.WEBS:
            was = (kept.get("webs") or {}).get(name) or {}
            arrivals = list(was.get("arrivals") or [])
            if new.get(name, 0) > 0 or not arrivals:
                arrivals.append(now)
            arrivals = arrivals[-REMEMBERED:]
            webs[name] = {
                "held": held.get(name, 0),
                "new": new.get(name, 0),
                "fed_by": membership.FED_BY.get(name, ""),
                "arrivals": arrivals,
                "starved": self._starved(arrivals, now),
            }
        kept = {"at": now, "webs": webs, "wrote": wrote}
        self._write(kept)
        return kept

    def _starved(self, arrivals: list, now: str) -> bool:
        """Whether a web has gone quiet for longer than it usually does.

        Intention: measured against itself. Under three arrivals there is no
        rhythm to compare against, so nothing is called starved.
        """
        if len(arrivals) < 3:
            return False
        times = [datetime.fromisoformat(a) for a in arrivals]
        gaps = [(b - a).total_seconds() for a, b in zip(times, times[1:])]
        usual = sum(gaps) / len(gaps)
        spread = (sum((g - usual) ** 2 for g in gaps) / (len(gaps) - 1)) ** 0.5 if len(gaps) > 1 else 0.0
        waited = (datetime.fromisoformat(now) - times[-1]).total_seconds()
        return waited > usual + spread

    def _keep_karma(self) -> dict:
        """The run's balance, written down.

        Intention: the karma web is the only web whose content is a reading
        of the machine rather than a thing the machine made. Net strain and
        the balance are worked out from the refusals already recorded, and
        written as the machine's state now; unchanged, the write is a no-op,
        and changed, the old reading stays in the record as history.
        """
        try:
            from warp2.store.karma import KarmaWeb
            karma = KarmaWeb(store=self.store)
            strain = round(float(karma.net_strain()), 4)
            balance = round(float(karma.equilibrium_ratio()), 4)
        except Exception:
            return {}
        self.store.assert_fact("warp2:karma", "has", attr="net_strain", value=str(strain))
        self.store.assert_fact("warp2:karma", "has", attr="balance", value=str(balance))
        return {"karma": {"net_strain": strain, "balance": balance}}

    def _keep_lens(self) -> dict:
        """Which reading is favoured for each kind of work, written down.

        Intention: the lens's weights are learned as work is done. What is
        favoured now is a reading of those weights, and it is what a person
        wants to see; a kind with no trials is not written, because nothing
        has been learned about it yet.
        """
        try:
            from warp2.store.context_reading import ContextReading
            from warp2.store.tagnet import TagNet
            reading = ContextReading(TagNet(self.store), ("near", "wide"))
        except Exception:
            return {}
        favoured = {}
        for kind in sorted(self._kinds()):
            # Intention: the favoured reading is the one whose learned weight
            # is highest on that kind's own board — read, not chosen again,
            # so taking the reading does not change what is learned.
            try:
                board = f"context:{kind}"
                best = max(reading.readings,
                           key=lambda name: reading.tagnet.weight(name, board))
            except Exception:
                best = None
            if not best:
                continue
            favoured[kind] = str(best)
            self.store.assert_fact("warp2:lens", "has", attr=f"favoured:{kind}", value=str(best))
        return {"lens": favoured} if favoured else {}

    def _kinds(self) -> set:
        """Intention: the kinds of work the lens has been used on, from what it has learned."""
        rows = self.store.view.query(
            "SELECT attr FROM fact WHERE valid_to IS NULL AND attr LIKE 'trials:context:%'")
        kinds = set()
        for row in rows:
            parts = str(row.get("attr") or "").split(":")
            if len(parts) >= 3 and parts[2]:
                kinds.add(parts[2])
        return kinds

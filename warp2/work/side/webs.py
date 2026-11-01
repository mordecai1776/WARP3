# WARP2/warp2/work/side/webs.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/webs.py
#  Used by   : warp2/work/side/turns.py (the side-step rotation).
#  Uses      : warp2/store/web_keeper.py (the reading of every web),
#              warp2/store/web_fill.py (one web's look at the outside world),
#              warp2/store/web_joins.py (what crosses between them),
#              warp2/store/web_membership.py (the webs themselves),
#              warp2/work/side/step.py, warp2/work/side/shared.py.
#  Description:
#    The webs' own turn, taken every pass:
#      1. a reading of every web — what it holds, what arrived since the last
#         turn, who feeds it, and whether it has gone quiet for longer than
#         it usually does;
#      2. one web's question put to the outside world — the thinnest thing it
#         holds, asked of the literature and everywhere else that answers
#         (warp2/research/sources.py), the answer written into that web. The
#         webs take turns, so every web is researched over a run;
#      3. what crosses between the webs: subjects that are already in two of
#         them, and names that meet across them.
#    Andrew, 2026-09-20: "We need to make sure there are systems to fill out
#    each web that run each run", "along with something that tries to connect
#    them", "They should all do internet research as well."
#  User intention:
#    Every web is fed by the machine's own work; this is what makes sure of
#    it, says so when something is starved, and brings in what the machine
#    cannot learn from itself.
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class WebsStep(Step):
    """One turn of keeping the webs.

    Intention: it learns from outside, so its share follows competence like
    the other learning steps.
    """

    verb = "keep_webs"
    target = "store:webs"
    produced = ("store:facts", "state:knowledge")
    learning = True

    def __init__(self, shared) -> None:
        """Intention: whose turn it is to be researched, kept across the sitting."""
        super().__init__(shared)
        self._turn = 0

    def _store(self):
        """Intention: the loop's own store, so this writes where everything else does."""
        return getattr(self.shared.loop, "store", None)

    def body(self) -> dict:
        """Intention: read every web, research one, then join them."""
        from warp2.store import web_membership as membership
        from warp2.store.web_fill import WebFiller
        from warp2.store.web_joins import WebJoins
        from warp2.store.web_keeper import WebKeeper

        store = self._store()
        if store is None:
            return {"said": "no store to read the webs from"}
        keeper = WebKeeper(store, self.shared.state)
        before = keeper.read()
        since = str(before.get("at") or "")
        kept = keeper.keep()
        webs = kept["webs"]

        # Intention: THE WEBS TAKE TURNS at the outside world, one a pass, so
        # a run covers all of them and no pass spends itself on research.
        # A starved web goes first — it is the one that needs it.
        order = list(membership.WEBS)
        starved = [name for name in order if webs.get(name, {}).get("starved")]
        if starved:
            asked_about = starved[self._turn % len(starved)]
        else:
            asked_about = order[self._turn % len(order)]
        self._turn += 1
        looked = WebFiller(store).fill(asked_about)

        joined = WebJoins(store).join(since)

        said = {"webs": {name: {"held": row["held"], "new": row["new"], "starved": row["starved"]}
                         for name, row in webs.items()},
                "looked": looked, "joined": joined, "wrote": kept.get("wrote", {})}
        quiet = [name for name, row in webs.items() if row["starved"]]
        self.shared.tell(
            "Webs: " + ", ".join(f"{name} {row['held']:,}(+{row['new']})"
                                 for name, row in webs.items() if row["held"] or row["new"])
            + (f"; quiet: {', '.join(quiet)}" if quiet else "")
            + f"; asked the world about {asked_about}"
            + (f" — {looked.get('said', '')}" if looked.get("said") else "")
            + f"; {joined['crossings']} crossing(s), {joined['same_name']} name(s) met",
            **{"web_reading": said})
        return said

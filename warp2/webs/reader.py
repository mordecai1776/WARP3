# WARP3/warp2/webs/reader.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/reader.py
#  Used by   : warp2/store/context.py (the slice's "what its webs hold"),
#              warp2/work/loop.py (made once and handed to the Context).
#  Uses      : warp2/webs/home.py, warp2/webs/order.py (lift); the practice webs
#              (warp2/webs/practice.py) are read like any other;
#              warp2/webs/connect/read.py (what the focus is connected to).
#  Description:
#    What the webs offer one focus: the other members of every web the focus
#    is in, best web for this kind of work first, each weighted by how much
#    that web helps and how firmly the member belongs - and things holding
#    the notions most strongly tied to the focus's own across separate
#    sources (the connected web, BUILD_LOG 1654c). Read only; writes
#    nothing, so a slice is still a question and never an asset.
#  User intention (Andrew, 2026-09-24): the webs "self assemble from use" —
#    and what they hold is what the next piece of work is handed first.
# ============================================================================
from __future__ import annotations

from warp2.webs.home import db


class WebReader:
    """The webs, read for one focus at a time."""

    def __init__(self, state_dir) -> None:
        """Intention: only where the webs live; the database is opened per question."""
        self.state_dir = state_dir

    def offer(self, focus: str, kind: str = "", most: int = 0) -> list:
        """[(subject, weight, web)] — the focus's web-mates, best first.

        Intention: an old web can hold most of the KG, so from each web only
        its most firmly held members are read — as many as the slice can hold
        (`most`, the slice's own budget); 0 reads them all.
        """
        from warp2.webs.order import lift
        try:
            con = db(self.state_dir)
        except Exception:
            return []
        try:
            out: dict = {}
            # Intention (Andrew, 2026-11-02: "the best practice for a code part ... obvious to models"; BUILD_LOG
            # 1075): A PART OF A FILE BRINGS ITS FILE'S WEBS. A focus "a.py::render" is in no web itself; the file
            # "a.py" is, and its practice web holds what to do and not do there. Both are read; neither is offered.
            mine_too = [focus] + ([str(focus).split("::", 1)[0]] if "::" in str(focus) else [])
            marks = ",".join("?" * len(mine_too))
            webs = con.execute(f"SELECT web, MAX(strength) FROM member WHERE subject IN ({marks}) GROUP BY web",
                               mine_too).fetchall()
            for web, mine in webs:
                helps = lift(self.state_dir, con, web, kind)
                query = (f"SELECT subject, strength FROM member WHERE web = ? AND subject NOT IN ({marks}) "
                         "ORDER BY strength DESC, subject" + (" LIMIT ?" if most else ""))
                for subject, theirs in con.execute(query, (web, *mine_too, most) if most else (web, *mine_too)):
                    weight = helps * float(mine) * float(theirs)
                    if weight > out.get(subject, (0.0, ""))[0]:
                        out[subject] = (weight, web)
            # Intention (Andrew, 2026-11-15 01:38: "the connected web that leads over it"; BUILD_LOG 1654c): WHAT THE
            # FOCUS IS CONNECTED TO - things holding the notions most strongly tied to the focus's own, across
            # separate sources (warp2/webs/connect/read.py), offered beside its web-mates.
            from warp2.webs.connect import read as connected
            for subject, weight, via in connected.offer(con, focus, most):
                if subject not in mine_too and weight > out.get(subject, (0.0, ""))[0]:
                    out[subject] = (weight, via)
            return sorted(((s, w, web) for s, (w, web) in out.items()), key=lambda r: (-r[1], r[0]))
        finally:
            con.close()

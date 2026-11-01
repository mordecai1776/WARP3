# WARP2/warp2/webs/reader.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/webs/reader.py
#  Used by   : warp2/store/context.py (the slice's "what its webs hold"),
#              warp2/work/loop.py (made once and handed to the Context).
#  Uses      : warp2/webs/home.py, warp2/webs/order.py (lift).
#  Description:
#    What the webs offer one focus: the other members of every web the focus
#    is in, best web for this kind of work first, each weighted by how much
#    that web helps and how firmly the member belongs. Read only; writes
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
            webs = con.execute("SELECT web, strength FROM member WHERE subject = ?", (focus,)).fetchall()
            for web, mine in webs:
                helps = lift(self.state_dir, con, web, kind)
                query = ("SELECT subject, strength FROM member WHERE web = ? AND subject != ? "
                         "ORDER BY strength DESC, subject" + (" LIMIT ?" if most else ""))
                for subject, theirs in con.execute(query, (web, focus, most) if most else (web, focus)):
                    weight = helps * float(mine) * float(theirs)
                    if weight > out.get(subject, (0.0, ""))[0]:
                        out[subject] = (weight, web)
            return sorted(((s, w, web) for s, (w, web) in out.items()), key=lambda r: (-r[1], r[0]))
        finally:
            con.close()

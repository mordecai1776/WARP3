# WARP3/warp2/work/side/share.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/share.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/share/ (ShareHome, FeedWriter, FeedReader, Peers),
#              warp2/nexus/here.py (FamilyHere — this machine's standing),
#              warp2/settings.py (number), warp2/work/side/step.py,
#              warp2/work/side/shared.py (tell).
#  Description:
#    The warp's own turn at sharing its public side (BUILD_LOG 1155): this
#    machine's new public facts written to its feed, then every other
#    machine's feed read from where it got to — half the turn's seconds
#    each. With no other machine yet, it only writes, so the feed is whole
#    when one comes. Said in the thread only when something moved.
#    Zero trust (BUILD_LOG 1156): only machines Andrew trusted by their key's
#    fingerprint are read; a new machine waiting, or one stopped (a bad
#    chunk, a fork, a changed key), is said in the thread.
#    Levels and families (BUILD_LOG 1159): each turn this machine keeps its
#    standing — its family and level — and, when it is the family's personal
#    nexus, takes in the machines Andrew trusted; what changed is said.
#  User intention (Andrew, 2026-11-03 22:17): "all of the ones connected should
#    have the same updating public kg ... So there needs to a lot of
#    communication." And 23:33: "We also need to have it work in a zero trust way."
#    2026-11-04 00:01: "the system recognizes levels of control."
# ============================================================================
from __future__ import annotations

from warp2.settings import number
from warp2.work.side.step import Step

# Intention: how long one sharing turn may take. A setting, because it is Andrew's to say how much of the machine
# sharing may take in one go (as the game turn's WARP3_GAME_TURN_SECONDS); the turn comes round by its measured cost,
# so a cheap turn comes round often.
TURN_SECONDS = number("WARP3_SHARE_SECONDS", 60, minimum=1)


class ShareStep(Step):
    """This machine's public facts out to its feed, and every other machine's in."""

    verb = "share_public_kg"
    target = "state:share"
    produced = ("state:share", "store:facts")
    learning = False

    def behind(self) -> bool:
        """Intention (Andrew, 2026-11-23 19:33: "Then get it to update it"; BUILD_LOG 2221): behind - so it goes next -
        while more of the lane is waiting to be shared than the last turn read (the feed sat 5.4 million entries
        behind the lane). A feed not begun, or a lane that cannot be looked at, is not called behind."""
        try:
            from warp2.share import ShareHome
            store = getattr(self.shared.loop, "store", None)
            marks = ShareHome(self.shared.root, self.shared.state).marks()
            if store is None or "written_seq" not in marks:
                return False
            end = int((store.lane._last_entry() or {}).get("seq", -1))
            return end - int(marks["written_seq"]) > int(marks.get("last_turn_read", 0))
        except Exception:  # fault: ok - a feed that cannot be looked at now is not called behind; its turn comes anyway
            return False

    def body(self) -> dict:
        """Intention: write, then read, each in half the turn; tell only what moved."""
        from warp2.share import FeedReader, FeedWriter, ShareHome
        store = getattr(self.shared.loop, "store", None)
        if store is None:
            return {"did": "no store"}
        home = ShareHome(self.shared.root, self.shared.state)
        wrote = FeedWriter(store, home).write(TURN_SECONDS / 2)
        reader = FeedReader(store, home)
        took = reader.read(TURN_SECONDS / 2)
        from warp2.nexus.here import FamilyHere
        family = FamilyHere(home)
        standing = family.standing()
        family.take_in()
        for news in reader.news + family.news:
            self.shared.tell(f"Share: {news}", trust=news)
        stated = sum(p["stated"] for p in took.values())
        ended = sum(p["ended"] for p in took.values())
        if wrote.get("written") or stated or ended:
            self.shared.tell(f"Share: {wrote.get('written', 0)} public fact(s) out to {home.dir} "
                             f"(lane read to {wrote.get('to_seq')}); in from {len(took)} other machine(s): "
                             f"{stated} new, {ended} ended", written=wrote.get("written", 0), stated=stated)
        return {"machine": home.machine, "share": str(home.dir), "wrote": wrote, "took": took,
                "trust": reader.news + family.news,
                "standing": None if standing is None else {"family": standing.family, "level": standing.level}}

# WARP3/warp2/webs/connect/read.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/read.py
#  Used by   : warp2/webs/reader.py (WebReader.offer).
#  Uses      : warp2/webs/connect/{tables,folding}.py; the webs' `term_n`,
#              `name`, `connect_unit`, `connect_link` tables.
#  Description:
#    WHAT A FOCUS IS CONNECTED TO. The focus's own notions (its tags, as the
#    forms they are in) are followed along their links to the notions most
#    strongly tied to them (meetings, not parts said inside the same
#    statement), best first; each of those brings things that
#    hold it, offered with the link's strength and named by it
#    ("conn:<notion>"), so how much each connection helps the work is
#    counted like a web's (warp2/webs/order.py). A count's values bring
#    nothing - a count is not a meaning. Only names are read; nothing is
#    expanded beyond what is asked for (`most`), and nothing is written.
#  User intention (Andrew, 2026-11-15 01:38): "Why don't you have the system
#    read directly from the KG and the compressed forms? ... And the
#    connected web that leads over it. It's basically like a picture with an
#    entire explanation book behind it." BUILD_LOG 1654c.
# ============================================================================
from __future__ import annotations

from warp2.webs.connect import folding, tables

VIA = "conn:"


def _notions(con, focus_id: int) -> set:
    """Intention: the focus's notions - each of its tags as its form (or itself), counts left out."""
    out = set()
    for tag, text, unit in con.execute(
            "SELECT t.term, n.text, u.unit FROM term_n t JOIN name n ON n.id = t.term "
            "LEFT JOIN connect_unit u ON u.tag = t.term WHERE t.subject = ?", (focus_id,)):
        if folding.folded(text) is None:
            out.add(int(unit) if unit is not None else int(tag))
    return out


def _linked(con, mine: set) -> list:
    """Intention: [(notion, strength)] tied to the focus's notions, the strongest tie for each, best first."""
    best: dict = {}
    for unit in mine:
        for other, strength in con.execute(
                "SELECT b, strength FROM connect_link WHERE a = ? AND part = 0 UNION ALL "
                "SELECT a, strength FROM connect_link WHERE b = ? AND part = 0", (unit, unit)):
            other = int(other)
            if other not in mine and float(strength) > best.get(other, 0.0):
                best[other] = float(strength)
    return sorted(best.items(), key=lambda pair: (-pair[1], pair[0]))


def offer(con, focus: str, most: int = 0) -> list:
    """Intention: [(subject, strength, "conn:<notion>")] - things holding the notions tied to the focus's, best
    first; at most `most` (0: all)."""
    if not tables.ready(con):
        return []
    found = con.execute("SELECT id FROM name WHERE text = ?", (str(focus),)).fetchone()
    if found is None:
        return []
    focus_id = int(found[0])
    out = []
    for notion, strength in _linked(con, _notions(con, focus_id)):
        text = con.execute("SELECT text FROM name WHERE id = ?", (notion,)).fetchone()
        if text is None or folding.folded(text[0]) is not None or str(text[0]).endswith("=#"):
            continue
        want = (most - len(out)) if most else -1
        for (subject,) in con.execute(
                "SELECT n.text FROM term_n t JOIN name n ON n.id = t.subject WHERE t.term = ? AND t.subject != ? "
                "ORDER BY t.subject LIMIT ?", (notion, focus_id, want)):
            out.append((str(subject), strength, VIA + str(text[0])))
        if most and len(out) >= most:
            break
    return out

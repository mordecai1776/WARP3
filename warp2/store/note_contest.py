# WARP3/warp2/store/note_contest.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/note_contest.py
#  Used by   : warp2/work/side/kg_note_contest.py (the turn that judges the notes); tests.
#  Uses      : warp2/store/notes.py (notes_on, read, PARTS, BY - a contender is just another note);
#              warp2/store/checks.py (PASSES - a pass's finding is not a contender);
#              warp2/integrity/agree.py (Agreement.judged - each judge's reading, signed and pinned to what it read).
#  Description:
#    THE NOTES ON ONE PIECE OF DATA COMPETE TO STAND. Every note anyone wrote on it is kept - the warp's own, each
#    model's, the twin's - and none is taken out here. Each judge's reading of each note is written on the note
#    itself (`judged_by:<judge>` the score out of a thousand, `judge_tags:<judge>` the tags it left), and signed in
#    the store's own record of judgements. A judge never scores its own note. The note that stands for the piece
#    of data is the one its judges score highest; which one that is, is written on the piece of data
#    (`standing_note`) and worked out again every time the notes are judged, so a better note takes the place when
#    one comes. A judge that scores the standing note at or under the pass mark is one that thinks it can do
#    better - it is named, so the turn can have it write its own.
#    Everything here is ordinary facts, so it goes into the lane and is kept dehydrated like the rest of the KG.
#  User intention (Andrew, 2026-12-03 23:49): "It should keep all of them in a dehydrated form and they should
#    compete to stay where the all judged the notes left tags and connection tags and what ever else was needed
#    and then when all of that has been submitted it should be judged and continue to be judged by the eye or a
#    model as it goes and if it thinks it is not better than what it can to it make another submission of the
#    note". BUILD_LOG 2607.
# ============================================================================
"""The notes on one piece of data as contenders: every judge's reading kept, and the one that stands."""
from __future__ import annotations

from warp2.store import notes

JUDGED = "judged_by:"
TAGS = "judge_tags:"
STANDS = "standing_note"
# Intention: what a judge is asked to hold a note to - the four things a note has to say (notes.py), no more.
CHECKS = ("it says what is in the data, fully and accurately, in the fewest words",
          "what it says is proven is proven by the data",
          "what it says is not proven is truly not proven by the data",
          "what it infers is what the data tells us and no more")
WORDS = (("SAYS", notes.SAYS), ("PROVES", notes.PROVES), ("DOES NOT PROVE", notes.DOES_NOT_PROVE),
         ("INFERS", notes.INFERS))


def contenders(store, data: str) -> list:
    """Intention: every note on this piece of data that says what the data is - a pass's finding is a note about
    a note and is not one of them. Each as notes.notes_on gives it."""
    from warp2.store import checks
    return [one for one in notes.notes_on(store, data) if one[notes.BY] not in checks.PASSES]


def line_of(held: dict) -> str:
    """Intention: a note as the one line a judge reads - its four parts, each under its own word."""
    said = []
    for word, part in WORDS:
        lines = [line.strip() for line in str(held.get(part) or "").splitlines() if line.strip()]
        if lines:
            said.append(f"{word}: {' / '.join(lines)}")
    return " | ".join(said)


def just(verdict: dict, judge: str) -> dict:
    """Intention (BUILD_LOG 2619): one judge's part of a verdict - its score, what it called wrong, its tags and
    its why - in the same shape, so keep_verdict keeps that judge's readings and no other's."""
    return {part: {judge: (verdict.get(part) or {})[judge]} if judge in (verdict.get(part) or {}) else {}
            for part in ("by", "wrong_by", "tags", "why")}


def keep_verdict(store, batch: list, verdict: dict) -> int:
    """Intention: each judge's own reading of each note written on the note and signed - a judge that called the
    note wrong is that much unsure of it, one that did not is as sure as its score. A judge's reading of its own
    note is not kept. `batch` is [(note, who wrote it, the line the judges read)]. How many readings were kept."""
    from warp2.integrity.agree import Agreement
    from warp2.record.swallowed import noted
    signed, kept = Agreement(store), 0
    # Intention (BUILD_LOG 2637; measured 2026-12-04 16:42: one judge's 20 readings took 188 s to write down - about
    # ten facts a reading, each taking the lane's lock, matching the view and syncing the disk by itself): ONE HOLD
    # OF THE LANE FOR THE WHOLE VERDICT (Store.batch). The same facts in the same order; only the lock, the view
    # check and the sync are shared.
    with store.batch():
        for at, (note, maker, line) in enumerate(batch, start=1):
            before = readings(store, note)
            for judge, score in (verdict.get("by") or {}).items():
                if str(judge) == str(maker):
                    continue
                called_wrong = at in set((verdict.get("wrong_by") or {}).get(judge) or [])
                sure = (1.0 - float(score)) if called_wrong else float(score)
                said = int(round(sure * 1000.0))   # fault: ok the store's scale of a judgement is 1..1000 (agree.py)
                store.assert_fact(note, "has", attr=f"{JUDGED}{judge}", value=str(said))
                tags = (verdict.get("tags") or {}).get(judge)
                if tags:
                    store.assert_fact(note, "has", attr=f"{TAGS}{judge}", value=", ".join(str(tag) for tag in tags))
                kept += 1
                try:
                    # Intention: a judge reading the same note again in a later round may see it differently; the
                    # signed record takes a changed score on the same words only with the reason for the change.
                    signed.judged(note, str(judge), max(1, said), saw=line.encode("utf-8"),
                                  why=(verdict.get("why") or {}).get(judge, ""),
                                  correcting="judged again in a later round of the notes" if judge in before else "")
                except Exception as exc:  # fault: ok a judge that already scored these exact bytes is not signed twice
                    noted("warp2/store/note_contest.py:keep_verdict", exc)
    return kept


def readings(store, note: str) -> dict:
    """Intention: {judge: its score out of a thousand} for one note, read off the note."""
    found = {}
    for row in store.current(subject=note):
        attr = str(row.get("attr") or "")
        if attr.startswith(JUDGED):
            try:
                found[attr[len(JUDGED):]] = float(row.get("value"))
            except (TypeError, ValueError):  # fault: ok a reading that is not a number is no reading
                continue
    return found


def stand(store, data: str) -> dict:
    """Intention: the contender its judges score highest is written on the piece of data as the note that stands;
    every contender is kept. A note nobody has judged cannot stand over one that was. What was found."""
    scored = []
    for one in contenders(store, data):
        said = readings(store, one["note"])
        if said:
            scored.append((sum(said.values()) / len(said), len(said), one["note"]))
    if not scored:
        return {"standing": "", "contenders": len(contenders(store, data)), "judged": 0}
    mean, _many, best = max(scored, key=lambda row: (row[0], row[1], row[2]))
    store.assert_fact(data, "has", attr=STANDS, value=best)
    return {"standing": best, "score": round(mean, 1), "contenders": len(contenders(store, data)),
            "judged": len(scored)}


def standing(store, data: str) -> str:
    """Intention: the note that stands for this piece of data now; "" when none has been judged."""
    rows = store.current(subject=data, attr=STANDS)
    return str(rows[0].get("value") or "") if rows else ""


def thinks_it_can_do_better(store, note: str, pass_mark: float) -> list:
    """Intention: the judges that scored this note at or under the pass mark (a share of the scale) - each is to
    write its own note on the same data."""
    return sorted(judge for judge, score in readings(store, note).items() if score / 1000.0 <= float(pass_mark))   # fault: ok the same 1..1000 scale

# WARP3/warp2/webs/meaning_webs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/meaning_webs.py
#  Used by   : warp2/webs/builder.py.
#  Uses      : warp2/webs/home.py, warp2/webs/settings.py (iceberg, vigilance, name_bar),
#              warp2/webs/order.py (carry), warp2/webs/arbiter.py (apart),
#              warp2/store/overgraph.py (terms_of, read only),
#              warp2/webs/web_tags.py (existing web tags keep their names); numpy (each tag's things as
#              one number of bits, BUILD_LOG 2933); warp2/webs/new_web_split.py (what each new web is
#              beside last turn's, BUILD_LOG 2953); psutil (the process's own memory after each step,
#              BUILD_LOG 3008). RowTotals (BUILD_LOG 3009) puts the row totals before and after on the record;
#              ChurnByCut (BUILD_LOG 3010) splits the changed rows by their distance from the vigilance;
#              FlipBack (BUILD_LOG 3011) keeps this turn's near-cut joined and left rows (table
#              meaning_near_churn) and counts next turn how many flipped back. LeftByNewFit (BUILD_LOG 3026)
#              counts the rows that left by their NEW below-cut fit beside their old strength (count only);
#              BUILD_LOG 3031 adds old_only_by_new_band, and OldOnlyShare files the old-only share with how sure
#              it is (a temperature, not a floor) and pooled over turns (table meaning_old_only_pool).
#              BUILD_LOG 3034: NewOnlyShare files the mirror share new_only / (both + new_only) the same way
#              (table meaning_new_only_pool), as its own line. BUILD_LOG 3035 adds new_only_by_old_band:
#              the new-only rows by how far their OLD strength sat from the cut (jitter at the line vs real
#              disagreement about belonging).
#              BUILD_LOG 3061: SharedStrengths - one float per distinct strength, read and gathered (memory only).
#              BUILD_LOG 3064: `before` is a view of each web's standing members, not a second copy of them.
#              warp2/webs/later_fit.py (BUILD_LOG 3070): LaterFitCount counts the fits a later concept lowered
#              in the same web (count only).
#  Description:
#    The meaning webs, by Formal Concept Analysis: a web is the largest set
#    of things that share exactly a set of tags. For the same tags there is
#    one answer, so they are provable, not guessed. Only webs that hold at
#    least the iceberg share of things are kept (a learned setting). Then,
#    like Adaptive Resonance, a thing that shares only part of a web's tags
#    joins it if the part is at least the vigilance (learned), with that
#    part as its strength — so membership is a gradient, not in or out.
#    Which web is more general than which is kept too, so the webs link.
#    Tags are read a few at a time: as many new things as are known already
#    plus one, and as many of the oldest again, so the work grows with the
#    KG, never all at once.
#  User intention (Andrew, 2026-09-24): "categorical separation" that is
#    provable, with "settings that can be set".
# ============================================================================
from __future__ import annotations

import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from warp2.webs import settings
from warp2.webs.home import db, tick
from warp2.webs.later_fit import LaterFitCount

MEANING = "meaning"


def read_terms(state_dir, overgraph, subjects) -> dict:
    """The tags of some new subjects, and as many of the oldest read again.

    Intention: smooth growth — each turn takes as many new things as are
    already known, plus one (1, 2, 4, 8 ...), so a turn's work follows the
    size of what is already built and the first turn on a big KG is small.
    """
    con = db(state_dir)
    with con:
        now = tick(con)
        known = {r[0]: r[1] for r in con.execute("SELECT subject, tick FROM term_read")}
        new = [s for s in subjects if s not in known][:len(known) + 1]
        old = sorted((t, s) for s, t in known.items())[:len(new) + 1]
        todo = new + [s for _t, s in old]
        for subject in todo:
            con.execute("DELETE FROM term WHERE subject = ?", (subject,))
            con.executemany("INSERT OR IGNORE INTO term VALUES (?, ?)",
                            [(subject, t) for t in overgraph.terms_of(subject)])
            con.execute("INSERT OR REPLACE INTO term_read VALUES (?, ?)", (subject, now))
    con.close()
    return {"read": len(todo), "known": len(known) + len(new)}


def context(con) -> dict:
    """Intention: {subject: set of tags} as last read; things with no tags are left out."""
    out: dict = {}
    # Intention (Remy 2026-11-01): one string per name, not one per row. sqlite hands back a new str for every
    # row, so each tag was kept once per thing that has it and each subject once per web it is in (the webs turn
    # took the runner to 12.5 GB private, 2026-11-01 08:02). Interned names compare the same; only copies go.
    one = sys.intern
    for subject, term in con.execute("SELECT subject, term FROM term"):
        out.setdefault(one(subject), set()).add(one(term))
    return out


def _bits(things: dict, least: int) -> tuple:
    """The things in one fixed order, and each tag held by at least `least` things as one whole number whose bit k
    is set when thing k has the tag.

    Intention (BUILD_LOG 2933): a set of things as one number, so two sets meet in one step and are counted in
    one - whatever the number of things. Only the tags that at least `least` things have are made: no other tag
    can begin a web or be in a web's tags (a web holds at least `least` things, and every one of them has each of
    its tags).
    """
    import numpy as np
    order = list(things)
    place = {subject: k for k, subject in enumerate(order)}
    by_tag: dict = {}
    for subject, tags in things.items():
        at = place[subject]
        for t in tags:
            by_tag.setdefault(t, []).append(at)
    masks = {}
    for t, places in by_tag.items():
        if len(places) < least:
            continue
        on = np.zeros(len(order), dtype=np.uint8)
        on[np.asarray(places, dtype=np.int64)] = 1
        masks[t] = int.from_bytes(np.packbits(on, bitorder="little").tobytes(), "little")
    return order, masks


def _things_of(mask: int, order: list) -> frozenset:
    """Intention (BUILD_LOG 2933): the things a number of bits stands for."""
    import numpy as np
    if not order:
        return frozenset()
    raw = np.frombuffer(mask.to_bytes((len(order) + 7) // 8, "little"), dtype=np.uint8)
    return frozenset(order[k] for k in np.flatnonzero(np.unpackbits(raw, bitorder="little")[:len(order)]).tolist())


def concepts(things: dict, least: int) -> list:
    """Every formal concept holding at least `least` things: [(extent, intent)].

    Intention: extents are closed under meeting — each concept's things are
    where two others' things meet — so starting from each tag's things and
    meeting them until nothing new comes gives every concept, and only those.
    Intention (BUILD_LOG 2933; Andrew 2026-11-11 21:31: "It works in chunks of time and not in the moment"): THE
    SAME CONCEPTS, FOUND WITH EACH SET OF THINGS AS ONE NUMBER (`_bits`). Before, every meeting was a Python set of
    tens of thousands of things made and hashed, and every web's tags were found by making a set of each of its
    things' tags: with the webs grown from 295 to 930 this step went from 190 s to 2,047 s of a turn (journal,
    2026-12-08 and 2026-12-13). A web's tags are the tags whose things hold all of its things - the same tags.
    """
    order, masks = _bits(things, least)
    found = set(masks.values())
    fresh = list(found)
    while fresh:
        made = []
        for e in fresh:
            for f in list(found):
                g = e & f
                if g.bit_count() >= least and g not in found:
                    found.add(g)
                    made.append(g)
        fresh = made
    out = []
    for mask in found:
        intent = frozenset(t for t, m in masks.items() if mask & m == mask)
        if intent:
            out.append((_things_of(mask, order), intent))
    return sorted(out, key=lambda c: (-len(c[0]), sorted(c[1])))


def covers(found: list) -> list:
    """Intention: (general, specific) for each concept and the concepts right above it in the lattice.
    Intention (BUILD_LOG 2933): which concept is above which is worked out once and read from then on. Before, for
    every concept and every two above it, "is this one inside that one" was asked again of the whole sets of
    things - about 2,800 s of a turn at 930 webs (the drop_gone_and_link step, 2026-12-13). The same pairs, in the
    same order."""
    extents = [e for e, _t in found]
    above = [[j for j, f in enumerate(extents) if j != i and e < f] for i, e in enumerate(extents)]
    over = [set(mine) for mine in above]
    pairs = []
    for i, mine in enumerate(above):
        for j in mine:
            # Intention: j is right above i unless another concept above i is itself below j.
            if not any(k != j and j in over[k] for k in mine):
                pairs.append((j, i))
    return pairs



def _name(intent) -> str:
    """Intention: a readable name — its tags without their prefixes."""
    return ", ".join(sorted(t.split(":", 1)[-1] for t in intent))


def write(state_dir) -> dict:
    """Intention: the meaning webs found again from the tags read so far; what was found."""
    from warp2.webs import arbiter, new_web_split, order, web_tags
    # Intention (BUILD_LOG 1328, claude-372/muse-1319): the meaning part took 3,091 s of the webs turn (15787) and
    # nobody could see which of its steps took it. Each step's seconds go into the record, so the cost is seen.
    # Intention (BUILD_LOG 2917): the step running NOW is written down too (state/webs/meaning_step_now.json), so a
    # meaning part that runs for hours (3 h 50 min on 2026-12-13, against 15-70 min before) shows which step holds it
    # while it runs, not only after it ends - and a restart that cuts it leaves that step named.
    took = PartClock(Path(state_dir) / "webs" / "meaning_step_now.json")
    # Intention (BUILD_LOG 2953): last turn's new webs are read first, so a kept file that cannot be read stops the
    # turn before any web is touched.
    last_turn = new_web_split.NewWebRecord(state_dir)
    con = db(state_dir)
    with con:
        things = context(con)
        took.mark("read_tags")
        least = max(2, math.ceil(settings.value(state_dir, "iceberg") * len(things)))
        vigilance = settings.value(state_dir, "vigilance")
        took.know(things=len(things), least=least, vigilance=vigilance)
        found = concepts(things, least)
        took.know(concepts=len(found))
        took.mark("find_concepts")
        # Intention (BUILD_LOG 914): the members as they stand, with their strengths, so a web whose members did not
        # change is left as it is — before, every run deleted and rewrote every membership row (7.08 million,
        # measured 2026-10-29) whether anything moved or not, and the webs file grew to 6.3 GB.
        # Intention (BUILD_LOG 2949): the standing rows are read ONCE. Before, the same join was read twice in a
        # row (members_of for `before`, then again with strengths for `standing`); read_standing took 2,745 s of
        # the 2026-12-14 turn with ~930 webs. `before` is made from the one read, in the same order.
        before, standing = _standing_and_before(con)
        took.mark("read_standing")
        # Intention (BUILD_LOG 2953, Muse 3778): last turn's names, read before the table is cleared, so each web
        # new this turn can say what it is beside them (warp2/webs/new_web_split.py).
        table_names = [n for (n,) in con.execute("SELECT name FROM web WHERE kind = ?", (MEANING,))]
        con.execute("DELETE FROM web WHERE kind = ?", (MEANING,))
        con.execute("DELETE FROM web_link")
        now = tick(con)
        by_tag: dict = {}
        for subject, tags in things.items():
            for t in tags:
                by_tag.setdefault(t, set()).add(subject)
        # Intention (BUILD_LOG 914): the oracle's "apart" answers read once, not once per nearby thing.
        set_apart = arbiter.apart_set(con)
        took.mark("clear_and_index")
        made, intents = [], []
        # Intention (BUILD_LOG 3061): the fits of this turn share one float per value too (gather_members grew the
        # runner 19.6 -> 26.6 GB on 2026-12-18).
        fits = SharedStrengths()
        for extent, intent in found:
            hub = _name(intent)
            near = set().union(*(by_tag.get(t, set()) for t in intent))
            held = {}
            for subject in near:
                tags = things[subject]
                fit = 1.0 if subject in extent else len(tags & intent) / len(intent)
                if fit >= (1.0 if subject in extent else vigilance) and (hub, subject) not in set_apart:
                    held[subject] = fits.one(fit)
            made.append((hub, len(extent), held))
            intents.append(intent)
        took.mark("gather_members")
        # Intention: EXISTING WEB TAGS KEEP THEIR NAMES (web_tags.py): a
        # concept whose things are mostly those of a meaning web already there
        # is that web, changed; a new one is made only when none fits.
        # Intention (BUILD_LOG 1271, muse-1261): the name is kept at its own, forgiving bar (never above the
        # vigilance), so a strict join draw does not rename every web that drifted a little.
        keep_name = settings.name_bar(state_dir, vigilance)
        pairs = web_tags.match(before, [list(h) for _n, _s, h in made], vigilance, MEANING, now, name_bar=keep_name)
        web_tags.parents(con, pairs)
        took.mark("match_names")
        ids = [wid for wid, _p in pairs]
        # Intention: several concepts may match ONE standing web (web_tags.match); their members join under that id
        # as they always did (the later fit for a subject wins, as INSERT OR REPLACE did), and the web is compared
        # and rewritten once, whole.
        wanted: dict = {}
        # Intention (BUILD_LOG 3026, Muse 3887/3889): the concepts each web was matched by, so a row that left it can
        # be given its new fit by the same intents - for the count only.
        matched_by: dict = {}
        for (hub, _size, _held), intent, wid in zip(made, intents, ids):
            matched_by.setdefault(wid, []).append((hub, intent))
        # Intention (BUILD_LOG 3070, Muse 3984): how often the later concept's fit lowers an earlier one in the
        # same web is counted before it is judged - count only, the join is as it was.
        later_fit = LaterFitCount()
        for (hub, size, held), wid in zip(made, ids):
            con.execute("INSERT OR REPLACE INTO web VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (wid, MEANING, hub, size, 0.5, 0.0, 0.0, now))
            later_fit.add(wanted.setdefault(wid, {}), held)
            wanted[wid].update(held)
        # Intention (BUILD_LOG 929): ONLY THE DIFFERENCE IS WRITTEN. Measured 2026-10-29 after 914: every web's
        # membership shifts a little whenever terms change, so "kept whole" never fired and all 7 million rows
        # were still deleted and written again (the meaning part: 860 s). Now a web's rows that did not change are
        # not touched; members that left are deleted by (web, subject); new and changed ones are written.
        kept_whole, rewritten, written, removed = 0, 0, 0, 0
        why = RewriteReasons(RewriteReasons.prints_of(standing))
        totals = RowTotals(standing)
        totals.add_gone(standing, wanted)
        churn = ChurnByCut(vigilance)
        flips = FlipBack(con, churn)
        flips.add_gone(wanted)
        left_fit = LeftByNewFit(churn)
        old_only_share = OldOnlyShare(con)
        new_only_share = NewOnlyShare(con)
        for wid, held in wanted.items():
            stand = standing.get(wid, {})
            totals.add(wid in standing, stand, held)
            left_fit.add(wid in standing, stand, held, matched_by.get(wid, ()), things, set_apart)
            flips.add(wid, wid in standing, stand, held)
            if stand == held:
                kept_whole += 1
                continue
            rewritten += 1
            why.add(wid in standing, stand, held)
            churn.add(wid in standing, stand, held)
            gone = [(wid, subject) for subject in stand if subject not in held]
            changed = [(wid, subject, fit) for subject, fit in held.items() if stand.get(subject) != fit]
            con.executemany("DELETE FROM member WHERE web = ? AND subject = ?", gone)
            con.executemany("INSERT OR REPLACE INTO member VALUES (?, ?, ?)", changed)
            written += len(changed)
            removed += len(gone)
        flips.save()
        share_line = old_only_share.file(left_fit.both, left_fit.old_only)
        mirror_line = new_only_share.file(left_fit.both, left_fit.new_only)
        took.mark("write_rows")
        # Intention: a web that is gone (no concept matched it this run) loses its members.
        con.executemany("DELETE FROM member WHERE web = ?", [(w,) for w in before if w not in set(ids)])
        con.executemany("INSERT OR IGNORE INTO web_link VALUES (?, ?)",
                        [(ids[g], ids[s]) for g, s in covers(found)])
        took.mark("drop_gone_and_link")
        # Intention (BUILD_LOG 2953, Muse 3778): whether the webs grow by new meaning or by finer cuts of the old is
        # shown, not guessed: each new web's kind beside last turn's webs, and the things no old web held. Its
        # seconds are in its own record, so the steps above keep their names.
        found_names = [_name(intent) for _e, intent in found]

        def unheld(new_names: set) -> int:
            """Intention: how many things the new webs hold that no old web held."""
            left = set().union(*(e for e, intent in found if _name(intent) in new_names)) if new_names else set()
            for members in before.values():
                left -= members
            return len(left)

        # Intention (BUILD_LOG 2955, Muse 3781): this turn's whole tags, so each new web says whether its name may
        # fold two tags that differ only by prefix into one.
        forms = new_web_split.forms_of(intent for _e, intent in found)
        new_webs = new_web_split.split(last_turn, table_names, found_names, unheld, forms)
        del forms
        # Intention (Remy 2026-11-01): what is written is let go before the record is carried, so the old and new
        # memberships are not held alongside every other copy of them at once.
        n_webs, n_things = len(found), len(things)
        del made, intents, matched_by, wanted, standing, by_tag, set_apart, found, things
        order.carry(con, before, order.members_of(con, MEANING))
        took.mark("carry_order")
    con.close()
    took.mark("commit")
    return {"webs": n_webs, "things": n_things, "least": least,
            "members_kept_whole": kept_whole, "members_rewritten": rewritten,
            "member_rows_written": written, "member_rows_removed": removed,
            "vigilance": vigilance, "name_bar": keep_name, "why_rewritten": why.as_dict(),
            "row_totals": totals.as_dict(), "churn_by_cut": churn.as_dict(),
            "flip_back": flips.as_dict(), "left_by_new_fit": left_fit.as_dict(),
            "old_only_share": share_line, "new_only_share": mirror_line, "later_fit": later_fit.as_dict(),
            "seconds_by_step": took.as_dict(), "private_gb_after_step": took.memory_dict(), "new_webs": new_webs}


class PartClock:
    """Seconds spent in each step of one meaning write, in the order the steps ran.

    Intention (BUILD_LOG 1328): measure before fixing — the meaning part's time is split by step, so the next fix
    goes to the step that costs, not the one guessed.
    """

    def __init__(self, note=None) -> None:
        """Intention: the clock starts when the write starts; with a note path, the step running now is written there."""
        self.last = time.monotonic()
        self.steps: dict = {}
        self.note = Path(note) if note else None
        self.facts: dict = {}
        # Intention (BUILD_LOG 3008): the process's own memory after each step, in GB, beside its seconds. On
        # 2026-12-16 the runner held 26 GB of its own inside the meaning part with 5 GB of commit left, and which
        # step grew it could not be seen; now it is, so a memory fix goes to the step that grows, not one guessed.
        self.memory: dict = {}
        self._tell("")

    def know(self, **facts) -> None:
        """Intention: sizes and settings of this write (things, concepts, vigilance) ride on the live note."""
        self.facts.update(facts)

    def mark(self, step: str) -> None:
        """Intention: the seconds since the last mark are filed under this step; the live note moves on."""
        now = time.monotonic()
        self.steps[step] = round(self.steps.get(step, 0.0) + now - self.last, 3)
        self.last = now
        held = own_private_gb()
        if held is not None:
            self.memory[step] = held
        self._tell(step)

    def _tell(self, last_done: str) -> None:
        """Intention: the live note, written whole (temp file then replace); a failed write never stops the webs."""
        if self.note is None:
            return
        body = {"last_done": last_done, "running_after_it": last_done != "commit",
                "since": datetime.now(timezone.utc).isoformat(timespec="seconds"), "pid": os.getpid(),
                "seconds_by_step": dict(self.steps), "private_gb_after_step": dict(self.memory), **self.facts}
        try:
            from warp2.record.kept_file import write_kept
            write_kept(self.note, body)
        except OSError:
            pass

    def as_dict(self) -> dict:
        """Intention: the steps and their seconds as they go into the turn's record."""
        return dict(self.steps)

    def memory_dict(self) -> dict:
        """Intention (BUILD_LOG 3008): the process's own memory in GB after each step, as it goes into the turn's
        record; a step whose memory could not be read is left out, never filled in."""
        return dict(self.memory)


def own_private_gb():
    """Intention (BUILD_LOG 3008): this process's own memory (what a fresh start would give back) in GB, two places;
    None when it cannot be read - the webs never stop for a reading."""
    try:
        import psutil
        info = psutil.Process(os.getpid()).memory_info()
        return round(int(getattr(info, "private", None) or info.vms) / 1e9, 2)
    except Exception:  # fault: ok - a memory reading is only shown; a machine that cannot give one shows none
        return None


class RewriteReasons:
    """Why the webs that were not kept whole were rewritten, counted in one place.

    Intention (muse-1253, 2026-11-05): "members_kept_whole" was 0 in every run while 0.8 to 14 million member rows
    were written a run; the cause was guessed (float strengths, ids, vigilance), not seen. This counts it: a web
    under a new id (none of its rows stood before), members that joined, members that left, members whose
    strength moved, and the largest move, so the next run's record says which one it is.
    """

    def __init__(self, standing_prints: set | None = None) -> None:
        """Intention: every count starts at nothing; the standing member sets' prints are kept to compare against."""
        self.new_ids = 0
        self.joined = 0
        self.left = 0
        self.moved = 0
        self.largest_move = 0.0
        # Intention (BUILD_LOG 1262, muse-1257/claude-349): "cause 1" was a web whose members did not change but
        # whose id did. webs_under_new_id alone cannot tell that from a web that changed enough to lose its name
        # (web_tags.match keeps a name only at overlap >= the vigilance in force). This counts the first kind only:
        # a web under a new id whose exact member set stood before under another id.
        self.standing_prints = standing_prints or set()
        self.same_members_new_id = 0

    @staticmethod
    def prints_of(standing: dict) -> set:
        """Intention: one print per standing web's member set, so an unchanged set under a new id can be seen."""
        return {hash(frozenset(members)) for members in standing.values() if members}

    def add(self, stood_before: bool, stand: dict, held: dict) -> None:
        """Intention: one rewritten web's differences added to the counts."""
        if not stood_before:
            self.new_ids += 1
            if held and hash(frozenset(held)) in self.standing_prints:
                self.same_members_new_id += 1
        for subject, fit in held.items():
            old = stand.get(subject)
            if old is None:
                self.joined += 1
            elif old != fit:
                self.moved += 1
                self.largest_move = max(self.largest_move, abs(old - fit))
        self.left += sum(1 for subject in stand if subject not in held)

    def as_dict(self) -> dict:
        """Intention: the counts as they go into the turn's record."""
        return {"webs_under_new_id": self.new_ids, "rows_joined": self.joined, "rows_left": self.left,
                "rows_strength_moved": self.moved, "largest_strength_move": self.largest_move,
                "same_members_new_id": self.same_members_new_id}


class RowTotals:
    """How many member rows stood before the turn, how many after, and how many stayed exactly as they were.

    Intention (BUILD_LOG 3009, Muse 3866): "rows_joined" counts a row as joined when its web did not hold it
    before; written rows are only the joined and the moved ones, so the record never said how many rows stood
    unchanged or how many stood at all. 1.13 million joined could be growth or rows re-earned; the totals tell
    which. Rows joined into a web under a new id, and rows lost with a web that is gone, are kept apart.
    """

    def __init__(self, standing: dict) -> None:
        """Intention: the rows standing at the start of the turn are counted once, from the rows already read."""
        self.before = sum(len(members) for members in standing.values())
        self.after = 0
        self.unchanged = 0
        self.joined_into_new_ids = 0
        self.in_gone_webs = 0

    def add(self, stood_before: bool, stand: dict, held: dict) -> None:
        """Intention: one web of this turn - its rows after, the rows that stayed the same, rows of a new id."""
        self.after += len(held)
        self.unchanged += sum(1 for subject, fit in held.items() if stand.get(subject) == fit)
        if not stood_before:
            self.joined_into_new_ids += len(held)

    def add_gone(self, standing: dict, kept_ids) -> None:
        """Intention: the rows of the standing webs that no concept matched this turn (they are deleted)."""
        self.in_gone_webs += sum(len(members) for wid, members in standing.items() if wid not in kept_ids)

    def as_dict(self) -> dict:
        """Intention: the totals as they go into the turn's record."""
        return {"rows_before": self.before, "rows_after": self.after, "rows_unchanged": self.unchanged,
                "rows_joined_into_new_ids": self.joined_into_new_ids, "rows_in_gone_webs": self.in_gone_webs}


class ChurnByCut:
    """The changed rows of webs that stood before, split by how far their strength sits from the vigilance.

    Intention (BUILD_LOG 3010, Muse 3869): the record counted joined, left and moved rows but kept no strengths,
    so it could not say whether the churn is rows near the cut flipping in and out (vigilance churn) or rows far
    above it (the tags themselves changing). Each changed row is put in one band by its distance from the
    vigilance - the new strength for joined and moved rows, the old one for rows that left; a strength of 1.0
    (the thing is in the web's extent) is its own band. Webs under a new id are left out (name churn, counted in
    row_totals as rows_joined_into_new_ids).
    """

    BANDS = (("near", 0.05), ("mid", 0.15), ("far", math.inf))

    def __init__(self, vigilance: float) -> None:
        """Intention: every band starts at nothing for each kind of change."""
        self.vigilance = float(vigilance)
        self.counts = {kind: {"near": 0, "mid": 0, "far": 0, "full": 0} for kind in ("joined", "left", "moved")}

    def band(self, strength: float) -> str:
        """Intention: the band one strength falls in."""
        if strength >= 1.0:
            return "full"
        distance = abs(strength - self.vigilance)
        return next(name for name, upto in self.BANDS if distance < upto)

    def add(self, stood_before: bool, stand: dict, held: dict) -> None:
        """Intention: one rewritten web's changed rows put in their bands; a web under a new id is skipped."""
        if not stood_before:
            return
        for subject, fit in held.items():
            old = stand.get(subject)
            if old is None:
                self.counts["joined"][self.band(fit)] += 1
            elif old != fit:
                self.counts["moved"][self.band(fit)] += 1
        for subject, old in stand.items():
            if subject not in held:
                self.counts["left"][self.band(old)] += 1

    def as_dict(self) -> dict:
        """Intention: the bands as they go into the turn's record, with the band edges said."""
        return {"vigilance": self.vigilance, "near_below": 0.05, "mid_below": 0.15, **self.counts}


class FlipBack:
    """Whether the rows that crossed the cut by a little last turn crossed back this turn.

    Intention (BUILD_LOG 3011, Muse 3871): to choose between a two-turn hold and a new vigilance, the number that
    decides is flip-back - "how many near rows that left are back next turn, and how many near joined rows leave
    next turn". The record keeps only counts and a row that left is deleted, so this cannot be read from what was
    filed. The near-band joined and left rows of webs that stood before (the same rows ChurnByCut counts as near)
    are kept by (web, subject) in the table meaning_near_churn, written in the same commit as the turn; the next
    turn counts them against its own rows. Rows of last turn's webs that are gone now are counted apart.
    BUILD_LOG 3012, Muse 3874: a row that left near and is back near is the flip; one back far above the cut
    has really changed. So the rows back are also counted by the band they return in (back_by_band), and the
    near joined rows still held are counted by the band they stand in now (joined_still_by_band). The band is
    read from this turn's strength, already in hand; nothing new is kept.
    """

    TABLE = "meaning_near_churn"

    def __init__(self, con, churn: "ChurnByCut") -> None:
        """Intention: last turn's near rows read once, by web; this turn starts with none kept."""
        self.con = con
        self.churn = churn
        con.execute(f"CREATE TABLE IF NOT EXISTS {self.TABLE} (web TEXT, subject TEXT, kind TEXT, "
                    "PRIMARY KEY (web, subject, kind))")
        self.last: dict = {}
        for web, subject, kind in con.execute(f"SELECT web, subject, kind FROM {self.TABLE}"):
            self.last.setdefault(web, {}).setdefault(kind, set()).add(sys.intern(subject))
        self.last_left = sum(len(k.get("left", ())) for k in self.last.values())
        self.last_joined = sum(len(k.get("joined", ())) for k in self.last.values())
        self.back, self.left_again, self.left_in_gone, self.joined_in_gone = 0, 0, 0, 0
        self.back_by_band: dict = {}
        self.joined_still_by_band: dict = {}
        self.now: list = []

    def add_gone(self, kept_ids) -> None:
        """Intention: last turn's near rows whose web no concept matched this turn; neither back nor left again."""
        for web, kinds in self.last.items():
            if web not in kept_ids:
                self.left_in_gone += len(kinds.get("left", ()))
                self.joined_in_gone += len(kinds.get("joined", ()))

    def add(self, wid, stood_before: bool, stand: dict, held: dict) -> None:
        """Intention: one web of this turn - last turn's near rows checked against it, this turn's near rows kept."""
        kinds = self.last.get(wid, {})
        for subject in kinds.get("left", ()):
            if subject in held:
                self.back += 1
                band = self.churn.band(held[subject])
                self.back_by_band[band] = self.back_by_band.get(band, 0) + 1
        for subject in kinds.get("joined", ()):
            if subject not in held:
                self.left_again += 1
            else:
                band = self.churn.band(held[subject])
                self.joined_still_by_band[band] = self.joined_still_by_band.get(band, 0) + 1
        if not stood_before or stand == held:
            return
        for subject, fit in held.items():
            if subject not in stand and self.churn.band(fit) == "near":
                self.now.append((wid, subject, "joined"))
        for subject, old in stand.items():
            if subject not in held and self.churn.band(old) == "near":
                self.now.append((wid, subject, "left"))

    def save(self) -> None:
        """Intention: this turn's near rows replace last turn's, in the turn's own commit."""
        self.con.execute(f"DELETE FROM {self.TABLE}")
        self.con.executemany(f"INSERT OR IGNORE INTO {self.TABLE} VALUES (?, ?, ?)", self.now)

    def as_dict(self) -> dict:
        """Intention: the flip-back counts as they go into the turn's record, with this turn's kept rows said."""
        return {"last_turn_near_left": self.last_left, "back_this_turn": self.back,
                "back_by_band": dict(self.back_by_band),
                "last_turn_near_joined": self.last_joined, "left_again_this_turn": self.left_again,
                "joined_still_by_band": dict(self.joined_still_by_band),
                "last_left_in_gone_webs": self.left_in_gone, "last_joined_in_gone_webs": self.joined_in_gone,
                "kept_near_joined": sum(1 for r in self.now if r[2] == "joined"),
                "kept_near_left": sum(1 for r in self.now if r[2] == "left")}


class LeftByNewFit:
    """The rows that left a web that stood before, counted by their NEW fit below the cut beside their OLD strength.

    Intention (BUILD_LOG 3026, Muse 3887/3889, Claude 1175): the gate for a hold must count the rows the hold would
    take - the ones whose NEW fit fell just below the cut - not the ones that stood near the cut by their old
    strength. The new fit of a row that left was never kept. It is worked out here for former members only, from
    the same intents the web was matched by this turn, and spent on nothing but this count: no membership, no
    hold, nothing reads it as a pass. One line carries the overlap: near by old, near by new, both, old-only,
    new-only. A row that left with no fit at all was not measured, so it is never in old-only or near-by-new; it
    is counted apart by kind (no tag of the intent left on the thing; the oracle's apart set) and by its old band.
    """

    def __init__(self, churn: "ChurnByCut") -> None:
        """Intention: every count starts at nothing; the bands are ChurnByCut's own."""
        self.churn = churn
        self.left, self.with_fit = 0, 0
        self.near_by_old, self.near_by_new, self.both, self.old_only, self.new_only = 0, 0, 0, 0, 0
        self.new_fit_by_band: dict = {}
        self.old_only_by_new_band: dict = {}
        self.new_only_by_old_band: dict = {}
        self.no_fit = {kind: {"old_near": 0, "old_not_near": 0} for kind in ("no_intent_tag", "apart")}

    @staticmethod
    def new_fit(subject, concepts, things: dict, set_apart) -> tuple:
        """Intention: (fit or None, why none) - the best fit over the matching concepts, or why none was taken."""
        tags = things.get(subject) or set()
        best, apart = None, False
        for hub, intent in concepts:
            shared = len(tags & intent)
            if not shared:
                continue
            if (hub, subject) in set_apart:
                apart = True
                continue
            fit = shared / len(intent)
            best = fit if best is None else max(best, fit)
        return best, ("apart" if apart else "no_intent_tag")

    def add(self, stood_before: bool, stand: dict, held: dict, concepts, things: dict, set_apart) -> None:
        """Intention: one web's rows that left, each put in the overlap or in left-with-no-fit."""
        if not stood_before:
            return
        for subject, old in stand.items():
            if subject in held:
                continue
            self.left += 1
            old_near = self.churn.band(old) == "near"
            self.near_by_old += old_near
            fit, why = self.new_fit(subject, concepts, things, set_apart)
            if fit is None:
                self.no_fit[why]["old_near" if old_near else "old_not_near"] += 1
                continue
            self.with_fit += 1
            band = self.churn.band(fit)
            self.new_fit_by_band[band] = self.new_fit_by_band.get(band, 0) + 1
            new_near = band == "near"
            self.near_by_new += new_near
            self.both += old_near and new_near
            self.old_only += old_near and not new_near
            if old_near and not new_near:
                # Intention (BUILD_LOG 3031, Muse 3891/3893): how far the old-only rows fell, apart from all leavers.
                self.old_only_by_new_band[band] = self.old_only_by_new_band.get(band, 0) + 1
            self.new_only += new_near and not old_near
            if new_near and not old_near:
                # Intention (BUILD_LOG 3035, Muse 3903): how far the new-only rows sat from the cut before.
                old_band = self.churn.band(old)
                self.new_only_by_old_band[old_band] = self.new_only_by_old_band.get(old_band, 0) + 1

    def as_dict(self) -> dict:
        """Intention: the overlap line as it goes into the turn's record; it says it is a count only."""
        return {"count_only": True, "left": self.left, "left_with_fit": self.with_fit,
                "near_left_by_old": self.near_by_old, "near_fail_by_new": self.near_by_new,
                "both": self.both, "old_only": self.old_only, "new_only": self.new_only,
                "new_fit_by_band": dict(self.new_fit_by_band),
                "old_only_by_new_band": dict(self.old_only_by_new_band),
                "new_only_by_old_band": dict(self.new_only_by_old_band),
                "left_with_no_fit": {k: dict(v) for k, v in self.no_fit.items()}}


class OldOnlyShare:
    """The share old_only / (both + old_only), this turn's and pooled over turns, each with how sure it is.

    Intention (BUILD_LOG 3031, Muse 3891/3893): over half = the hold would take wrong rows, under a quarter =
    mostly right. A share over a handful of rows is noise. Muse asked for a floor of 30 rows; Andrew's rule is
    temperatures, not bars ("instead of hard limits there should be a design to make the need to have said limit
    not exist"), so no count is cut off: each share carries its 95% Wilson range, and how wide it is says how far
    to trust it. Small turns are not thrown away: every turn's counts are added to a pool kept in the turn's own
    commit (table meaning_old_only_pool), and the pooled share says how many turns went in, so it is never read
    as one turn's. Count only: nothing reads it as a pass.
    """

    TABLE = "meaning_old_only_pool"
    # Intention (BUILD_LOG 3034): the name of the one-sided count, so the mirror share (NewOnlyShare) is this same
    # class with its own table and count name, not a copy of it.
    SIDE = "old_only"

    def __init__(self, con) -> None:
        """Intention: the pool so far read once (none yet = nothing pooled)."""
        self.con = con
        con.execute(f"CREATE TABLE IF NOT EXISTS {self.TABLE} (id INTEGER PRIMARY KEY, turns INTEGER, "
                    f"both INTEGER, {self.SIDE} INTEGER)")
        row = con.execute(f"SELECT turns, both, {self.SIDE} FROM {self.TABLE} WHERE id = 1").fetchone()
        self.turns, self.both, self.side = row if row else (0, 0, 0)

    @staticmethod
    def share(both: int, side: int) -> dict:
        """Intention: the share side / (both + side) and its 95% Wilson range; with no rows there is no share,
        said as None."""
        n = both + side
        if not n:
            return {"rows": 0, "share": None, "low": None, "high": None}
        p, z = side / n, 1.96
        middle = (p + z * z / (2 * n)) / (1 + z * z / n)
        half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
        return {"rows": n, "share": round(p, 4), "low": round(max(0.0, middle - half), 4),
                "high": round(min(1.0, middle + half), 4)}

    def file(self, both: int, side: int) -> dict:
        """Intention: this turn's share and the pool's after this turn; the pool is written in the turn's commit."""
        self.turns, self.both, self.side = self.turns + 1, self.both + both, self.side + side
        self.con.execute(f"INSERT OR REPLACE INTO {self.TABLE} VALUES (1, ?, ?, ?)",
                         (self.turns, self.both, self.side))
        # Intention (BUILD_LOG 3032, Muse 3899): this turn carries its both/old_only counts too, so both lines have
        # the same fields and the share can be checked from the face alone.
        return {"count_only": True, "this_turn": dict(self.share(both, side), both=both, **{self.SIDE: side}),
                "pooled": dict(self.share(self.both, self.side), turns=self.turns, both=self.both,
                               **{self.SIDE: self.side})}


class NewOnlyShare(OldOnlyShare):
    """The mirror share new_only / (both + new_only), this turn's and pooled, each with its Wilson range.

    Intention (BUILD_LOG 3034, Muse 3901, its own view): the old-only share says how much a hold would wrongly keep
    IN; this says how much of what the new fit calls near the old strength kept OUT, the rows a hold would wrongly
    keep out. Filed as its own line beside the first, never averaged with it, so which way the two fits differ
    shows. Inside it `rows` is both + new_only. Count only, no floor: nothing passes or fails on it.
    """

    TABLE = "meaning_new_only_pool"
    SIDE = "new_only"


def _standing_members(con, before: dict) -> dict:
    """Intention: {web: {subject: strength}} for the meaning webs as they stand, read once."""
    out: dict = {wid: {} for wid in before}
    if not before:
        return out
    shared = SharedStrengths()
    for web, subject, strength in con.execute(
            "SELECT m.web, m.subject, m.strength FROM member m JOIN web w ON w.id = m.web WHERE w.kind = ?",
            (MEANING,)):
        out.setdefault(web, {})[sys.intern(subject)] = shared.one(strength)
    return out


class SharedStrengths:
    """Intention (BUILD_LOG 3061): one float object for each distinct strength, so millions of member rows that hold
    the same few fits (1.0, 2/3, ...) share it instead of each row keeping its own 24-byte float. Same values, same
    answers; only less memory - read_standing grew the runner 7.9 -> 18.9 GB on 2026-12-18 (meaning_step_now.json)."""

    def __init__(self) -> None:
        """Intention: no strength seen yet."""
        self._seen: dict = {}

    def one(self, strength) -> float:
        """Intention: the float for this strength - the same object every time the same value comes."""
        value = float(strength)
        return self._seen.setdefault(value, value)


def _standing_and_before(con) -> tuple:
    """Intention (BUILD_LOG 2949): ({web: its members}, {web: {subject: strength}}) for the meaning webs as
    they stand, from ONE read of their rows. The webs come in the order order.members_of gives, with the same
    members; the strengths are what _standing_members gives.
    Intention (BUILD_LOG 3064): each web's members in `before` are a VIEW of the keys of its row in `standing`,
    not a second set of the same names - the runner held both copies through the whole meaning part (30.9 GB at
    write_rows, 2026-12-18; sets were 6.2 GB of its Python objects). A view counts, compares and is met like a
    set; nothing that reads `before` reads the order its members come in (only how many, and which)."""
    standing: dict = {}
    one = sys.intern
    shared = SharedStrengths()
    for web, subject, strength in con.execute(
            "SELECT m.web, m.subject, m.strength FROM member m JOIN web w ON w.id = m.web WHERE w.kind = ?",
            (MEANING,)):
        standing.setdefault(web, {})[one(subject)] = shared.one(strength)
    before = {web: members.keys() for web, members in standing.items()}
    return before, standing

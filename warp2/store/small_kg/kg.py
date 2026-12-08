# WARP3/warp2/store/small_kg/kg.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/kg.py
#  Used by   : warp2/store/store.py (every question the store answers - through
#              shared_kg / let_go), warp2/store/small_kg/select.py.
#  Uses      : warp2/store/small_kg/{layout,names,rows,sorted_pages,edge,
#              replay,codes}.py, warp2/store/schema.py
#              (fact_key); numpy.
#  Description:
#    THE STORE'S QUESTIONS, ANSWERED FROM THE DEHYDRATED TAG KG. What is true
#    now (by subject, relation, object, attr, value), what derives what, how
#    connected each thing is, which things carry an attribute, what was true at
#    a moment, everything ever said of a thing, a walk outward along the
#    relations, a search of the words, whether a key stands and what it said,
#    how often a fact was said again. Each question finds the facts it needs by
#    the ways the build wrote (each tag knows the facts it is part of), unfolds
#    only the pages those facts are on, and turns codes into text only for what
#    it hands back - in the shape the store's old view handed back, so every
#    caller reads it as before. The part of the record not folded in yet is the
#    edge (edge.py), asked the same way. Every Store on the same folder in one
#    process asks the same open KG (shared_kg), so a store opened again costs
#    nothing: its pages stay unfolded and its edge is only caught up.
#  User intention (Andrew, 2026-11-15 13:19): "The warp should be running on
#    the compressed KG, the one we've already made." (13:59): "The KG should be
#    the dehydrated tag one."
# ============================================================================
"""The store's questions answered from the record's book and the small KG's pages, unfolded as needed."""
from __future__ import annotations

import threading
from itertools import islice
from pathlib import Path

import numpy as np

from warp2.store.small_kg.edge import Edge
from warp2.store.small_kg.layout import build_folder, current_build, read_layout, record_home
from warp2.store.small_kg.names import Names
from warp2.store.small_kg.rows import Rows
from warp2.store.small_kg.sorted_pages import SortedPages

# Intention: the parts of a fact as the store hands it back, in the old view's order.
VIEW = ("id", "key", "subject", "relation", "object", "attr", "value", "evidence", "confidence", "valid_from",
        "valid_to", "reason", "recorded_at", "seq", "run", "stamp", "proof")
_TEXTS = ("subject", "relation", "object", "attr", "value", "evidence", "valid_from", "run", "stamp", "confidence",
          "proof", "key")
_NUMBERS = ("confidence", "proof")
_OPTIONAL = ("object", "attr", "value", "evidence", "run", "stamp", "valid_from")


# Intention: the KG open in this process for each store folder, and the lock taking one or letting it go.
_SHARED: dict = {}
_SHARED_LOCK = threading.Lock()


def shared_kg(store_dir, lane, evidence) -> "SmallKG":
    """Intention: the KG of the store in `store_dir` as this process holds it - opened by the first Store on that
    folder, asked by every Store on it after (turned to a newer build first, when one was put in use), until the
    last lets it go."""
    held = str(Path(store_dir).resolve())
    with _SHARED_LOCK:
        kg = _SHARED.get(held)
        if kg is None or kg.closed:
            kg = SmallKG(store_dir, lane, evidence)
            _SHARED[held] = kg
        else:
            kg.renew_if_rebuilt()
        kg.users += 1
        return kg


def let_go(kg: "SmallKG") -> None:
    """Intention: one Store done with the KG; closed when no Store holds it."""
    with _SHARED_LOCK:
        kg.users -= 1
        if kg.users > 0:
            return
        for held, open_kg in list(_SHARED.items()):
            if open_kg is kg:
                del _SHARED[held]
        kg.close()


def _query_groups(text) -> list:
    """Intention: a search question as groups of words - groups joined by OR, the words of a group all wanted (AND
    and NOT read as joining words, as the old search's own syntax words; no word, no group)."""
    from warp2.store.small_kg.names import words_of
    groups = []
    for part in str(text or "").split(" OR "):
        words = sorted(words_of(" ".join(w for w in part.split() if w not in ("AND", "NOT"))))
        if words:
            groups.append(words)
    return groups


class SmallKG:
    """Intention: the KG as the record holds it small, with the edge after its fold point."""

    def __init__(self, store_dir, lane, evidence) -> None:
        """Intention: the small KG of the store in `store_dir` (folded part from its build, if built) and the lane's
        edge after it."""
        self.store_dir = Path(store_dir)
        self._lock = threading.RLock()
        self.closed = False
        self.users = 0
        self._open_build(lane, evidence)

    def _open_build(self, lane, evidence) -> None:
        """Intention: the build in use opened (its pages, its endings), and the lane after it read."""
        store_dir = self.store_dir
        from warp2.store.small_kg.layout import CURRENT, folder
        try:
            self._pointer_at = (folder(store_dir) / CURRENT).stat().st_mtime_ns
        except OSError:  # fault: ok no build yet
            self._pointer_at = 0
        self.build = current_build(store_dir)
        self.layout = read_layout(store_dir, self.build)
        self.home, self.folder = record_home(store_dir), build_folder(store_dir, self.build)
        self.folded_facts = int(self.layout.get("facts") or 0)
        if self.layout:
            self.names = Names(self.home, self.folder)
            self.rows = Rows(self.folder, self.layout)
            self.ways = {name: SortedPages(self.folder / f"{name}.pack", said)
                         for name, said in (self.layout.get("ways") or {}).items()}
            self.keys = SortedPages(self.folder / "key.pack", self.layout.get("keys") or {})
            self.endings = SortedPages(self.folder / "endings.pack", self.layout.get("endings") or {})
            self.repeat_pages = SortedPages(self.folder / "repeats.pack", self.layout.get("repeats") or {})
            self.ended = np.zeros(self.folded_facts + 1, dtype=bool)
            for (ended,) in self.endings.all_of((0,)):
                self.ended[ended] = True
        else:
            self.names = self.rows = self.keys = self.endings = self.repeat_pages = None
            self.ways = {}
            self.ended = np.zeros(1, dtype=bool)
        self.edge = Edge(self, lane, evidence, int(self.layout.get("last_seq", -1)))
        self.edge.catch_up()

    def catch_up(self) -> int:
        """Intention: the KG brought up to the record - a newer build opened when one was put in use, then whatever
        the lane holds after what was read; how many entries were read."""
        self.renew_if_rebuilt()
        return self.edge.catch_up()

    def renew_if_rebuilt(self) -> bool:
        """Intention: when a newer build has been put in use, it is opened and the lane after it read - the repeats
        not yet told to the lane carried over; whether it was. Only the pointer's time is looked at each time."""
        from warp2.store.small_kg.layout import CURRENT, folder
        try:
            stamp = (folder(self.store_dir) / CURRENT).stat().st_mtime_ns
        except OSError:  # fault: ok no build yet: nothing to renew
            stamp = 0
        if stamp == getattr(self, "_pointer_at", None):
            return False
        self._pointer_at = stamp
        if current_build(self.store_dir) == self.build:
            return False
        self.reopen()
        return True

    def reopen(self) -> None:
        """Intention: the build in use opened again and the lane after it read anew (every Store asking this KG sees
        it), the repeats not yet told to the lane carried over."""
        with self._lock:
            unsealed = {key: held for key, held in self.edge.repeats.items() if held[3] > 0}
            lane, evidence = self.edge.lane, self.edge.evidence
            self.close()
            self._open_build(lane, evidence)
            self.closed = False
            for key, held in unsealed.items():
                mine = self.edge.repeats.setdefault(key, [0, None, None, 0])
                mine[3] += held[3]
                mine[1] = mine[1] if mine[1] is not None else held[1]
                mine[2] = held[2] if held[2] is not None else mine[2]

    # -- codes and rows -------------------------------------------------------

    def code(self, text):
        """Intention: the code a part with this text has among the folded facts; None when none can hold it."""
        if self.names is None:
            return None
        return self.names.code(text)

    def _live(self, facts: np.ndarray) -> np.ndarray:
        """Intention: which of these folded facts still stand (not ended when folded, not ended since)."""
        facts = np.asarray(facts, dtype=np.int64)
        alive = ~self.ended[facts]
        if self.edge.ended_folded and len(facts):
            alive &= ~self._ended_since_fold()[facts]
        return alive

    def _ended_since_fold(self) -> np.ndarray:
        """Intention: one mark per folded fact for those the edge ended after the fold, kept by marking only the
        ones ended since last asked - the edge only adds to ended_folded, in order - so a walk that asks for every
        step does not build and sort the whole set again each time (it ran out of memory doing that, 2026-11-22)."""
        with self._lock:
            held = getattr(self, "_ended_marks", None)
            if held is None or held[0] is not self.edge or len(held[1]) != len(self.ended):
                held = [self.edge, np.zeros(len(self.ended), dtype=bool), 0]
                self._ended_marks = held
            edge, marks, done = held
            if done < len(edge.ended_folded):
                with edge._lock:
                    new = list(islice(edge.ended_folded, done, None))
                held[2] = done + len(new)
                new = np.asarray(new, dtype=np.int64)
                marks[new[(new >= 0) & (new < len(marks))]] = True
            return marks

    def _ends_of(self, facts: np.ndarray) -> dict:
        """Intention: for the ended ones among these folded facts, (valid_to, reason) as text."""
        out = {}
        facts = np.asarray(facts, dtype=np.int64)
        ended = facts[self.ended[facts]] if len(facts) else facts
        if len(ended):
            found, to, why = self.endings.find_each(ended.tolist(), columns=(0, 1, 2))
            to_text, why_text = self.names.of_codes(to), self.names.of_codes(why)
            for fact, a, b in zip(found.tolist(), to_text, why_text):
                out[fact] = (a, b)
        for fact in facts.tolist():
            if fact in self.edge.ended_folded:
                out[fact] = self.edge.ended_folded[fact]
        return out

    def folded_rows(self, facts, parts: dict | None = None) -> list:
        """Intention: folded facts as the rows the store's old view handed back, in the order given - their parts read
        from the fact pages, or given (read already from the subject way, which carries every part)."""
        from warp2.store.schema import fact_key
        facts = np.asarray(facts, dtype=np.int64)
        if not len(facts):
            return []
        if parts is None or any(name not in parts for name in self.rows.columns):
            parts = self.rows.parts(facts, self.rows.columns)
        texts = {name: self.names.of_codes(parts[name]) for name in _TEXTS}
        recorded = self.names.of_codes(parts["ts"])
        ends = self._ends_of(facts)
        out = []
        for at, fact in enumerate(facts.tolist()):
            raw = {name: texts[name][at] for name in _TEXTS}
            key = raw["key"] or fact_key(raw["subject"], raw["relation"], raw["object"], raw["attr"], raw["value"])
            row = {"id": fact, "key": key, "subject": raw["subject"], "relation": raw["relation"]}
            for name in _OPTIONAL:
                row[name] = raw[name] if raw[name] not in (None, "") else None
            for name in _NUMBERS:
                row[name] = _number(raw[name])
            row["valid_to"], row["reason"] = ends.get(fact, (None, None))
            row["recorded_at"], row["seq"] = recorded[at], int(parts["seq"][at])
            out.append({name: row.get(name) for name in VIEW})
        return out

    def rows_of(self, numbers) -> list:
        """Intention: facts by number, folded or on the edge, as rows - in order of number."""
        numbers = sorted({int(n) for n in numbers})
        folded = [n for n in numbers if n <= self.folded_facts]
        rows = self.folded_rows(folded) if folded else []
        rows += [dict(self.edge.rows[n]) for n in numbers if n > self.folded_facts and n in self.edge.rows]
        return rows

    # -- finding facts by their parts -------------------------------------------

    def _by_way(self, way: str, text, live: bool, carry: int | None = None) -> tuple:
        """Intention: (folded facts whose `way` part is `text`, and the parts carried beside them) - live ones only
        when asked; only the first `carry` carried parts when a question needs no more (each is a column unfolded)."""
        from warp2.store.small_kg.fact_pages import WAYS
        code = self.code(text)
        pages = self.ways.get(way)
        many = len(WAYS[way][1]) if carry is None else min(int(carry), len(WAYS[way][1]))
        if code is None or pages is None:
            empty = np.zeros(0, dtype=np.int64)
            return empty, [empty for _ in range(many)]
        found = pages.find(code, columns=tuple(range(1, 2 + many)))
        facts, carried = found[0], found[1:]
        if live and len(facts):
            alive = self._live(facts)
            facts, carried = facts[alive], [column[alive] for column in carried]
        return facts, carried

    def begins(self, prefixes) -> np.ndarray:
        """Intention: the codes of every name that begins with one of these texts (book signatures and extra names),
        sorted - empty when none is given."""
        if self.names is None or not prefixes:
            return np.zeros(0, dtype=np.int64)
        codes = []
        for prefix in prefixes:
            codes += [(number << 2) | 2 for number in self.names.beginning(prefix)]
            codes += self.names.extras_beginning(prefix)
        return np.unique(np.asarray(codes, dtype=np.int64))

    def with_codes(self, part: str, codes) -> np.ndarray:
        """Intention: every folded fact (ended or not) whose `part` is one of these codes, by number, sorted."""
        pages = self.ways.get(part)
        codes = [int(c) for c in codes if c is not None]
        if pages is None or not codes:
            return np.zeros(0, dtype=np.int64)
        found = pages.find(codes[0], columns=(1,))[0] if len(codes) == 1 else pages.find_each(codes, columns=(1,))[0]
        return np.unique(found)

    def _subject_parts(self, subject, live: bool) -> tuple:
        """Intention: a thing's folded facts (in order) and every part of each, read from the subject way alone."""
        from warp2.store.small_kg.fact_pages import WAYS
        facts, carried = self._by_way("subject", subject, live)
        order = np.argsort(facts, kind="stable")
        parts = {name: column[order] for name, column in zip(WAYS["subject"][1], carried)}
        parts["subject"] = np.full(len(facts), self.code(subject) or 0, dtype=np.int64)
        return facts[order], parts

    def folded_standing(self, keys) -> dict:
        """Intention: for each key, the folded fact with it that stands at the fold point, when there is one - found
        by the key's two halves, the identity the replay went by. A question of the build alone (what the edge did
        since is the edge's to apply), so its answers can be noted beside the build and asked once."""
        from warp2.store.small_kg.replay import key_halves
        halves = {str(k): key_halves(str(k)) for k in keys if k}
        if not halves or self.keys is None or self.keys.pack is None:
            return {}
        first, second, facts = self.keys.find_each({h[0] for h in halves.values()}, columns=(0, 1, 2))
        alive = ~self.ended[facts] if len(facts) else facts.astype(bool)
        standing = {(a, b): fact for a, b, fact in zip(first[alive].tolist(), second[alive].tolist(),
                                                        facts[alive].tolist())}
        return {key: standing[pair] for key, pair in halves.items() if pair in standing}

    def folded_live(self, keys) -> dict:
        """Intention: for each key, the folded fact with it that stands now - standing at the fold point and not
        ended on the edge since."""
        found = self.folded_standing(keys)
        return {key: fact for key, fact in found.items() if fact not in self.edge.ended_folded}

    def _edge_rows(self, wanted: dict, live: bool) -> list:
        """Intention: the edge's facts whose parts are the wanted ones (live only when asked), in order."""
        edge = self.edge
        named = [name for name in ("subject", "attr", "object", "relation") if wanted.get(name) is not None]
        numbers = edge.found_by(named[0], wanted[named[0]]) if named else list(edge.rows)
        out = []
        for number in numbers:
            row = edge.rows[number]
            if live and not edge.live(number):
                continue
            if all(wanted.get(name) is None or _same(row.get(name), wanted[name])
                   for name in ("subject", "relation", "object", "attr", "value")):
                out.append(row)
        return out

    def _reach(self, way: str, text) -> int:
        """Intention: how many pages of a way hold facts with this part - how much reading by that way would take."""
        code = self.code(text)
        pages = self.ways.get(way)
        if code is None or pages is None:
            return 0
        return len(pages.pages_holding(code))

    def _folded_facts(self, wanted: dict, live: bool, way: str = "") -> np.ndarray:
        """Intention: the folded facts whose parts are the wanted ones (live only when asked), by number - read by
        `way` when one is named, else by the first wanted part in the usual order."""
        if self.names is None:
            return np.zeros(0, dtype=np.int64)
        codes = {}
        for name, text in wanted.items():
            if text is not None:
                codes[name] = self.code(text)
                if codes[name] is None:
                    return np.zeros(0, dtype=np.int64)
        from warp2.store.small_kg.fact_pages import WAYS
        way = way or next((name for name in ("subject", "attr", "object", "value", "relation") if name in codes), "")
        if way:
            # Intention: only the carried parts the wanted ones are checked against are unfolded.
            needed = max((WAYS[way][1].index(name) + 1 for name in codes if name in WAYS[way][1]), default=0)
            facts, carried = self._by_way(way, wanted[way], live, carry=needed)
            checks = dict(zip(WAYS[way][1], carried))
        else:
            facts = np.arange(1, self.folded_facts + 1, dtype=np.int64)
            if live:
                facts = facts[self._live(facts)]
            checks = {}
        keep = np.ones(len(facts), dtype=bool)
        for name, code in codes.items():
            if name in checks:
                keep &= checks[name] == code
        facts = facts[keep]
        rest = [name for name in codes if name != way and name not in checks]
        if rest and len(facts):
            parts = self.rows.parts(facts, rest)
            keep = np.ones(len(facts), dtype=bool)
            for name in rest:
                keep &= parts[name] == codes[name]
            facts = facts[keep]
        return np.sort(facts)

    # -- the store's questions -----------------------------------------------

    def current(self, subject=None, relation=None, obj=None, attr=None, limit=None, value=None) -> list:
        """Intention: what is true now, narrowed by any parts given; for an attribute, only the last statement of it
        per subject (as the old view answered)."""
        with self._lock:
            self.catch_up()
            wanted = {"subject": subject, "relation": relation, "object": obj, "attr": attr,
                      "value": None if value is None else str(value)}
            if (subject is not None and obj is not None and attr is None and self.names is not None
                    and self._reach("object", obj) < self._reach("subject", subject)):
                # Intention (2026-11-22, measured: noting the webs and taking in the old ones read every fact a web's
                # tag stands under for each member asked of it - a web's tag has one for every member): a question
                # that names both ends is read from the end with fewer facts. The facts found are the same.
                folded, parts = self._folded_facts(wanted, live=True, way="object"), None
            elif subject is not None and self.names is not None:
                facts, every = self._subject_parts(subject, live=True)
                keep = np.ones(len(facts), dtype=bool)
                for name in ("relation", "object", "attr", "value"):
                    if wanted[name] is not None:
                        code = self.code(wanted[name])
                        keep &= every[name] == (code if code is not None else -1)
                folded, parts = facts[keep], {name: column[keep] for name, column in every.items()}
            else:
                folded, parts = self._folded_facts(wanted, live=True), None
            edge = self._edge_rows(wanted, live=True)
            if attr is not None and subject is not None and self.names is not None:
                kept, edge = self._last_said_of(subject, facts, every["attr"], folded, edge, attr)
            elif attr is not None:
                kept, edge = self._last_said(folded, edge, attr)
            if attr is not None:
                if parts is not None:
                    mine = np.isin(folded, kept)
                    parts = {name: column[mine] for name, column in parts.items()}
                folded = kept
            if limit:
                if parts is not None:
                    parts = {name: column[:int(limit)] for name, column in parts.items()}
                folded = folded[:int(limit)]
                edge = edge[:max(0, int(limit) - len(folded))]
            return self.folded_rows(folded, parts) + [dict(row) for row in edge]

    def _last_said_of(self, subject, facts: np.ndarray, attrs: np.ndarray, folded: np.ndarray, edge: list,
                      attr) -> tuple:
        """Intention: `_last_said` for one thing, from its own standing facts (`facts`, their `attrs`) - its newest
        statement of the attribute, on the edge when it said it there (every edge fact is newer than every folded
        one), else among the folded."""
        newest_edge = max((number for number in self.edge.found_by("subject", subject)
                           if self.edge.rows[number]["attr"] == attr and self.edge.live(number)), default=0)
        if newest_edge:
            return folded[:0], [row for row in edge if row["id"] == newest_edge]
        code = self.code(attr)
        same = facts[attrs == code] if code is not None else facts[:0]
        return (folded[folded == same.max()] if len(same) else folded[:0]), []

    def _last_said(self, folded: np.ndarray, edge: list, attr) -> tuple:
        """Intention: only the facts with no newer standing fact of the same subject and attribute."""
        subjects = set(row["subject"] for row in edge)
        if len(folded):
            subject_codes = self.rows.parts(folded, ["subject"])["subject"]
            subjects |= set(self.names.of_codes(np.unique(subject_codes)))
        else:
            subject_codes = np.zeros(0, dtype=np.int64)
        newest: dict = {}
        attr_code = self.code(attr)
        if attr_code is not None and len(folded):
            pages = self.ways["subject"]
            codes = np.unique(subject_codes)
            found = pages.find_each(codes.tolist(), columns=(0, 1, 4))
            standing = found[1][self._live(found[1])] if len(found[1]) else found[1]
            alive = np.isin(found[1], standing)
            mask = (found[2] == attr_code) & alive
            for subject, fact in zip(found[0][mask].tolist(), found[1][mask].tolist()):
                if fact > newest.get(("c", subject), 0):
                    newest[("c", subject)] = fact
        for number in self.edge.found_by("attr", attr):
            row = self.edge.rows[number]
            if row["subject"] in subjects and self.edge.live(number):
                newest[("t", row["subject"])] = max(newest.get(("t", row["subject"]), 0), number)
        edge_newest = {key[1]: number for key, number in newest.items() if key[0] == "t"}
        keep = []
        for fact, code in zip(folded.tolist(), subject_codes.tolist()):
            if newest.get(("c", code), 0) > fact:
                continue
            if edge_newest and self.names.of_code(code) in edge_newest:
                continue
            keep.append(fact)
        edge = [row for row in edge if edge_newest.get(row["subject"], 0) <= row["id"]]
        return np.asarray(keep, dtype=np.int64), edge

    def pairs(self, relation) -> list:
        """Intention: every standing (subject, object) of one relation."""
        with self._lock:
            self.catch_up()
            out = []
            if self.names is not None:
                facts, (subject, obj) = self._by_way("relation", relation, live=True)
                has = obj != 0
                out = list(zip(self.names.of_codes(subject[has]), self.names.of_codes(obj[has])))
            out += [(row["subject"], row["object"]) for row in self._edge_rows({"relation": relation}, True)
                    if row.get("object") is not None]
            return out

    def degrees(self, relations, prefix: str) -> dict:
        """Intention: how many standing relations of these kinds touch each thing whose name begins with `prefix`."""
        with self._lock:
            self.catch_up()
            counts: dict = {}
            if self.names is not None:
                begins = np.asarray([(n << 2) | 2 for n in self.names.beginning(prefix)]
                                    + self.names.extras_beginning(prefix), dtype=np.int64)
                ends = []
                for relation in relations:
                    _facts, (subject, obj) = self._by_way("relation", relation, live=True)
                    has = obj != 0
                    ends += [subject[has], obj[has]]
                if ends and len(begins):
                    every = np.concatenate(ends)
                    every = every[np.isin(every, begins)]
                    values, many = np.unique(every, return_counts=True)
                    for text, count in zip(self.names.of_codes(values), many.tolist()):
                        counts[text] = counts.get(text, 0) + int(count)
            for relation in relations:
                for row in self._edge_rows({"relation": relation}, True):
                    if row.get("object") is None:
                        continue
                    for end in (row["subject"], row["object"]):
                        if str(end).startswith(prefix):
                            counts[end] = counts.get(end, 0) + 1
            return counts

    def attributed_like(self, prefix: str) -> list:
        """Intention: every standing (subject, attr) whose attribute begins with `prefix`."""
        with self._lock:
            self.catch_up()
            out = []
            pages = self.ways.get("attr")
            if self.names is not None and pages is not None:
                codes = [(n << 2) | 2 for n in self.names.beginning(prefix)] + self.names.extras_beginning(prefix)
                attr, facts, subject = pages.find_each(codes, columns=(0, 1, 3))
                alive = self._live(facts)
                order = np.argsort(facts[alive], kind="stable")
                out = list(zip(self.names.of_codes(subject[alive][order]), self.names.of_codes(attr[alive][order])))
            out += [(row["subject"], row["attr"]) for row in self.edge.rows.values()
                    if row.get("attr") is not None and str(row["attr"]).startswith(prefix)
                    and self.edge.live(row["id"])]
            return out

    def attributed(self, attr: str) -> list:
        """Intention: every standing (subject, value) carrying one attribute.

        Intention (BUILD_LOG 2788, measured 2026-12-08: derive_work's research_lift - one attributed("state") - took
        15-40 s a pass while its own kg_catch_up read 0 entries in 0.0 s): the read's own parts are timed and kept as
        `last_read` (waiting for the lock, catching up, finding the facts in the pages, turning codes into names, the
        edge), so a receipt can say which part the time goes to. Measuring only: the answer is the same."""
        clock = _PartClock(attr)
        with self._lock:
            clock.part("lock_wait")
            self.catch_up()
            clock.part("catch_up")
            out = []
            if self.names is not None:
                facts, (value, subject) = self._by_way("attr", attr, live=True)
                clock.part("pages")
                order = np.argsort(facts, kind="stable")
                before = _unfold_tally(self.names)
                subjects = self.names.of_codes(subject[order])
                different = getattr(self.names, "last_different", 0)
                values = self.names.of_codes(value[order])
                different += getattr(self.names, "last_different", 0)
                out = list(zip(subjects, [_optional(v) for v in values]))
                clock.part("names")
                clock.note("names_split", {"different_codes": different,
                                           **_unfold_since(before, _unfold_tally(self.names))})
            out += [(row["subject"], row["value"]) for row in self._edge_rows({"attr": attr}, True)]
            clock.part("edge")
            self.last_read = clock.said(len(out))
            return out

    def history(self, subject: str) -> list:
        """Intention: every fact ever held about one subject, ended ones too, in the order they were made."""
        with self._lock:
            self.catch_up()
            rows = []
            if self.names is not None:
                facts, parts = self._subject_parts(subject, live=False)
                rows = self.folded_rows(facts, parts)
            return rows + [dict(r) for r in self._edge_rows({"subject": subject}, False)]

    def as_of(self, when: str, subject: str | None = None) -> list:
        """Intention: what was true at a moment - believed from before it, not yet ended at it."""
        rows = self.history(subject) if subject is not None else self.everything()
        return [row for row in rows if str(row.get("valid_from") or "") <= when
                and (row.get("valid_to") is None or str(row["valid_to"]) > when)]

    def everything(self) -> list:
        """Intention: every fact ever made, in order (a question about the whole KG; slow by its nature)."""
        with self._lock:
            self.catch_up()
            out = []
            for first in range(1, self.folded_facts + 1, self.rows.page_size if self.rows else 1):
                out += self.folded_rows(np.arange(first, min(self.folded_facts, first + self.rows.page_size - 1) + 1))
            return out + [dict(row) for row in self.edge.rows.values()]

    def related(self, subject: str, relations: tuple = (), depth: int = 1, backward: bool = False) -> list:
        """Intention: the standing facts reached walking outward (or inward) from one subject, `depth` steps."""
        from warp2.store import schema
        vocabulary = {r for r in relations if r in schema.RELATIONS}
        near, far = ("object", "subject") if backward else ("subject", "object")
        with self._lock:
            self.catch_up()
            reached, seen, ring = set(), {subject}, [subject]
            for _step in range(max(1, int(depth))):
                following = []
                for node in ring:
                    for number, other in self._steps(node, near, far, vocabulary):
                        reached.add(number)
                        if other not in seen:
                            seen.add(other)
                            following.append(other)
                ring = following
                if not ring:
                    break
            return self.rows_of(reached)

    def ends(self, node: str, relations: tuple = ()) -> list:
        """Intention (2026-11-22): the things at the far end of `node`'s standing facts of these relations - names only,
        no rows built - so a walk that only needs where it reaches (overgraph.things_of with `most`) can stop early."""
        from warp2.store import schema
        vocabulary = {r for r in relations if r in schema.RELATIONS}
        with self._lock:
            self.catch_up()
            return [other for _number, other in self._steps(node, "subject", "object", vocabulary)]

    def _steps(self, node: str, near: str, far: str, vocabulary: set) -> list:
        """Intention: (fact number, the thing at its other end) for each standing fact with `node` at its near end."""
        out = []
        if self.names is not None:
            facts, carried = self._by_way(near, node, live=True, carry=2)
            if near == "subject":
                relation, other = carried[0], carried[1]
            else:
                other, relation = carried[0], carried[1]
            keep = other != 0
            if vocabulary:
                codes = [self.code(r) for r in vocabulary]
                keep &= np.isin(relation, [c for c in codes if c is not None])
            out += list(zip(facts[keep].tolist(), self.names.of_codes(other[keep])))
        for row in self._edge_rows({near: node}, True):
            if row.get(far) is not None and (not vocabulary or row["relation"] in vocabulary):
                out.append((row["id"], row[far]))
        return out

    def search(self, text: str, limit: int = 50) -> list:
        """Standing facts whose subject, attr or value hold the words asked for, at most `limit`.

        Intention: as the old full-text search took a question - whole words, any case; words side by side must
        all be held, groups joined by OR are any of them - the facts holding most of the words first, then in
        order. Each word finds the names it is in (the word pages), and each name the facts it is part of.
        """
        groups = _query_groups(text)
        if not groups:
            return []
        with self._lock:
            self.catch_up()
            held = {word: self._holding_word(word) for word in {w for group in groups for w in group}}
            chosen = set()
            for group in groups:
                chosen |= set.intersection(*(held[word] for word in group))
            score = {fact: sum(fact in facts for facts in held.values()) for fact in chosen}
            best = sorted(chosen, key=lambda fact: (-score[fact], fact))[:max(0, int(limit))]
            rows = {row["id"]: row for row in self.rows_of(best)}
            return [rows[fact] for fact in best if fact in rows]

    def _holding_word(self, word: str) -> set:
        """Intention: the numbers of the standing facts whose subject, attr or value hold `word` - folded and edge."""
        found = set()
        if self.names is not None:
            codes = self.names.with_word(word)
            for way in ("subject", "attr", "value"):
                pages = self.ways.get(way)
                if pages is not None and codes:
                    (facts,) = pages.find_each(codes, columns=(1,))
                    found.update(facts[self._live(facts)].tolist())
        found.update(number for number in self.edge.holding_word(word) if self.edge.live(number))
        return found

    def stood(self, key: str):
        """Intention: the newest fact with this key, ended or not - what it said; None when there is none."""
        with self._lock:
            self.catch_up()
            numbers = self.edge.by_key.get(str(key))
            if numbers:
                return dict(self.edge.rows[numbers[-1]])
            folded = self._folded_with_key(str(key))
            return self.folded_rows([folded[-1]])[0] if folded else None

    def _folded_with_key(self, key: str) -> list:
        """Intention: the folded facts with this key, in order - found by its two halves."""
        from warp2.store.small_kg.replay import key_halves
        if self.keys is None or self.keys.pack is None:
            return []
        half, other = key_halves(key)
        _first, second, facts = self.keys.find(half, columns=(0, 1, 2))
        return sorted(facts[second == other].tolist())

    def has_key(self, key: str, live: bool = False) -> bool:
        """Intention: whether a fact with this key is held - only a standing one, when asked."""
        with self._lock:
            self.catch_up()
            key = str(key)
            if key in self.edge.live_key:
                return True
            if not live and key in self.edge.by_key:
                return True
            if live:
                return key in self.folded_live({key})
            return bool(self._folded_with_key(key))

    def live_keys(self, keys) -> set:
        """Intention (BUILD_LOG 2227, measured: assemble_webs' catch-up spent 2,238 s of 3,972 s on 6,423 edge
        checks, about 0.35 s each, every one unfolding the key pages again): which of these keys a standing fact
        has - the same answer as has_key(key, live=True) for each, asked once, so each page is unfolded once."""
        with self._lock:
            self.catch_up()
            asked = {str(k) for k in keys if k}
            found = {k for k in asked if k in self.edge.live_key}
            rest = asked - found
            if rest:
                found.update(self.folded_live(rest))
            return found

    def repeats_of(self, key: str):
        """Intention: how often a fact was said again, and when - None when never."""
        from warp2.store.small_kg.replay import key_halves
        with self._lock:
            self.catch_up()
            count, first, last = 0, None, None
            if self.repeat_pages is not None and self.repeat_pages.pack is not None:
                half, other = key_halves(str(key))
                _a, b, many, start, end = self.repeat_pages.find(half, columns=(0, 1, 2, 3, 4))
                for second, n, s, e in zip(b.tolist(), many.tolist(), start.tolist(), end.tolist()):
                    if second == other:
                        count += n
                        first = _sooner(first, self.names.of_code(s))
                        last = _later(last, self.names.of_code(e))
            held = self.edge.repeats.get(str(key))
            if held:
                count += held[0] + held[3]
                first, last = _sooner(first, held[1]), _later(last, held[2])
            return None if count <= 0 else {"count": count, "first": first, "last": last}

    def close(self) -> None:
        """Intention: every pack file of the small KG let go."""
        packs = [pages.pack for pages in list(self.ways.values()) + [self.keys, self.endings, self.repeat_pages]
                 if pages is not None and pages.pack is not None]
        if self.rows is not None and self.rows.pack is not None:
            packs.append(self.rows.pack)
        for pack in packs:
            pack.close()
        self.closed = True

    def weight(self) -> dict:
        """Intention: how many facts the KG holds, and what its files weigh on disk."""
        size = sum(path.stat().st_size for path in self.folder.glob("*")) if self.folder.exists() else 0
        facts = self.folded_facts + len(self.edge.rows)
        return {"facts": facts, "db_bytes": size, "bytes_per_fact": round(size / facts, 1) if facts else 0.0}


def _same(held, wanted) -> bool:
    """Intention: whether a part as held is the wanted text (a number held is compared as its text)."""
    return held is not None and str(held) == str(wanted)


def _number(text):
    """Intention: a detail kept as a number's text, back as the number (None when there is none)."""
    if text in (None, ""):
        return None
    try:
        return int(text)
    except ValueError:  # fault: ok a detail that was never a whole number is handed back as written
        return text



class _PartClock:
    """Intention (BUILD_LOG 2788): the seconds each part of one read took, in the order the parts ran."""

    def __init__(self, asked: str):
        """Intention: start the clock for one read of `asked`; each part is timed from the last mark."""
        import time
        self._now = time.perf_counter
        self.asked = str(asked)
        self.began = self.mark = self._now()
        self.parts: dict = {}

    def part(self, name: str) -> None:
        """Intention: the time since the last part, noted under this part's name."""
        now = self._now()
        self.parts[name] = round(now - self.mark, 3)
        self.mark = now

    def note(self, name: str, value) -> None:
        """Intention (BUILD_LOG 2790): a plain fact about a part (not a time) kept beside the parts."""
        self.parts[name] = value

    def said(self, rows: int) -> dict:
        """Intention: the read's parts, its whole time and how many rows it handed back, as one plain dict."""
        return {"asked": self.asked, "rows": int(rows), "seconds": round(self._now() - self.began, 3),
                **self.parts}


def _unfold_tally(names) -> dict:
    """Intention (BUILD_LOG 2790): the names' unfold tally now (empty when the names keep none)."""
    tally = getattr(getattr(names, "book", None), "tally", None)
    return tally.said() if tally is not None else {}


def _unfold_since(before: dict, after: dict) -> dict:
    """Intention (BUILD_LOG 2790): what was unfolded between two tallies - counts and seconds, part by part."""
    return {key: round(after[key] - before.get(key, 0), 3) for key in after}


def _optional(text):
    """Intention: an empty part handed back as nothing, as the old view did."""
    return None if text in (None, "") else text


def _sooner(a, b):
    """Intention: the earlier of two times written the same way (either may be missing)."""
    return b if a is None or (b is not None and b < a) else a


def _later(a, b):
    """Intention: the later of two times written the same way (either may be missing)."""
    return b if a is None or (b is not None and b > a) else a

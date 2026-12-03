# WARP3/warp2/store/small_kg/select.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/select.py
#  Used by   : warp2/store/store.py (Store.facts, Store.count), and through it
#              every part that asked the old view a question of its own
#              (warp2/ui/snapshot.py, warp2/store/web_*.py, warp2/ask/knowing.py,
#              warp2/train/discovery.py, warp2/train/tag_skill.py, ...).
#  Uses      : warp2/store/small_kg/{kg,codes}.py; numpy.
#  Description:
#    ANY QUESTION OF THE FACTS, IN THE KG'S OWN NUMBERS. A question is a few
#    plain conditions - a part equal to a text, beginning with one, one of a
#    few, not beginning with any of some, a value no longer than so much or
#    holding one of some words,
#    written since a time, after a fact number - with an order (oldest or
#    newest first) and how many are wanted. The facts it could be are found by
#    the most telling condition through the build's ways (each tag knows the
#    facts it is part of); the rest are checked on the codes of only those
#    facts' pages; a beginning is the set of signatures that begin so (the
#    book's text-order pages). A question with no telling condition walks the
#    facts in order, page by page, and stops as soon as it has enough. Only
#    the facts handed back are turned into text. The edge is asked the same
#    conditions on its rows.
#  User intention (Andrew, 2026-11-15 13:56): "Have it as I said. I don't care
#    if you have to shut everything down and rewrite everything." (13:59): "The
#    KG should be the dehydrated tag one."
# ============================================================================
"""A question of the facts by plain conditions, answered on codes, only the answer turned into text."""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np

from warp2.store.small_kg.codes import Codes

# Intention: the conditions a question may give, and the part of a fact each is about.
_EQUAL = {"subject": "subject", "relation": "relation", "object": "object", "attr": "attr", "value": "value"}
_ONE_OF = {"subjects": "subject", "relations": "relation", "attrs": "attr", "objects": "object"}
_BEGINS = {"subject_begins": "subject", "object_begins": "object", "attr_begins": "attr"}
# Intention: how many facts are checked at once when walking in order.
STRETCH = 8192


def _many(given) -> tuple:
    """Intention: one text or several, as a tuple."""
    return (given,) if isinstance(given, str) else tuple(given or ())


def _time_micro(text: str):
    """Intention: a time written any ISO way as microseconds since the record's start (None when it is not one)."""
    try:
        moment = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:  # fault: ok not a time; the condition is checked on the text instead
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    since = moment - datetime(2000, 1, 1, tzinfo=timezone.utc)
    return (since.days * 86400 + since.seconds) * 1_000_000 + since.microseconds


class Question:
    """Intention: one question's conditions, checkable on codes (folded facts) and on text (edge rows)."""

    def __init__(self, kg, where: dict) -> None:
        """Intention: the conditions, with every text and beginning turned into the codes the KG holds."""
        self.kg, self.where = kg, {name: value for name, value in where.items() if value is not None}
        self.live = bool(self.where.pop("live", True))
        self.empty = False
        self.codes: dict = {}
        for name, part in _EQUAL.items():
            if name in self.where:
                code = kg.code(self.where[name])
                if code is None:
                    self.empty = True
                self.codes.setdefault(part, set()).add(code)
        for name, part in _ONE_OF.items():
            if name in self.where:
                found = {kg.code(text) for text in _many(self.where[name])} - {None}
                self.codes[part] = (self.codes[part] & found) if part in self.codes else found
                if not self.codes[part]:
                    self.empty = True
        self.begins = {part: kg.begins(_many(self.where[name])) for name, part in _BEGINS.items() if name in self.where}
        self.not_begins = kg.begins(_many(self.where.get("subject_not_begins")))
        either = self.where.get("subject_or_object_begins")
        self.either = kg.begins(_many(either)) if either is not None else None
        since = self.where.get("since")
        self.since = None if since is None else Codes.time(max(0, _time_micro(since) or 0))
        self.after = int(self.where.get("after_id") or 0)
        self.most = self.where.get("value_most")
        self.has_any = tuple(str(w).lower() for w in _many(self.where.get("value_has_any")))

    # -- on codes (folded facts) ---------------------------------------------

    def parts_needed(self) -> list:
        """Intention: the parts of a fact the conditions read."""
        needed = set(self.codes) | set(self.begins)
        if len(self.not_begins) or self.either is not None:
            needed |= {"subject", "object"}
        if self.since is not None:
            needed.add("ts")
        if self.most is not None or self.has_any:
            needed.add("value")
        return sorted(needed)

    def mask(self, facts: np.ndarray) -> np.ndarray:
        """Intention: which of these folded facts meet every condition."""
        keep = facts > self.after
        if self.live:
            keep &= self.kg._live(facts)
        needed = self.parts_needed()
        if not needed or not keep.any():
            return keep
        parts = self.kg.rows.parts(facts, needed)
        for part, wanted in self.codes.items():
            keep &= np.isin(parts[part], np.asarray(sorted(wanted), dtype=np.int64))
        for part, codes in self.begins.items():
            keep &= np.isin(parts[part], codes)
        if len(self.not_begins):
            keep &= ~np.isin(parts["subject"], self.not_begins)
        if self.either is not None:
            keep &= np.isin(parts["subject"], self.either) | np.isin(parts["object"], self.either)
        if self.since is not None:
            keep &= (parts["ts"] & 1).astype(bool) & (parts["ts"] >= self.since)
        if self.most is not None and keep.any():
            values = self.kg.names.of_codes(parts["value"][keep])
            short = np.asarray([v is None or len(v) <= int(self.most) for v in values], dtype=bool)
            keep[np.nonzero(keep)[0]] = short
        if self.has_any and keep.any():
            values = self.kg.names.of_codes(parts["value"][keep])
            held = np.asarray([v is not None and any(w in v.lower() for w in self.has_any) for v in values], dtype=bool)
            keep[np.nonzero(keep)[0]] = held
        return keep

    def candidates(self, few_wanted: bool = False):
        """Intention: the folded facts the most telling condition allows (sorted), or None when it must walk all.
        A relation alone tells little (millions of facts share one); when only a few are wanted, walking the facts in
        order finds them sooner, so a relation is not used then."""
        kg = self.kg
        for part in ("subject", "attr", "object", "value"):
            if part in self.codes:
                return kg.with_codes(part, self.codes[part])
        for part in ("subject", "attr", "object"):
            if part in self.begins:
                return kg.with_codes(part, self.begins[part])
        if "relation" in self.codes and not few_wanted:
            return kg.with_codes("relation", self.codes["relation"])
        return None

    # -- on text (edge rows) --------------------------------------------------

    def holds(self, row: dict) -> bool:
        """Intention: whether an edge row meets every condition (the same conditions, read on its text)."""
        where = self.where
        if self.live and (row.get("valid_to") is not None or row.get("reason") is not None):
            return False
        if int(row.get("id") or 0) <= self.after:
            return False
        for name, part in _EQUAL.items():
            if name in where and str(row.get(part)) != str(where[name]):
                return False
        for name, part in _ONE_OF.items():
            if name in where and str(row.get(part)) not in {str(v) for v in _many(where[name])}:
                return False
        for name, part in _BEGINS.items():
            if name in where and not str(row.get(part) or "\0").startswith(_many(where[name])):
                return False
        if "subject_not_begins" in where and str(row.get("subject")).startswith(_many(where["subject_not_begins"])):
            return False
        either = where.get("subject_or_object_begins")
        if either is not None and not (str(row.get("subject")).startswith(_many(either))
                                       or str(row.get("object") or "\0").startswith(_many(either))):
            return False
        if "since" in where and str(row.get("recorded_at") or "") < str(where["since"]):
            return False
        if self.has_any and not any(w in str(row.get("value") or "").lower() for w in self.has_any):
            return False
        return not (self.most is not None and row.get("value") is not None and len(str(row["value"])) > int(self.most))


def select(kg, where: dict, newest_first: bool = False, limit: int | None = None) -> list:
    """Intention: the facts meeting `where`, oldest first (or newest first), at most `limit`, as rows."""
    question = Question(kg, where)
    edge = [dict(row) for row in kg.edge.rows.values() if question.holds(row)]
    folded = np.zeros(0, dtype=np.int64)
    if not question.empty and kg.rows is not None:
        folded = _folded(kg, question, newest_first, limit)
    if newest_first:
        edge.reverse()
        rows = edge[:limit] if limit else edge
        room = None if limit is None else max(0, limit - len(rows))
        return rows + kg.folded_rows(folded[:room] if room is not None else folded)
    rows = kg.folded_rows(folded[:limit] if limit else folded)
    return (rows + edge)[:limit] if limit else rows + edge


def _folded(kg, question: Question, newest_first: bool, limit) -> np.ndarray:
    """Intention: the folded facts meeting the question, in the asked order, at most `limit` - checked a stretch at
    a time so a question that wants few stops early."""
    found = question.candidates(few_wanted=bool(limit))
    if found is not None:
        found = found[::-1] if newest_first else found
        stretches = (found[at:at + STRETCH] for at in range(0, len(found), STRETCH))
    else:
        total = kg.folded_facts
        if newest_first:
            stretches = (np.arange(max(1, hi - STRETCH + 1), hi + 1, dtype=np.int64)[::-1]
                         for hi in range(total, question.after, -STRETCH))
        else:
            stretches = (np.arange(lo, min(total, lo + STRETCH - 1) + 1, dtype=np.int64)
                         for lo in range(question.after + 1, total + 1, STRETCH))
    out, held = [], 0
    for stretch in stretches:
        mine = stretch[question.mask(stretch)]
        out.append(mine)
        held += len(mine)
        if limit and held >= limit:
            break
    every = np.concatenate(out) if out else np.zeros(0, dtype=np.int64)
    return every[:limit] if limit else every


def count(kg, where: dict) -> int:
    """Intention: how many facts meet `where` - counted on codes, nothing turned into text."""
    question = Question(kg, where)
    edge = sum(1 for row in kg.edge.rows.values() if question.holds(row))
    if question.empty or kg.rows is None:
        return edge
    return edge + len(_folded(kg, question, False, None))


def subject_counts(kg, prefixes, most: int) -> list:
    """Intention: the things whose name begins with one of `prefixes`, with how many standing facts each has, most
    first (then by name), at most `most` - counted on codes."""
    counted: dict = {}
    pages = kg.ways.get("subject")
    if pages is not None:
        subject, facts = pages.find_each(kg.begins(_many(prefixes)).tolist(), columns=(0, 1))
        codes, many = np.unique(subject[kg._live(facts)], return_counts=True)
        if len(codes):
            top = np.argsort(-many, kind="stable")[:most * 4 + 16]
            for text, n in zip(kg.names.of_codes(codes[top]), many[top].tolist()):
                counted[text] = n
    for row in kg.edge.rows.values():
        if row.get("valid_to") is None and row.get("reason") is None \
                and str(row.get("subject")).startswith(_many(prefixes)):
            counted[row["subject"]] = counted.get(row["subject"], 0) + 1
    return sorted(counted.items(), key=lambda pair: (-pair[1], pair[0]))[:most]


def relation_counts(kg) -> dict:
    """Intention: {relation: standing facts} - counted on the relation way's pages, nothing turned into text but
    the relations."""
    counted: dict = {}
    pages = kg.ways.get("relation")
    if pages is not None:
        totals: dict = {}
        for relation, facts in pages.all_of((0, 1)):
            codes, many = np.unique(relation[kg._live(facts)], return_counts=True)
            for code, n in zip(codes.tolist(), many.tolist()):
                totals[code] = totals.get(code, 0) + n
        for text, n in zip(kg.names.of_codes(list(totals)), totals.values()):
            counted[text] = n
    for row in kg.edge.rows.values():
        if row.get("valid_to") is None and row.get("reason") is None:
            counted[row["relation"]] = counted.get(row["relation"], 0) + 1
    return counted


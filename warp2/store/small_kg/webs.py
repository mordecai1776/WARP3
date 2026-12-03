# WARP3/warp2/store/small_kg/webs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/webs.py
#  Used by   : warp2/store/web_membership.py (how many facts each old web holds,
#              each thing's count per web).
#  Uses      : warp2/store/small_kg/{kg,select,codes}.py; numpy.
#  Description:
#    WHICH WEB EACH FACT IS IN, WORKED OUT ON THE KG'S OWN NUMBERS. The old webs
#    were never lists: a fact's web is given by rules on its subject, relation
#    and attr (PLAIN below, first rule that takes it wins - the rules the old
#    view counted by, moved here from web_membership.RULES). Here the
#    rules are turned once into sets of codes - the names that begin so, the
#    names that are so - and every standing fact's web is found a page at a
#    time on its codes alone; only the things counted are turned into text.
#  User intention (Andrew, 2026-11-14 11:16): the connection web "will be there
#    and working when we get the new kg into the warp". (2026-11-15 13:19): "The
#    connection web should be connected to that."
# ============================================================================
"""The old webs' rules on codes: each standing fact's web, counted a page at a time."""
from __future__ import annotations

import numpy as np

# Intention: each web's rule as plain parts - subjects that are so, subjects that begin so, relations, attrs that
# are so, attrs that begin so - the same rules web_membership.RULES writes as SQL, in the same order.
PLAIN = (
    ("logic", {"attr_begins": ("logic:",), "relations": ("contradicts",), "subjects": ("web:logic",)}),
    ("karma", {"attrs": ("refusals",), "attr_begins": ("refused_for:",),
               "subjects": ("warp2:door", "warp2:karma", "web:karma")}),
    ("lens", {"subject_begins": ("config:",), "attr_begins": ("performance:", "trials:"),
              "subjects": ("warp2:lens", "web:lens")}),
    ("problem", {"subject_begins": ("incident:", "problem:"), "subjects": ("web:problem",)}),
    ("training", {"subject_begins": ("block:", "visual:", "image:"), "subjects": ("web:training",)}),
    ("action", {"subject_begins": ("recipe:", "skill:", "proof:", "procedural:", "motif:"),
                "subjects": ("web:action",)}),
    ("structural", {"relations": ("contains", "depends_on", "defines"), "subject_begins": ("area:", "project:"),
                    "subjects": ("web:structural",)}),
    ("provenance", {"relations": ("derives", "supports", "triggers", "invalidates", "updates"),
                    "subjects": ("web:provenance",)}),
    ("semantic", {}),
)
NAMES = tuple(name for name, _rule in PLAIN) + ("other",)


def since_code(text):
    """Intention: a time written any ISO way as the code of a time value (None for no time)."""
    from warp2.store.small_kg.codes import Codes
    from warp2.store.small_kg.select import _time_micro
    if not text:
        return None
    micro = _time_micro(text)
    return None if micro is None else Codes.time(max(0, micro))


def row_web(subject, relation, attr) -> str:
    """Intention: one fact's web by the rules, on its text (for the edge's rows)."""
    subject, relation, attr = str(subject or ""), str(relation or ""), str(attr or "")
    for name, rule in PLAIN:
        if not rule:
            return name
        if (subject in rule.get("subjects", ()) or subject.startswith(rule.get("subject_begins", ()) or ("\0",))
                or relation in rule.get("relations", ()) or attr in rule.get("attrs", ())
                or attr.startswith(rule.get("attr_begins", ()) or ("\0",))):
            return name
    return "other"


class WebRules:
    """Intention: the rules as code sets for one KG."""

    def __init__(self, kg) -> None:
        """Intention: every name each rule tests, as the codes the KG holds."""
        self.kg = kg
        self.rules = []
        for name, rule in PLAIN:
            sets = {}
            for part, key_equal, key_begin in (("subject", "subjects", "subject_begins"), ("attr", "attrs", "attr_begins")):
                equal = [kg.code(text) for text in rule.get(key_equal, ())]
                codes = [c for c in equal if c is not None] + kg.begins(rule.get(key_begin, ())).tolist()
                sets[part] = np.asarray(sorted(set(codes)), dtype=np.int64)
            relations = [kg.code(text) for text in rule.get("relations", ())]
            sets["relation"] = np.asarray(sorted({c for c in relations if c is not None}), dtype=np.int64)
            self.rules.append((name, sets, not rule))

    def of(self, subject: np.ndarray, relation: np.ndarray, attr: np.ndarray) -> np.ndarray:
        """Intention: each fact's web, as its place in NAMES."""
        web = np.full(len(subject), len(NAMES) - 1, dtype=np.int64)
        open_ = np.ones(len(subject), dtype=bool)
        for at, (_name, sets, everything) in enumerate(self.rules):
            if everything:
                taken = open_
            else:
                taken = open_ & (np.isin(subject, sets["subject"]) | np.isin(relation, sets["relation"])
                                 | np.isin(attr, sets["attr"]))
            web[taken] = at
            open_ &= ~taken
        return web


def standing_pages(kg, parts=("subject", "relation", "attr")):
    """Intention: every page of standing folded facts in turn - (fact numbers, their asked parts' codes)."""
    if kg.rows is None:
        return
    size = kg.rows.page_size
    for page in range((kg.folded_facts + size - 1) // size):
        facts = np.arange(page * size + 1, min(kg.folded_facts, (page + 1) * size) + 1, dtype=np.int64)
        alive = kg._live(facts)
        if not alive.any():
            continue
        columns = {name: kg.rows.column(page, name)[:len(facts)][alive] for name in parts}
        yield facts[alive], columns


def counts(kg, since_code: int | None = None) -> tuple:
    """Intention: ({web: standing facts}, {web: those written at or after `since_code` (a time code)}) over the
    folded facts."""
    rules = WebRules(kg)
    held = np.zeros(len(NAMES), dtype=np.int64)
    new = np.zeros(len(NAMES), dtype=np.int64)
    for _facts, columns in standing_pages(kg, ("subject", "relation", "attr", "ts")):
        web = rules.of(columns["subject"], columns["relation"], columns["attr"])
        held += np.bincount(web, minlength=len(NAMES))
        if since_code is not None:
            recent = (columns["ts"] & 1).astype(bool) & (columns["ts"] >= since_code)
            new += np.bincount(web[recent], minlength=len(NAMES))
    return dict(zip(NAMES, held.tolist())), dict(zip(NAMES, new.tolist()))


def by_subject(kg, subject_codes=None, since_code: int | None = None) -> dict:
    """Intention: {thing: {web: standing facts}} over the folded facts - for the given things only, or (with
    `since_code`) only things with a fact written since then."""
    rules = WebRules(kg)
    keys, recent_subjects = [], []
    wanted = None if subject_codes is None else np.asarray(sorted(subject_codes), dtype=np.int64)
    for _facts, columns in standing_pages(kg, ("subject", "relation", "attr", "ts")):
        subject = columns["subject"]
        web = rules.of(subject, columns["relation"], columns["attr"])
        if wanted is not None:
            mine = np.isin(subject, wanted)
            subject, web = subject[mine], web[mine]
        keys.append(subject * len(NAMES) + web)
        if since_code is not None:
            recent = (columns["ts"] & 1).astype(bool) & (columns["ts"] >= since_code)
            recent_subjects.append(columns["subject"][recent])
    if not keys:
        return {}
    every, many = np.unique(np.concatenate(keys), return_counts=True)
    subjects, webs = every // len(NAMES), every % len(NAMES)
    if since_code is not None:
        fresh = np.unique(np.concatenate(recent_subjects)) if recent_subjects else np.zeros(0, dtype=np.int64)
        mine = np.isin(subjects, fresh)
        subjects, webs, many = subjects[mine], webs[mine], many[mine]
    texts = dict(zip(np.unique(subjects).tolist(), kg.names.of_codes(np.unique(subjects))))
    out: dict = {}
    for subject, web, n in zip(subjects.tolist(), webs.tolist(), many.tolist()):
        out.setdefault(texts[subject], {})[NAMES[web]] = int(n)
    return out


def subject_webs(kg, prefixes=(), since_code: int | None = None) -> list:
    """Intention: every distinct (thing, web) of the standing folded facts - of things whose name begins with one of
    `prefixes` when given (found by the subject way, its carried parts read, no fact page unfolded), and only facts
    written since `since_code` when given - as text, in the order of the things' names."""
    rules = WebRules(kg)
    pairs = []
    if prefixes:
        pages = kg.ways.get("subject")
        codes = kg.begins(tuple(prefixes))
        if pages is None or not len(codes):
            return []
        subject, facts, relation, _obj, attr = pages.find_each(codes.tolist(), columns=(0, 1, 2, 3, 4))
        alive = kg._live(facts)
        if since_code is not None and alive.any():
            ts = kg.rows.parts(facts, ["ts"])["ts"]
            alive &= (ts & 1).astype(bool) & (ts >= since_code)
        subject, relation, attr = subject[alive], relation[alive], attr[alive]
        pairs.append(subject * len(NAMES) + rules.of(subject, relation, attr))
    else:
        for _facts, columns in standing_pages(kg, ("subject", "relation", "attr", "ts")):
            keep = np.ones(len(columns["subject"]), dtype=bool)
            if since_code is not None:
                keep = (columns["ts"] & 1).astype(bool) & (columns["ts"] >= since_code)
            subject = columns["subject"][keep]
            pairs.append(np.unique(subject * len(NAMES) + rules.of(subject, columns["relation"][keep],
                                                                     columns["attr"][keep])))
    if not pairs:
        return []
    every = np.unique(np.concatenate(pairs))
    subjects = every // len(NAMES)
    texts = dict(zip(np.unique(subjects).tolist(), kg.names.of_codes(np.unique(subjects))))
    out = [(texts[s], NAMES[w]) for s, w in zip(subjects.tolist(), (every % len(NAMES)).tolist())]
    return sorted(out)


def thinnest(kg, web: str, most: int, left_out) -> list:
    """Intention: the things in one web with the fewest standing facts in it, fewest first then by name, at most
    `most` - leaving out things `left_out(name)` refuses and things already carrying something learned (an attr
    beginning "learned:"). On the folded facts' codes and the edge's rows alike."""
    rules = WebRules(kg)
    place = NAMES.index(web)
    counted: dict = {}
    if kg.rows is not None:
        found = []
        for _facts, columns in standing_pages(kg, ("subject", "relation", "attr")):
            mine = rules.of(columns["subject"], columns["relation"], columns["attr"]) == place
            found.append(columns["subject"][mine])
        if found:
            codes, many = np.unique(np.concatenate(found), return_counts=True)
            counted = dict(zip(codes.tolist(), many.tolist()))
    learned = set()
    pages = kg.ways.get("attr")
    if pages is not None:
        _attr, facts, subject = pages.find_each(kg.begins(("learned:",)).tolist(), columns=(0, 1, 3))
        learned = set(subject[kg._live(facts)].tolist())
    by_text: dict = {}
    for row in kg.edge.rows.values():
        if row.get("valid_to") is not None or row.get("reason") is not None:
            continue
        if str(row.get("attr") or "").startswith("learned:"):
            learned.add(kg.code(row["subject"]) or ("text", row["subject"]))
        if row_web(row.get("subject"), row.get("relation"), row.get("attr")) == web:
            code = kg.code(row["subject"])
            if code is not None:
                counted[code] = counted.get(code, 0) + 1
            else:
                by_text[str(row["subject"])] = by_text.get(str(row["subject"]), 0) + 1
    levels: dict = {}
    for code, n in counted.items():
        if code not in learned:
            levels.setdefault(n, []).append(code)
    for text, n in by_text.items():
        if ("text", text) not in learned:
            levels.setdefault(n, []).append(("text", text))
    out = []
    for n in sorted(levels):
        codes = [c for c in levels[n] if not isinstance(c, tuple)]
        texts = kg.names.of_codes(codes) if codes and kg.names is not None else []
        texts += [c[1] for c in levels[n] if isinstance(c, tuple)]
        out += sorted(t for t in texts if t is not None and not left_out(t))
        if len(out) >= most:
            break
    return out[:most]


def topic_values(kg, web: str, attrs: tuple, most: int) -> list:
    """Intention: the values of standing facts with one of `attrs` that are in one web, commonest first, at most
    `most` - what a web's facts say its things are."""
    rules = WebRules(kg)
    place = NAMES.index(web)
    counted: dict = {}
    pages = kg.ways.get("attr")
    codes = [c for c in (kg.code(a) for a in attrs) if c is not None]
    if pages is not None and codes:
        attr, facts, value, subject = pages.find_each(codes, columns=(0, 1, 2, 3))
        alive = kg._live(facts)
        attr, facts, value, subject = attr[alive], facts[alive], value[alive], subject[alive]
        relation = kg.rows.parts(facts, ["relation"])["relation"] if len(facts) else facts
        mine = rules.of(subject, relation, attr) == place
        values, many = np.unique(value[mine], return_counts=True)
        for text, n in zip(kg.names.of_codes(values), many.tolist()):
            counted[text] = counted.get(text, 0) + n
    for row in kg.edge.rows.values():
        if row.get("valid_to") is None and row.get("reason") is None and row.get("attr") in attrs \
                and row_web(row.get("subject"), row.get("relation"), row.get("attr")) == web:
            counted[row.get("value")] = counted.get(row.get("value"), 0) + 1
    return [text for text, _n in sorted(counted.items(), key=lambda pair: -pair[1])][:most]


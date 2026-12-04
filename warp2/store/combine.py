# WARP3/warp2/store/combine.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/combine.py
#  Used by   : warp2/work/side/kg_own_layers.py (the turn that builds the layers above the first); tests.
#  Uses      : warp2/store/notes.py (read, write, ABOUT, HOME), warp2/store/own_notes.py (BY),
#              warp2/store/overgraph.py (tokenize - the warp's own way of breaking words, so "share a word" means
#              what it means everywhere else), warp2/tags/grounding.py; the store (pairs, current).
#  Description:
#    EVERY LAYER ABOVE THE FIRST, MADE BY COMBINING THE PARTS OF THE LAYERS
#    BELOW IT - by the warp's own tools, with no model asked.
#    WHICH NOTES ARE COMBINED is read off the KG's own links: the second layer
#    has one note for every thing that several first notes' sources point at
#    (the need they answer, the project they support); every layer beyond
#    combines the notes below that stand on a source in common, so the web
#    climbs until what is left shares nothing - which is "until nothing more
#    can be inferred", said by the links and not by a count.
#    HOW THE PARTS ARE COMBINED is plain logic over the four parts:
#      DOES NOT PROVE - everything any of them says is not proven;
#      PROVES         - everything any of them proves, less what another of
#                       them says is not proven (a part cannot be both);
#      INFERS         - everything any of them infers, less what is proven
#                       once they are read together - an inference one note
#                       makes that another PROVES is no longer an inference,
#                       and that move is what the combined note says that
#                       none of them says alone;
#      SAYS           - what they are all about, how many, and the words
#                       their own SAYS share.
#    A combined note is as sure as the LEAST sure note under it.
#  User intention (Andrew, 2026-12-02 15:01): "have the next level be made form combined parts form before and
#    have every level beyond do so form the previous levels"; 15:14: "the warp should use the tools it already
#    has to combine parts of previous layers to make the new layers". BUILD_LOG 2534.
# ============================================================================
"""The layers above the first: notes made by combining the parts of the notes below them."""
from __future__ import annotations

from warp2.store import notes
from warp2.store.own_notes import BY as FIRST_BY, LINE
from warp2.tags import grounding

BY = "the warp's own combining"
LINKED_BY = ("derives", "supports", "depends_on")
MINE = (FIRST_BY, BY)


def _lines(text: str) -> list:
    """Intention: a part as its separate statements, in the order written."""
    return [line.strip() for line in str(text or "").split(LINE) if line.strip()]


def combined(parts: list, about: str) -> dict:
    """Intention: the four parts of the note over these notes, by the rules in this file's header."""
    from warp2.store.overgraph import tokenize
    not_proven, proven, inferred = [], [], []
    for one in parts:
        not_proven += [line for line in _lines(one.get("does_not_prove")) if line not in not_proven]
    for one in parts:
        proven += [line for line in _lines(one.get("proves")) if line not in proven and line not in not_proven]
    # Intention (BUILD_LOG 2535): WHAT THE DATA TELLS US TOGETHER is what MORE THAN ONE of the notes tells. What
    # only one of them tells is already written one layer down, and copying it up would make the note over a
    # project's three thousand findings three thousand summaries long - so it is counted here, not repeated.
    told: dict = {}
    for one in parts:
        for line in dict.fromkeys(_lines(one.get("infers"))):
            if line not in proven:
                told[line] = told.get(line, 0) + 1
    inferred = [line for line, many in told.items() if many > 1]
    alone = sum(1 for many in told.values() if many == 1)
    if alone:
        inferred.append(f"{alone} more things are told by one note each, in the notes under this one")
    words = [set(tokenize(one.get("says"))) for one in parts if one.get("says")]
    shared = sorted(set.intersection(*words)) if words else []
    says = f"{len(parts)} notes about {about}" + (f", which all speak of: {' '.join(shared)}" if shared else "")
    return {"says": says, "proves": LINE.join(proven), "does_not_prove": LINE.join(not_proven),
            "infers": LINE.join(inferred)}


class Web:
    """Intention: the warp's own notes as they stand now, read ONCE - which notes there are, what each is about,
    which have already been built on, and what each note's sources are. Every question the combining asks is
    answered from this one reading."""

    def __init__(self, store) -> None:
        """Intention: the notes the warp wrote itself, their `about` links, and the sources' own links."""
        self.store = store
        self.mine = {str(row["subject"]) for row in store.current(attr=notes.BY) if str(row.get("value")) in MINE}
        self.about: dict = {}
        self.used = set()
        # Intention (2026-12-03): WHAT EACH OF THE WARP'S OWN NOTES IS ABOUT, ASKED NOTE BY NOTE. A note is tied to
        # what it is about by the same kind of link the tag network is made of (notes.ABOUT is "derives"), so asking
        # for every pair of that kind read the whole tag network to keep the few pairs that start at a note.
        for note in sorted(self.mine):
            for fact in store.current(subject=note, relation=notes.ABOUT):
                under = fact.get("object")
                if under is None:
                    continue
                self.about.setdefault(note, []).append(str(under))
                if str(under) in self.mine:
                    self.used.add(str(under))
        self._sources: dict = {}

    def sources(self, note: str) -> frozenset:
        """Intention: the pieces of data a note finally stands on, through every layer under it."""
        if note not in self._sources:
            found = set()
            for under in self.about.get(note, []):
                found |= self.sources(under) if under in self.mine else {under}
            self._sources[note] = frozenset(found)
        return self._sources[note]

    def tops(self) -> list:
        """Intention: the notes nothing has been built on yet - what the next layer is made from."""
        return sorted(note for note in self.mine if note not in self.used)

    def first_layer(self, note: str) -> bool:
        """Intention: whether a note is a first note - about data, not about notes."""
        return not any(under in self.mine for under in self.about.get(note, []))


def by_what_they_point_at(store, web: Web) -> dict:
    """Intention: THE SECOND LAYER'S GROUPS - for each thing that the sources of several unbuilt-on FIRST notes
    link to, those notes. Read off the KG's own links, so what belongs together is what the KG already says
    belongs together."""
    first = [note for note in web.tops() if web.first_layer(note)]
    of_source = {}
    for note in first:
        for source in web.about.get(note, []):
            of_source.setdefault(source, []).append(note)
    # Intention (2026-12-03): ONLY THE LINKS OF THE SOURCES THESE NOTES ARE ABOUT ARE ASKED FOR. Before, every
    # standing pair of each kind of link in the whole store was asked for (`store.pairs`) and all but a handful
    # thrown away - "derives" alone is the tag network, hundreds of thousands of pairs, each name read back out
    # of the small KG's book. Two live turns that day took 330 s and 359 s to find one group. The question now
    # grows with the notes waiting to be combined, not with the store.
    groups: dict = {}
    for source, held in sorted(of_source.items()):
        for fact in store.current(subject=source):
            topic = fact.get("object")
            if fact.get("attr") or topic is None or str(fact.get("relation")) not in LINKED_BY:
                continue
            if str(topic) not in web.mine:
                groups.setdefault(str(topic), set()).update(held)
    return {topic: sorted(held) for topic, held in sorted(groups.items()) if len(held) > 1}


def by_sources_in_common(web: Web) -> list:
    """Intention: THE GROUPS OF EVERY LAYER BEYOND - the unbuilt-on notes that are not first notes, gathered
    wherever two of them stand on a piece of data in common, and so on through whatever that joins."""
    tops = [note for note in web.tops() if not web.first_layer(note)]
    home: dict = {}
    clusters: list = []
    for note in tops:
        joined = {note}
        for source in web.sources(note):
            if source in home:
                joined |= clusters[home[source]]
        at = len(clusters)
        clusters.append(joined)
        for one in joined:
            for source in web.sources(one):
                home[source] = at
    final = {}
    for source, at in home.items():
        final[at] = clusters[at]
    return [sorted(held) for held in final.values() if len(held) > 1]


def write_over(store, members: list, about: str) -> str:
    """Intention: one note written over these notes from their combined parts, standing on every one of them, as
    sure as the least sure of them."""
    parts = [notes.read(store, note) for note in members]
    made = combined(parts, about)
    level = min(int(grounding.of_thing(store, note)) for note in members)
    # Intention: one hold of the lane for the whole note and every link under it (see own_notes.write_first).
    with store.batch():
        over = notes.write(store, members[0], BY + ": " + about, made["says"], made["proves"],
                           made["does_not_prove"], made["infers"], level=level)
        store.assert_fact(over, "has", attr=notes.BY, value=BY)
        for more in members[1:]:
            store.assert_fact(over, notes.ABOUT, more)
    return over


def groups(store, took=None) -> list:
    """Intention: ONE READING OF THE NOTES, AND EVERY GROUP IT FOUND - [members, what they are about] for the
    second layer where first notes wait to be combined, else for the layer beyond. This is the cost of a turn
    (measured 330 s and 359 s on the live store on 2026-12-03, against a fraction of a second to write a note),
    so where the time went is said: `took`, when handed in, is filled with the seconds each part took."""
    import time
    began = time.monotonic()
    web = Web(store)
    read = time.monotonic()
    second = by_what_they_point_at(store, web)
    found = [[members, topic] for topic, members in second.items()] if second else [
        [members, f"{len(members)} notes that stand on data in common"] for members in by_sources_in_common(web)]
    if took is not None:
        took.update({"reading_the_notes": round(read - began, 1), "finding_the_groups": round(time.monotonic() - read, 1),
                     "notes": len(web.mine)})
    return found


def write_groups(store, found: list, until=None) -> tuple:
    """Intention: (the notes written, the groups left) - one note over each group, in order. THE TURN IS LOOKED AT
    AFTER A NOTE IS WRITTEN, NEVER BEFORE THE FIRST (Andrew, 2026-12-03 16:03: "anything we can do to make thing
    better"): looked at first, a turn shorter than the reading read everything, wrote nothing, and the next turn
    did the same for ever (two turns that day: 0 written, 1 group waiting, both times)."""
    wrote = []
    for members, about in found:
        wrote.append(write_over(store, list(members), str(about)))
        if until is not None and until():
            break
    return wrote, [list(group) for group in found[len(wrote):]]


def one_layer_up(store, until=None) -> dict:
    """Intention: one reading, and as much of what it found as the turn has time for. What was written, and the
    groups of that reading left unwritten."""
    wrote, left = write_groups(store, groups(store), until)
    return {"wrote": len(wrote), "notes": wrote, "left": left}


def waiting(store) -> int:
    """Intention: how many groups could be combined now - zero is "nothing more can be inferred"."""
    web = Web(store)
    return len(by_what_they_point_at(store, web)) or len(by_sources_in_common(web))

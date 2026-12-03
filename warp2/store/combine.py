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
        for a, b in store.pairs(notes.ABOUT):
            if str(a) in self.mine:
                self.about.setdefault(str(a), []).append(str(b))
                if str(b) in self.mine:
                    self.used.add(str(b))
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
    groups: dict = {}
    for relation in LINKED_BY:
        for a, b in store.pairs(relation):
            for note in of_source.get(str(a), ()):
                if str(b) not in web.mine:
                    groups.setdefault(str(b), set()).add(note)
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


def one_layer_up(store, until=None) -> dict:
    """Intention: as much of the next layer as the turn has time for - the second layer where first notes wait to
    be combined, else the layer beyond. What was written, and whether anything is left that shares something."""
    web = Web(store)
    wrote, second = [], by_what_they_point_at(store, web)
    for topic, members in second.items():
        if until is not None and until():
            break
        wrote.append(write_over(store, members, topic))
    if not second:
        for members in by_sources_in_common(web):
            if until is not None and until():
                break
            wrote.append(write_over(store, members, f"{len(members)} notes that stand on data in common"))
    return {"wrote": len(wrote), "notes": wrote, "second_layer_groups": len(second)}


def waiting(store) -> int:
    """Intention: how many groups could be combined now - zero is "nothing more can be inferred"."""
    web = Web(store)
    return len(by_what_they_point_at(store, web)) or len(by_sources_in_common(web))

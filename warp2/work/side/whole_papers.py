# WARP3/warp2/work/side/whole_papers.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/whole_papers.py
#  Used by   : warp2/work/side/turns.py (ORDER, after keep_in_the_pieces_book).
#  Uses      : warp2/work/side/step.py (Step); warp2/research/whole_paper.py (WholePapers, link_of, arxiv_id, ARXIV_SPACING);
#              warp2/research/papers_waiting.py (Waiting - the shelf and the measured pace);
#              warp2/research/fetch_ahead.py (shelf_in - where the shelf is);
#              warp2/record/detached.py (start_once, running - the fetching process, one at a time);
#              warp2/research/paper_forms.py (sections);
#              the loop's store (attributed, assert_fact, evidence); projects/behemoth_eye/eye/turn_clock.py (current).
#  Description:
#    THE WARP'S TURN OF KEEPING ITS PAPERS WHOLE. Every paper the research
#    found is given a link to the whole paper (whole_link), and the whole text
#    is kept in the KG's evidence where it can be.
#    BUILD_LOG 2505 - WHY THIS TURN NO LONGER WAITS ON arXiv. arXiv asks for
#    three seconds between requests. This step used to do the fetching inside
#    its own turn, which meant a turn read `seconds / 3` papers - and turns are
#    seconds long, so it read ONE, once every ten to fifteen hours. Measured
#    2026-12-01: 3,435 papers named in the KG, ONE kept whole, and nothing
#    wrong with the step at all. The waiting was in the wrong place. Now the
#    turn does only the work: it asks for the papers that are not settled,
#    makes sure a process of its own is fetching them onto a shelf
#    (warp2/research/fetch_ahead.py, one at a time), and writes in as many
#    papers off that shelf as its own time allows - no network, so no spacing.
#    How many it takes is the time it has over what writing one has REALLY
#    taken, measured as it goes, not a number anyone chose. A paper comes off
#    the shelf only once the KG holds it, so a turn that ends part way loses
#    nothing. If nothing is on the shelf AND nothing is fetching, the turn
#    falls back to the old way and fetches what it can itself: slow, but never
#    nothing.
#    Each kept paper's text is put in the KG's evidence (kept once, by what it
#    holds - the same place a paper's abstract is) and the paper says
#    whole_digest and how it is kept; a paper with no source says why and
#    keeps its link. BUILD_LOG 1900d: a paper with no source is read from its
#    PDF, and a paper that is not arXiv's from a PDF Crossref links to; one
#    with no PDF open to read keeps its link and says why. 1930o: open copies
#    are looked for at OpenAlex too; a paper whose place did not answer is not
#    settled - it is counted (whole_tried) and tried again, the least tried first.
#    BUILD_LOG 1830f: a kept paper's sections are stated as things of their
#    own (kind paper_section: heading, place, words by digest, derives the
#    paper), so each is linked, tagged by the KG's own tag network and can be
#    opened on its own.
#  User intention (Andrew, 2026-11-19 17:23): "Let's change the system to where if it doesn't keep the
#    whole paper it keeps a link to it. With the ratios we have been getting
#    on text data we should be able to handle keeping the whole paper now. We
#    just have to be smart about how we keep it." BUILD_LOG 1800p.
#  User intention (Andrew, 2026-11-20): "it should keep all research papers and users intentions no matter
#    what" - so how many papers are kept cannot depend on how long a turn
#    happens to be. BUILD_LOG 2505.
# ============================================================================
"""The warp's turn of giving every paper a link to the whole of it, and keeping the whole text where it can."""
from __future__ import annotations

import math
import time
from pathlib import Path

from warp2.research.paper_forms import sections
from warp2.research.whole_paper import ARXIV_SPACING, FROM_SOURCE, WholePapers, arxiv_id, link_of
from warp2.work.side.step import Step

LINK, STATE, DIGEST = "whole_link", "whole_state", "whole_digest"
# Intention (1830f): a kept paper's sections are things of their own in the KG.
PART_KIND, PARTS, BODY = "paper_section", "whole_parts", "body_digest"
# Intention (1930o): how many times a paper was put off because a place did not answer - fewest first next time.
TRIED = "whole_tried"
KEPT_AS, LINK_ONLY = "kept whole as ", "link only"
KEPT = KEPT_AS + FROM_SOURCE
# Intention (2505): the name the fetching process is recorded under, so only ever one of it runs.
AHEAD = "papers_fetched_ahead"


class WholePapersStep(Step):
    """Intention: each turn, more of the papers kept whole; every paper says where the whole of it is."""

    verb = "keep_papers_whole"
    target = "state:store"
    produced = ("state:store",)
    # Intention (2505): the turn takes off the shelf only as many papers as its own room allows, piece by piece,
    # measuring what each really costs - so it can take a turn in any room at all.
    sizes_itself = True

    def _store(self):
        """Intention: the loop's own store (the runner is the one writer of the KG)."""
        return getattr(self.shared.loop, "store", None)

    def _seconds(self) -> float:
        """Intention: the seconds left of the turn; with no end set, the time one paper's spacing takes."""
        from projects.behemoth_eye.eye.turn_clock import current
        left = current().left() if current() is not None else None
        return ARXIV_SPACING if left is None else float(left)

    # -- the shelf and the fetching -----------------------------------------

    def _shelf(self):
        """Intention (2505): the shelf the fetching puts papers on and this turn takes them off."""
        from warp2.research.fetch_ahead import shelf_in
        return shelf_in(self.shared.state)

    def behind(self) -> bool:
        """Intention (2505): THE SHELF IS A QUEUE, and a queue nobody drains grows until the drive stops the
        fetching. This step is behind when the shelf holds more than it took on its own last turn - that is, when
        the fetching has got ahead of the writing - and the loop then gives it the turns to catch up
        (warp2/work/side/turns.py weighs a behind step against the ones that have waited longest, so saying this
        takes no turn from anything that has waited). With an EMPTY shelf it is not behind, however many thousands
        of papers are still unsettled: the fetching is the slow part then, and no turn of this step would help."""
        shelf = self._shelf()
        held = shelf.how_many()
        return held > 0 and held > shelf.last_took()

    def _fetching(self) -> bool:
        """Intention: whether a fetching process is going now - the turn only fetches itself when none is."""
        from warp2.record.detached import running
        return bool(running(AHEAD))

    def _fetch_ahead(self) -> dict:
        """Intention: the fetching started unless one is already going; what was done, for the journal."""
        from warp2.record.detached import start_once
        return start_once(AHEAD, "warp2.research.fetch_ahead", [Path(self.shared.state)],
                          self.shared.root, self.shared.state)

    # -- which papers are not settled ---------------------------------------

    def waiting(self) -> list:
        """Intention: the papers not settled yet - every one given its link now - as (link, DOI), the arXiv ones
        first (1900d: every paper is tried now, not only arXiv's)."""
        store = self._store()
        if store is None:
            return []
        settled = {subject for subject, _state in store.attributed(STATE)}
        linked = {subject for subject, _link in store.attributed(LINK)}
        doi = dict(store.attributed("doi"))
        papers = sorted({subject for subject, _scope in store.attributed("content_scope")} - settled)
        for paper in papers:
            if paper not in linked:
                store.assert_fact(paper, "has", attr=LINK, value=link_of(paper, str(doi.get(paper) or "")))
        tried = {subject: int(count) for subject, count in store.attributed(TRIED)}
        return [(paper, str(doi.get(paper) or ""))
                for paper in sorted(papers, key=lambda paper: (tried.get(paper, 0), not arxiv_id(paper), paper))]

    def child(self):
        """Intention (2505): no child. The fetching is a process of its own that outlives any turn, and the writing
        needs the runner's own store, so this turn's work all happens in `body`. The old child - a turn's worth of
        fetching - is kept as the fallback inside `_in_the_turn`, for when nothing is fetching at all."""
        return None

    # -- the writing ---------------------------------------------------------

    @staticmethod
    def _parts(store, paper: str, text: str) -> None:
        """Intention (1830f): each section of a kept paper stated as a thing of its own - its kind, its heading (a
        short value, so the KG's own tag network tags it: every "introduction", every "method"), where it stands in
        the paper, its words kept once in the evidence, and the paper it is part of. The words are named by digest,
        not written as a value: a whole paper's words run through the phrase maker would be thousands of new terms
        a paper."""
        parts = sections(text)
        for at, (title, body) in enumerate(parts, 1):
            part = f"{paper}#part-{at}"
            store.assert_fact(part, "has", attr="kind", value=PART_KIND)
            store.assert_fact(part, "has", attr="title", value=title)
            store.assert_fact(part, "has", attr="place", value=f"{at} of {len(parts)}")
            store.assert_fact(part, "has", attr=BODY, value=store.evidence.put(body))
            store.assert_fact(part, "derives", paper)
        store.assert_fact(paper, "has", attr=PARTS, value=str(len(parts)))

    def _one_paper(self, store, paper: dict) -> int:
        """Intention (2505): ONE place a fetched paper is written into the KG, whichever side the answer came from -
        the shelf or a turn's own fetching. How many characters were kept (0 when it was not kept)."""
        if paper.get("text"):
            store.assert_fact(paper["url"], "has", attr=DIGEST, value=store.evidence.put(paper["text"]))
            store.assert_fact(paper["url"], "has", attr=STATE, value=KEPT_AS + paper.get("how", FROM_SOURCE))
            self._parts(store, paper["url"], paper["text"])
            return len(paper["text"])
        if paper.get("later"):
            before = store.current(subject=paper["url"], attr=TRIED)
            store.assert_fact(paper["url"], "has", attr=TRIED,
                              value=str(int(before[0]["value"]) + 1 if before else 1))
            return 0
        store.assert_fact(paper["url"], "has", attr=STATE, value=f"{LINK_ONLY}: {paper.get('why', '')}")
        return 0

    def _off_the_shelf(self, shelf) -> dict:
        """Intention (2505): the turn's real work - papers taken off the shelf and written into the KG, each one off
        the shelf only once the KG holds it, and what each really cost measured as it goes.
        BY THE CLOCK, NOT BY A COUNT WORKED OUT FIRST (BUILD_LOG 2523, measured 2026-12-02). It used to take
        `how_many_fit(seconds)` papers - the turn's seconds over what one paper had cost before. That is sound once
        something has been measured and useless before it: with nothing measured the honest answer is ONE, so the
        first turn wrote one paper, and if the next turn is a day later that is one paper a day. Measured: 1,289
        papers sat on the shelf and the turn would have taken 1. A count can only be as good as the measurement it
        rests on, and the clock needs no measurement at all - so the turn now keeps writing while it has time and
        stops when it does not, which always writes at least one (the time is checked after a paper, not before)
        and writes as many as the turn really allows from the very first one."""
        store = self._store()
        if store is None:
            return {"wrote": 0, "kept": 0, "characters": 0}
        seconds = self._seconds()
        began, wrote, kept, were = time.monotonic(), 0, 0, 0
        for path in shelf.holds():
            paper = shelf.read(path)
            if not paper.get("url"):
                continue
            characters = self._one_paper(store, paper)
            shelf.took(path)
            wrote, were = wrote + 1, were + characters
            if characters:
                kept += 1
            if time.monotonic() - began >= seconds:
                break
        if wrote:
            shelf.wrote(wrote, time.monotonic() - began)
            self.shared.tell(f"Research papers: {kept} kept whole ({were:,} characters), "
                             f"{wrote - kept} settled as a link; {shelf.how_many():,} still on the shelf.")
        return {"wrote": wrote, "kept": kept, "characters": were}

    def _in_the_turn(self, papers) -> dict:
        """Intention (2505): the old way, kept for when nothing is on the shelf and nothing is fetching - the turn
        fetches what its own time allows at arXiv's spacing and writes it in. One paper a turn is slow; it is never
        nothing, and it is what proves the step works with no process of its own at all."""
        if not papers:
            return {"fetched": 0}
        seconds = self._seconds()
        work = WholePapers(papers[:max(math.floor(seconds / ARXIV_SPACING), 1)], seconds)
        value = work()
        self.after_child(value)
        return {"fetched": len(value.get("papers") or [])}

    def body(self) -> dict:
        """Intention: the turn - keep something fetching, write in what is on the shelf, and only if nothing was
        written with nothing fetching, fetch here.
        THE LIST IS ONLY WORKED OUT WHEN A FETCHER NEEDS ONE. Asking which papers are not settled means reading
        four whole attributes out of a store of thirteen million facts, and this step now says when it is behind
        (2507), so it can have many turns in a row while the shelf drains. The fetcher reads the list once, when
        it starts, so there is nothing to answer by working it out again on every one of those turns."""
        shelf, papers = self._shelf(), None
        begun = {"started": False, "why": "a fetching process is already going"}
        if not self._fetching():
            papers = self.waiting()
            shelf.ask_for(papers)
            begun = self._fetch_ahead()
        took = self._off_the_shelf(shelf)
        answer = {"asked": None if papers is None else len(papers), "fetching": begun,
                  "on_the_shelf": shelf.how_many(), **took}
        if not took["wrote"] and not self._fetching():
            answer["in_the_turn"] = self._in_the_turn(self.waiting() if papers is None else papers)
        return answer

    def after_child(self, value) -> None:
        """Intention: each fetched paper written into the KG - its whole text in the evidence, or why it is link
        only - and what the turn kept said in the thread. Kept because a turn's own fetching still answers this
        way, and one place writes a paper in (`_one_paper`)."""
        store, kept, were = self._store(), 0, 0
        if store is None or not isinstance(value, dict):
            return
        for paper in value.get("papers") or []:
            characters = self._one_paper(store, paper)
            if characters:
                kept, were = kept + 1, were + characters
        if kept:
            self.shared.tell(f"Research papers: {kept} kept whole ({were:,} characters); "
                             f"{len(value['papers']) - kept} left as a link.")

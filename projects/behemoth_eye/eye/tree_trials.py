# WARP3/projects/behemoth_eye/eye/tree_trials.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tree_trials.py
#  Used by   : eye/tree_explore.py (Explorer - how much to explore, who is waiting on a trial),
#              eye/concept_cycle.py (ConceptCycle._explore - every quiet read is told here),
#              eye/eye.py (Eye.tree_trials), eye/keeping.py (kept with the Eye),
#              eye/warp_eye.py (WarpEye.save - trials whose name did not come back are let go);
#              eye/tests/test_the_eye_explores_to_grow_its_trees.py.
#  Uses      : math.
#  Description:
#    THE TRIALS A TREE GROWS BY. When a concept that nothing on a piece feeds is read quietly (eye/tree_explore.py)
#    and fires where some name was present, a link "that name feeds this concept" goes ON TRIAL - it is not yet a
#    link of the tree. From then on the concept is read quietly whenever that name is on a piece, and the trial
#    counts how often it was read with the name there and how often it fired where the name was.
#      * PROVEN: its rate of firing with the name there stands above its rate without it (or, never read without
#        it, above what quiet reads usually do) by more than its own error, 1 / the root of its reads - the rule
#        the Eye's relations use for "stands". The caller then writes it into the tree for good.
#      * DROPPED: its rate has fallen below its own error (fewer fires than the root of its reads) - it does not
#        stand above nothing; or the concept fires no more with the name there than without it (a concept that
#        fires everywhere proves nothing). It may be met again later and go on trial anew.
#      * LET GO: its name has not come back between two saves, so it was never read again - the Eye's own rule
#        for what does not come back (eye/hidden_finder.py), so trials under names seen once do not pile up.
#    A trial is never judged on the piece it was made from: the first read after is its first proof. How often
#    trials end proven is what exploring pays (`pay`): the share of quiet reads the cascade spends on exploring
#    follows it, so exploring grows when it finds links and shrinks, never to nothing, when it does not.
#  User intention (Andrew, 2026-12-13 16:17): "does it train for the trees formation does it explore the rest of
#    the concepts to see if it can grow its tree" (16:20, to the plan kept in design/ANDREW_DESIGN.md): "lets get
#    it done". (2026-12-06, the rule the balance follows): precedent kept, new knowledge from exploring past it,
#    the balance judged by whether it gains progress.
# ============================================================================
"""Links on trial: made when an explored concept fires, proven or dropped on the pieces after."""
from __future__ import annotations

import math


class Trials:
    """Every link on trial, what quiet reads have shown, and how often trials end proven."""

    def __init__(self) -> None:
        """Intention: nothing on trial, nothing read yet."""
        # Intention: (under, name) -> [reads with `under` on the piece, fires where `under` was, amount it was there,
        # saves it has waited through without being read again].
        self.links: dict = {}
        # Intention: the open trials by what is under, and by the concept on trial - so neither is ever searched for.
        self.under: dict = {}
        self.over: dict = {}
        # Intention: every quiet read of each concept [reads, fires], and of all of them together.
        self.read: dict = {}
        self.all = [0, 0]
        self.proven = 0
        self.dropped = 0

    def waiting(self, here) -> list:
        """Intention: the concepts with a trial open under something on the piece - each is read quietly again."""
        out = {}
        for under in here:
            for name in self.under.get(under, ()):
                out[name] = True
        return list(out)

    def pay(self) -> float:
        """Intention: how often a trial ends proven, of the trials that ended - counted with the one trial not yet
        ended that every count starts from, so exploring that has found nothing shrinks and never stops."""
        return (self.proven + 1) / (self.proven + self.dropped + 1)  # fault: ok the one open trial, not a set size

    def saw(self, name: str, here, fired: bool, present: dict, known=lambda under: False) -> dict:
        """One quiet read of `name` while `here` was on the piece; what ended: {"proven": [(under, amount)],
        "dropped": [under]}.

        Intention: `present` is what was on the places it fired ({name: amount}; empty when it did not fire). Its
        open trials under what is here are counted and judged; then, if it fired, each name that was there at
        least as much as its usual company there goes on trial (unless `known` says the tree has that link).
        """
        name = str(name)
        self.all[0] += 1
        self.all[1] += int(fired)
        mine = self.read.setdefault(name, [0, 0])
        mine[0] += 1
        mine[1] += int(fired)
        out = {"proven": [], "dropped": []}
        # Intention: a trial that ends on this read is not made again from this same read.
        ended = set()
        for under in [u for u in self.over.get(name, ()) if u in here]:
            link = self.links[(under, name)]
            link[0] += 1
            if under in present:
                link[1] += 1
                link[2] += float(present[under])
            verdict = self._judged(name, link)
            if verdict:
                ended.add(under)
                self._end(under, name)
                out[verdict].append((under, link[2]) if verdict == "proven" else under)
        if fired and present:
            usual = sum(present.values()) / len(present)
            for under, amount in present.items():
                under = str(under)
                if (under == name or amount < usual or under not in here or (under, name) in self.links
                        or under in ended or known(under)):
                    continue
                self.links[(under, name)] = [1, 1, float(amount), 0]
                self.under.setdefault(under, set()).add(name)
                self.over.setdefault(name, set()).add(under)
        return out

    def _judged(self, name: str, link: list) -> str:
        """Intention: "proven", "dropped", or "" while it neither stands above the rest nor falls below its error."""
        reads, fires = link[0], link[1]
        error = 1.0 / math.sqrt(reads)
        rate = fires / reads
        if rate < error:
            self.dropped += 1
            return "dropped"
        mine = self.read[name]
        rest_reads, rest_fires = mine[0] - reads, mine[1] - fires
        if rest_reads > 0 and rate <= rest_fires / rest_reads:
            self.dropped += 1
            return "dropped"
        if rest_reads <= 0:
            rest_reads, rest_fires = self.all[0] - reads, self.all[1] - fires
        if rest_reads > 0 and rate - rest_fires / rest_reads > error:
            self.proven += 1
            return "proven"
        return ""

    def _end(self, under: str, name: str) -> None:
        """Intention: a trial that ended is no longer open under its name or over its concept."""
        self.links.pop((under, name), None)
        for book, key, value in ((self.under, under, name), (self.over, name, under)):
            held = book.get(key)
            if held is not None:
                held.discard(value)
                if not held:
                    book.pop(key, None)

    def let_go_unreturned(self) -> int:
        """Intention: called at each save. A trial never read again since it was made waits through one save; still
        unread at the next, its name did not come back and it is let go (not counted as dropped - it was never
        judged). How many were let go."""
        gone = []
        for key, link in self.links.items():
            if link[0] > 1:
                continue
            if link[3] > 0:
                gone.append(key)
            link[3] += 1
        for under, name in gone:
            self._end(under, name)
        return len(gone)

    def kept(self) -> dict:
        """Intention: the trials as plain data, to keep with the Eye."""
        return {"links": [[u, n] + list(v) for (u, n), v in self.links.items()],
                "read": [[n] + list(v) for n, v in self.read.items()],
                "all": list(self.all), "proven": self.proven, "dropped": self.dropped}

    @classmethod
    def restore(cls, kept: dict | None) -> "Trials":
        """Intention: the trials back as kept; an Eye kept before it explored starts with none."""
        trials = cls()
        if not kept:
            return trials
        for under, name, reads, fires, amount, waited in kept.get("links", []):
            trials.links[(str(under), str(name))] = [int(reads), int(fires), float(amount), int(waited)]
            trials.under.setdefault(str(under), set()).add(str(name))
            trials.over.setdefault(str(name), set()).add(str(under))
        trials.read = {str(n): [int(reads), int(fires)] for n, reads, fires in kept.get("read", [])}
        trials.all = [int(v) for v in kept.get("all", [0, 0])]
        trials.proven, trials.dropped = int(kept.get("proven", 0)), int(kept.get("dropped", 0))
        return trials

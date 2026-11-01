# WARP2/warp2/work/hands.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/hands.py
#  Used by   : the loop, which uses a hand instead of a model whenever the kind
#              of work says it does not need one.
#  Uses      : warp2/gate/contracts.py (which kinds are decidable),
#              warp2/store/overgraph.py, warp2/record/{receipts,writes}.py.
#  Description:
#    The work that code can do. Two kinds of unit here are decidable without
#    asking anything: describing a thing so the tag network can find it, and
#    finding out whether a half-done effect landed.
#  User intention (Andrew):
#    Take load off the models. WARP recorded which kinds were decidable and
#    then had nothing that decided them, so those units could only ever be
#    attempted and set down — which is the 0.9% defect coming back through a
#    different door.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.gate.contracts import contract_for
from warp2.util import sha256_hex

# Attributes whose NAME and VALUE both say nothing about what a thing is,
# because everything has one. Distilling them puts a term in the layer that
# covers the whole store, which is a term that answers no question.
SAYS_NOTHING = frozenset({
    "kind", "state", "status", "rank", "raised", "attempts", "opened",
    "verified_at", "verified_bytes", "content_digest", "carried_from",
    "work_kind", "closed_by", "rank_reason", "applied", "lane",
})


class Hands:
    """The doer for work that needs no model.

    Intention: shaped exactly like the model worker — called with a unit and
    its context, answering with what it did — so the loop chooses between them
    on one line and neither knows the other exists.
    """

    def __init__(self, store, overgraph=None, receipts=None, writes=None,
                 root=None, look=None) -> None:
        """Intention: keep the store, overgraph, receipts, write record, root and fetcher the no-model doers use."""
        self.store = store
        self.overgraph = overgraph
        self.receipts = receipts
        self.writes = writes
        self.root = Path(root) if root else None
        # Intention: going and looking is code, not a model — the deciding was
        # done when the need was raised, and what happens here is fetching,
        # checking and recording. A model would add opinions to all three.
        self.look = look

    def __call__(self, item: dict, sliced: dict) -> dict:
        """Intention: let Hands be called like the model worker, by passing the unit to do()."""
        return self.do(item, sliced)

    # Intention: whether a kind is automatic is read from its CONTRACT, not
    # from a second list here. WARP recorded `needs_a_model=False` on six kinds
    # and nothing consulted it; a kind marked automatic that quietly starts
    # calling a model is a regression a test can catch, and that only works if
    # there is one place the answer comes from.
    def can_do(self, kind: str) -> bool:
        contract = contract_for(kind)
        if contract is None or contract.needs_a_model:
            return False
        return str(kind) in self.DOERS

    def do(self, item: dict, sliced: dict) -> dict:
        """Intention: run the doer for this unit's kind, or say plainly nothing here can do it."""
        kind = str(item.get("kind") or "")
        doer = self.DOERS.get(kind) if self.can_do(kind) else None
        if doer is None:
            return {"did": "", "said": f"nothing here can do work of kind {kind!r}"}
        return doer(self, item, sliced)

    # -- describing ----------------------------------------------------------

    def describe(self, item: dict, sliced: dict) -> dict:
        """Make a thing findable by its own words.

        Intention: the gap is that the tag network cannot reach it, and the
        thing's own facts are what it is about. Nothing is invented — the words
        distilled are words already in the store, which is the difference
        between describing something and making something up about it.
        """
        target = str(item.get("target") or "")
        if self.overgraph is None or not target:
            return {"did": "", "said": "there is no tag network to describe it into"}
        said = [_words(target)]
        for fact in self.store.current(subject=target):
            attr = str(fact.get("attr") or "")
            if attr and fact.get("value") is not None and attr not in SAYS_NOTHING:
                # Intention: THE VALUE, NOT THE ATTRIBUTE'S NAME. `status BUILT`
                # would put the word "status" into the layer, and every thing in
                # the store has a status — a term that describes everything
                # discriminates nothing, which is the overgraph's own warning
                # about telling "models" from "should".
                said.append(str(fact["value"]))
            elif fact.get("object") and not _machinery(fact):
                # Intention: what it POINTS AT, never the pointing. Feeding the
                # relation vocabulary in produced terms like `run-defines` and
                # `gate-contracts-depends` — phrases built out of `defines` and
                # `depends_on`, which every part in the tree carries. Measured:
                # eight of one file's twenty-four terms were that shape.
                said.append(_words(str(fact["object"])))
        covered = self.overgraph.cover(target, " ".join(said))
        return {"did": "describe", "target": target, "covered": covered,
                "terms": len(self.overgraph.terms_of(target))}

    # -- confirming ----------------------------------------------------------

    def confirm(self, item: dict, sliced: dict) -> dict:
        """Go and find out whether a half-done effect landed.

        Intention: the checkpoint illusion, answered rather than filed away. A
        step with an intent and no receipt is an effect that may or may not
        have happened, and the only way to know is to LOOK — at the file, at
        the disk, at the thing itself. The answer is written as a receipt
        either way, because "it did not happen" is as much an answer as "it
        did" and leaving it unwritten is how it stays unknown forever.
        """
        target = str(item.get("target") or "")
        key = str(item.get("item") or "").split(":", 2)[-1]
        landed, why = self._look(target)
        if self.receipts is not None and key:
            self.receipts.receipt(key, "confirm", target,
                                  "ok" if landed else "did_not_land",
                                  effect={"looked": why})
        return {"did": "confirm", "target": target, "landed": landed, "said": why}

    # Intention: one place the looking happens. A path is checked on disk
    # against the digest the write lane recorded; anything else is checked
    # against the store, which is the only other place an effect can land.
    def _look(self, target: str) -> tuple:
        if self.root is not None and target and "/" in target:
            where = self.root / target
            if where.is_file():
                digest = sha256_hex(where.read_bytes())
                expected = self._recorded_digest(target)
                if expected and expected != digest:
                    return False, f"{target} is there but the bytes are not the ones recorded"
                return True, f"{target} is there"
            return False, f"{target} is not there"
        if self.store.current(subject=target):
            return True, f"the store knows about {target}"
        return False, f"nothing about {target} landed"

    def _recorded_digest(self, target: str) -> str:
        """Intention: the digest of the last recorded write to this target; "" when none or no write record."""
        if self.writes is None:
            return ""
        versions = self.writes.versions(target)
        return str(versions[-1].get("after") or "") if versions else ""

    def research(self, item: dict, sliced: dict) -> dict:
        """Go and look up what one need asks.

        Intention: every source is checked before it counts, the bytes that
        were read are kept, and finding nothing is recorded as an answer about
        the question rather than as a silence.
        """
        need = str(item.get("target") or "")
        if self.look is None or not need:
            return {"did": "", "said": "there is nothing here to look with"}
        found = self.look.about(need)
        return {"did": "research", "target": need, "found": found["found"],
                "said": found["said"]}

    DOERS = {"describe": describe, "confirm": confirm, "research": research}


# Intention: a name read as the words in it. `warp2/gate/proof.py` is three
# words about what it is, and a thing described by everything except what it is
# called is a thing nobody will search for by name.
def _words(name: str) -> str:
    text = str(name)
    for cut in ("/", "\\", "_", ".", "::", "-"):
        text = text.replace(cut, " ")
    return " ".join(text.split())


# Intention: the same line the context slice draws. The layer's own subjects
# are not things to describe other things with.
def _machinery(fact: dict) -> bool:
    for end in (fact.get("subject"), fact.get("object")):
        if str(end or "").startswith(("point:", "phrase:", "tag:", "config:",
                                      "clause:", "watch:", "work:")):
            return True
    return False

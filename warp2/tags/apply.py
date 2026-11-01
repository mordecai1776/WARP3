# WARP2/warp2/tags/apply.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/apply.py
#  Used by   : warp2/store/store.py (after each fact — "write" and "stated"),
#              warp2/work/loop.py (after each settled unit — "use", "check"),
#              warp2/research/look.py (a finding — "research"),
#              warp2/make/stage.py (a judged stage — "make").
#  Uses      : warp2/tags/{types,rules}.py, the store's one door.
#  Description:
#    Tags applied, by code, always: when an action happens, every made tag
#    type of that action's family whose rule matches puts its tag on the
#    thing it is about (written through the store, so it is in tags like
#    everything else). What it writes is applied in rounds until nothing new
#    comes of it — the rules are layered (rules.py), so the rounds end. The
#    built-in types are applied by their own code already.
#  User intention (Andrew, 2026-09-24): "Most of all of their application
#    should be automated."
# ============================================================================
from __future__ import annotations

from warp2.tags import rules as rule_forms


class Applier:
    """The tag types, applied when their action happens."""

    def __init__(self, store, book) -> None:
        """Intention: the store it writes through and the book of types it applies."""
        self.store, self.book = store, book
        self.busy = False
        self.applied = 0

    def on(self, family: str, event: dict) -> int:
        """Intention: every matching rule of this family applied to the event's thing, in rounds; how many tags."""
        if self.busy:
            return 0
        self.busy = True
        try:
            count, events = 0, [event]
            while events:
                fresh = []
                for one in events:
                    for kind in self.book.by_family(family):
                        rule = kind["rule"]
                        if not rule_forms.matches(rule, one) or not one.get("subject"):
                            continue
                        value = rule_forms.value_of(rule, one)
                        if not value:
                            continue
                        name = rule["gives"]["attr"]
                        if self.store.current(subject=one["subject"], attr=name):
                            if self.store.current(subject=one["subject"], attr=name)[0].get("value") == value:
                                continue
                        self.store.assert_fact(one["subject"], "has", attr=name, value=value)
                        count += 1
                        # Intention: what this wrote is a write too, so rules
                        # of the write family that read it apply next round.
                        if family == "write":
                            fresh.append({"subject": one["subject"], "relation": "has",
                                          "attr": name, "value": value})
                events = fresh
            self.applied += count
            return count
        finally:
            self.busy = False

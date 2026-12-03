# WARP3/warp2/tags/tests/test_a_write_reads_its_things_tags_only_when_a_rule_asks.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/tests/test_a_write_reads_its_things_tags_only_when_a_rule_asks.py
#  Used by   : pytest (run_tests.py, CHECK_FIXES.bat).
#  Uses      : warp2/tags/{apply,types}.py, warp2/store/store.py.
#  Description:
#    BUILD_LOG 2264. Every fact written runs the "write" tag types; the applier
#    read back everything the thing stands under to know its tags, even when
#    no rule asked about tags. For a web's tag (one fact per member) that was
#    about 1.7 s an edge in assemble_webs. Proven here: a write no rule asks
#    tags about reads nothing back; a rule that asks (has_tag / lacks_tag)
#    still sees the tags and fires exactly as before.
#  User intention (Andrew, 2026-10-16): get everything in working order,
#    measured, most value for the cost first.
# ============================================================================
from __future__ import annotations


def _store(tmp_path):
    """Intention: a real store in a scratch folder."""
    from warp2.store.store import Store, store_home
    return Store(store_home(tmp_path / "state"), run="tags", view_path=tmp_path / "view.sqlite3")


class _Counted:
    """Intention: count the whole-thing reads (current(subject=...) with nothing narrower) a store is asked."""

    def __init__(self, store) -> None:
        """Intention: wrap the store's current() and count the wide reads."""
        self.store, self.wide = store, 0
        self.inner = store.current

        def current(subject=None, relation=None, obj=None, attr=None, limit=None, value=None):
            if subject is not None and relation is None and obj is None and attr is None:
                self.wide += 1
            return self.inner(subject=subject, relation=relation, obj=obj, attr=attr, limit=limit, value=value)

        store.current = current


def test_a_write_no_rule_asks_tags_about_reads_nothing_back(tmp_path):
    """Intention: an edge written to a big tag, with only rules that do not ask about tags, reads the tag back 0 times."""
    from warp2.tags.apply import Applier
    from warp2.tags.types import TypeBook
    store = _store(tmp_path)
    book = TypeBook(store.state)
    assert book.declare("is_built", "write", {"when": {"attr": "status"}, "gives": {"attr": "is_built", "value": "$value"}},
                        "Andrew", "")["made"]
    for n in range(30):
        store.assert_fact("tag:web=a", "derives", f"thing{n}")
    store.applier = Applier(store, book)
    counted = _Counted(store)
    for n in range(30, 60):
        store.assert_fact("tag:web=a", "derives", f"thing{n}")
    assert counted.wide == 0
    store.assert_fact("a.py", "has", attr="status", value="built")
    assert store.current(subject="a.py", attr="is_built")[0]["value"] == "built"
    store.close()


def test_a_rule_that_asks_about_tags_still_sees_them(tmp_path):
    """Intention: has_tag and lacks_tag rules fire exactly as before - the tags are read for them."""
    from warp2.tags.apply import Applier
    from warp2.tags.types import TypeBook
    store = _store(tmp_path)
    book = TypeBook(store.state)
    assert book.declare("sure", "write", {"when": {"attr": "status", "has_tag": "reviewed"},
                                               "gives": {"attr": "sure", "value": "yes"}}, "Andrew", "")["made"]
    assert book.declare("fresh", "write", {"when": {"attr": "status", "lacks_tag": "seen"},
                                            "gives": {"attr": "fresh", "value": "yes"}}, "Andrew", "")["made"]
    store.applier = Applier(store, book)
    store.assert_fact("a.py", "has", attr="reviewed", value="by Andrew")
    store.assert_fact("a.py", "has", attr="status", value="built")
    store.assert_fact("b.py", "has", attr="seen", value="once")
    store.assert_fact("b.py", "has", attr="status", value="built")
    assert store.current(subject="a.py", attr="sure")[0]["value"] == "yes"
    assert store.current(subject="a.py", attr="fresh")[0]["value"] == "yes"
    assert not store.current(subject="b.py", attr="sure")
    assert not store.current(subject="b.py", attr="fresh")
    store.close()

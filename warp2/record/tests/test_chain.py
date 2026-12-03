# WARP3/warp2/record/tests/test_chain.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_chain.py
#  Used by   : pytest.
#  Uses      : warp2/record/chain.py.
#  Description:
#    Holds the chain to its one promise: a changed, dropped or reordered entry
#    is found, and the report names WHERE.
#  User intention (Andrew):
#    A verification that only says "broken" is not a verification. Each test
#    here is one way a record can be falsified.
# ============================================================================
from __future__ import annotations

from warp2.record import chain


def _run(payloads):
    entries = []
    previous = chain.GENESIS
    for payload in payloads:
        entry = chain.link(payload, previous)
        entries.append(entry)
        previous = chain.head(entry)
    return entries


def test_a_clean_run_verifies_and_says_how_much_it_checked():
    entries = _run([{"verb": "open"}, {"verb": "act"}, {"verb": "close"}])
    report = chain.verify(entries)
    assert report["ok"] is True
    assert report["at"] is None
    # Intention: the count is load-bearing. "ok" over an empty file is a lie by
    # omission, and this is what lets a caller tell the two apart.
    assert report["checked"] == 3


def test_the_first_entry_is_anchored_not_left_dangling():
    entries = _run([{"verb": "open"}])
    assert entries[0][chain.PREV_FIELD] == chain.GENESIS


def test_an_altered_entry_is_named_by_index():
    entries = _run([{"verb": "open"}, {"verb": "write", "score": 900}, {"verb": "close"}])
    entries[1]["score"] = 1
    report = chain.verify(entries)
    assert report["ok"] is False
    assert report["at"] == 1
    assert report["reason"] == "altered"


def test_a_deleted_entry_breaks_the_link_at_the_gap():
    entries = _run([{"verb": "a"}, {"verb": "b"}, {"verb": "c"}])
    del entries[1]
    report = chain.verify(entries)
    assert report["ok"] is False
    # Intention: the entry that was removed cannot report itself. The break is
    # found at the one that now sits in its place.
    assert report["at"] == 1
    assert report["reason"] == "broken"


def test_reordering_two_entries_is_caught():
    entries = _run([{"verb": "a"}, {"verb": "b"}, {"verb": "c"}])
    entries[1], entries[2] = entries[2], entries[1]
    report = chain.verify(entries)
    assert report["ok"] is False
    assert report["at"] == 1


def test_re_signing_an_altered_entry_still_breaks_the_chain():
    # Intention: the attack the hash alone does not stop. Someone changes an
    # entry AND recomputes its digest. The prev links are what catch it — every
    # later entry still points at the old hash.
    entries = _run([{"verb": "a"}, {"verb": "b"}, {"verb": "c"}])
    forged = dict(entries[1])
    forged["verb"] = "forged"
    entries[1] = chain.link(
        {k: v for k, v in forged.items() if k not in (chain.HASH_FIELD,)},
        forged[chain.PREV_FIELD],
    )
    report = chain.verify(entries)
    assert report["ok"] is False
    assert report["at"] == 2
    assert report["reason"] == "broken"


def test_an_empty_sequence_is_intact_and_says_it_checked_nothing():
    report = chain.verify([])
    assert report["ok"] is True
    assert report["checked"] == 0


def test_a_line_that_is_not_an_entry_is_reported_not_skipped():
    entries = _run([{"verb": "a"}])
    entries.append("corrupt line")
    report = chain.verify(entries)
    assert report["ok"] is False
    assert report["reason"] == "not_an_entry"

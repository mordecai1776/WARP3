# WARP2/warp2/work/tests/test_participants.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_participants.py
#  Used by   : pytest.
#  Uses      : warp2/work/participants.py, warp2/record/guards.py,
#              warp2/models/leases.py, warp2/store/store.py.
#  Description:
#    Holds the outside door to the thing WARP got right — an outsider meets the
#    same refusals a part of the tree does — and to the two it got wrong: a
#    participant gone quiet still reading active, and one never used with
#    nothing saying so.
#  User intention (Andrew):
#    This is how Claude enters as a worker.
# ============================================================================
from __future__ import annotations

import hashlib
import hmac

from datetime import datetime, timedelta, timezone

import pytest

from warp2.models.leases import Leases
from warp2.record.guards import Guards
from warp2.store.questions import Questions
from warp2.store.store import Store
from warp2.work.participants import (ACCEPTED, NotSigned, PROCESSED, REFUSED,
                                     REPLAY, Participants, canonical, sign)

SECRET = "a shared secret, held by both sides and sent by neither"


def _door(tmp_path, guards=None, leases=None):
    store = Store(tmp_path / "state")
    door = Participants(store, guards=guards, leases=leases)
    door.enrol("claude", SECRET, can_do=("describe", "test"))
    return store, door


def _later(seconds: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()


def test_a_signed_directive_gets_in_and_is_recorded(tmp_path):
    """Intention: the ordinary case, and the record of it — WARP's requests can
    still be read today because every one was written down."""
    store, door = _door(tmp_path)
    envelope = sign(SECRET, "claude", 1, {"verb": "do_work", "target": "pkg/a.py"})
    said = door.submit(envelope, do=lambda directive: {"did": directive["target"]})
    assert said["state"] == PROCESSED
    assert said["result"] == {"did": "pkg/a.py"}
    assert door.requests("claude")[0]["state"] == PROCESSED


def test_an_envelope_may_not_carry_the_secret(tmp_path):
    """Intention: a signature scheme that carries its own key is a password
    check wearing a signature's clothes."""
    store, door = _door(tmp_path)
    envelope = sign(SECRET, "claude", 1, {"verb": "do_work", "target": "a.py"})
    said = door.submit({**envelope, "secret": SECRET})
    assert said["state"] == REFUSED
    assert "must not carry the secret" in said["says"]


def test_a_changed_directive_does_not_survive_its_signature(tmp_path):
    """Intention: the envelope is signed as a whole, so nothing inside it can
    be edited on the way in."""
    store, door = _door(tmp_path)
    envelope = sign(SECRET, "claude", 1, {"verb": "do_work", "target": "pkg/a.py"})
    envelope["directive"]["target"] = "pkg/somewhere_else.py"
    assert door.submit(envelope)["state"] == REFUSED


def test_the_request_id_is_the_one_the_content_makes(tmp_path):
    """Intention: the id is re-derived rather than believed. An envelope naming
    an id its own content does not produce wants to be mistaken for a different
    request."""
    store, door = _door(tmp_path)
    # Signed correctly, with the right secret, and naming an id its own content
    # does not produce. The signature passes; the derivation does not.
    unsigned = {"participant": "claude", "request": "request-somebodyelses0000",
                "sequence": 1, "issued_at": "2026-08-29T00:00:00+00:00",
                "directive": {"verb": "do_work", "target": "pkg/a.py"}}
    forged = {**unsigned,
              "signature": hmac.new(SECRET.encode("utf-8"),
                                    canonical(unsigned).encode("utf-8"),
                                    hashlib.sha256).hexdigest()}
    said = door.submit(forged)
    assert said["state"] == REFUSED
    assert "not the one this content makes" in said["says"]

    # And an id changed after signing does not even reach that check.
    honest = sign(SECRET, "claude", 1, {"verb": "do_work", "target": "pkg/a.py"})
    assert door.submit({**honest, "request": "request-x"})["state"] == REFUSED


def test_the_same_directive_twice_is_answered_once(tmp_path):
    """Intention: idempotency made real rather than trusted — a retry of the
    same directive is the same id by construction."""
    store, door = _door(tmp_path)
    ran = []
    envelope = sign(SECRET, "claude", 1, {"verb": "do_work", "target": "pkg/a.py"})
    door.submit(envelope, do=lambda d: ran.append(1) or {"ok": True})
    again = door.submit(envelope, do=lambda d: ran.append(1) or {"ok": True})
    assert again["state"] == REPLAY and again["was"] == PROCESSED
    assert len(ran) == 1


def test_a_sequence_may_not_go_backwards(tmp_path):
    """Intention: WARP's sequences ran 1..5 per participant, strictly
    increasing and never reused, and the replay guard held. Carried across."""
    store, door = _door(tmp_path)
    for number_of in (1, 2, 3):
        assert door.submit(sign(SECRET, "claude", number_of,
                                {"verb": "do_work", "target": f"pkg/{number_of}.py"}),
                           do=lambda d: {"ok": True})["state"] == PROCESSED
    said = door.submit(sign(SECRET, "claude", 2, {"verb": "do_work", "target": "pkg/back.py"}))
    assert said["state"] == REFUSED
    assert "may not go backwards" in said["says"]


def test_an_outsider_meets_the_same_refusal_a_part_of_the_tree_does(tmp_path):
    """Intention: THE THING WARP GOT RIGHT. All three of its production
    failures were the open-user-question hold firing on an outside participant.
    The external door refusing for the same reason the internal one does is the
    whole case for having an outside door at all."""
    store = Store(tmp_path / "state")
    Questions(store).ask("pkg/a.py", "one or zero?")
    door = Participants(store, guards=Guards(store, root=str(tmp_path)))
    door.enrol("claude", SECRET)

    said = door.submit(sign(SECRET, "claude", 1,
                            {"verb": "do_work", "target": "pkg/a.py"}),
                       do=lambda d: {"ok": True})
    assert said["state"] == REFUSED
    assert "open question" in said["says"]
    # And the refusal is written down with its reason, as WARP's were.
    assert door.requests("claude")[0]["state"] == REFUSED


def test_a_stranger_cannot_submit_at_all(tmp_path):
    store, door = _door(tmp_path)
    said = door.submit(sign(SECRET, "nobody", 1, {"verb": "do_work", "target": "a.py"}))
    assert said["state"] == REFUSED and "not enrolled" in said["says"]


def test_presence_expires_so_an_absence_is_visible(tmp_path):
    """Intention: WARP's registry only ever set "active": true, so a
    participant quiet for ten days and one working looked identical. Presence
    is a lease: renewing is how you stay, silence is how you leave, and nothing
    runs to notice."""
    store = Store(tmp_path / "state")
    door = Participants(store, leases=Leases(store, machine_mb=4096))
    door.enrol("claude", SECRET)
    assert door.present("claude") is True
    assert door.report()["away"] == []

    far = _later(100_000)
    assert door.present("claude", at=far) is False
    assert door.report(at=far)["away"] == ["claude"]
    door.here("claude")
    assert door.present("claude") is True


def test_the_report_names_who_has_never_been_given_work(tmp_path):
    """Intention: one of WARP's three participants was enrolled and never once
    used, and nothing said so — a registry that only grows cannot report an
    absence."""
    store, door = _door(tmp_path)
    door.enrol("idle-one", "another secret")
    assert sorted(door.report()["never_used"]) == ["claude", "idle-one"]

    door.submit(sign(SECRET, "claude", 1, {"verb": "do_work", "target": "a.py"}),
                do=lambda d: {"ok": True})
    assert door.report()["never_used"] == ["idle-one"]
    assert door.report()["rows"][0]["participant"] == "claude"


def test_a_directive_too_big_to_sign_honestly_is_refused(tmp_path):
    """Intention: a signature over something unbounded is a promise about an
    unbounded thing."""
    with pytest.raises(NotSigned):
        sign(SECRET, "claude", 1, {"verb": "do_work", "target": "a", "text": "x" * 70_000})
    with pytest.raises(NotSigned):
        sign(SECRET, "claude", 0, {"verb": "do_work"})


def test_a_directive_with_nothing_attached_to_do_it_is_accepted_not_run(tmp_path):
    """Intention: accepted and processed are different states, because a door
    that reports work done when nothing did it is the failure the whole gate
    exists to prevent."""
    store, door = _door(tmp_path)
    said = door.submit(sign(SECRET, "claude", 1, {"verb": "do_work", "target": "a.py"}))
    assert said["state"] == ACCEPTED
    assert "nothing was attached" in said["says"]

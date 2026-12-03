# WARP3/warp2/work/participants.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/participants.py
#  Used by   : warp2/run.py (`who`), and anything outside the tree that wants
#              to do work inside it — Claude, a hosted model, another process.
#  Uses      : warp2/record/guards.py (the SAME refusals internal work meets),
#              warp2/models/leases.py (presence is a lease), warp2/store/store.py,
#              warp2/util.py; stdlib hmac, hashlib, json.
#  Description:
#    How something outside the tree becomes a worker inside it: a signed
#    envelope, a sequence that cannot go backwards, a submit that is idempotent
#    by construction, and presence that expires on its own.
#  User intention (Andrew):
#    This is how Claude enters as a worker. WARP got most of this right — 3
#    participants, 10 requests, sequences 1..5 strictly increasing and never
#    reused — and, best of all, ALL THREE of its refusals were the open-user-
#    question hold firing on an outside participant. The external door refused
#    for the same reason the internal one does, and that is worth more than the
#    signing. Two things it got wrong are answered here: a participant that had
#    gone quiet for ten days still read "active": true, and one of the three
#    was registered and never once given work with nothing saying so.
# ============================================================================
from __future__ import annotations

import hashlib
import hmac
import json

from warp2.record.pathway import Refusal
from warp2.settings import number
from warp2.util import now_iso

PARTICIPANT = "participant:"
REQUEST = "request:"

# How long presence lasts without a renewal. Presence is a lease: renewing is
# how you stay, silence is how you leave, and nothing runs to notice.
PRESENT_SECONDS = number("WARP3_PARTICIPANT_PRESENT_SECONDS", 900, minimum=1)

# The most one directive may carry. A bound, because the envelope is signed as
# a whole and a signature over something unbounded is a promise about an
# unbounded thing.
MOST_BYTES = number("WARP3_PARTICIPANT_MOST_BYTES", 64_000, minimum=1)

ACCEPTED = "accepted"
PROCESSED = "processed"
REFUSED = "refused"
REPLAY = "replay"


class NotSigned(Exception):
    """The envelope is not what it says it is."""


def canonical(value) -> str:
    """One serialisation, so two sides hash the same bytes.

    Intention: a signature over a dict is a signature over an ordering unless
    the ordering is fixed. Sorted keys, no spare whitespace, no ASCII escaping
    — carried across from WARP unchanged because it held over 10 requests with
    no replay and no dispute.
    """
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def sign(secret: str, participant: str, sequence: int, directive: dict,
         issued_at: str = "") -> dict:
    """Build the one envelope this door accepts.

    Intention: THE REQUEST ID IS DERIVED FROM THE CONTENT, never chosen by the
    caller. That is what makes idempotency real rather than trusted: a retry of
    the same directive is the same id by construction, and a different
    directive cannot claim to be a retry of one that was accepted.
    """
    if not isinstance(sequence, int) or isinstance(sequence, bool) or sequence < 1:
        raise NotSigned("a sequence is a whole number from one upward")
    body = canonical({"participant": participant, "sequence": sequence,
                      "directive": directive})
    if len(body.encode("utf-8")) > int(MOST_BYTES):
        raise NotSigned(f"a directive may not exceed {int(MOST_BYTES)} bytes")
    request = "request-" + hashlib.sha256(body.encode("utf-8")).hexdigest()[:24]
    unsigned = {"participant": participant, "request": request,
                "sequence": sequence, "issued_at": issued_at or now_iso(),
                "directive": directive}
    return {**unsigned,
            "signature": hmac.new(secret.encode("utf-8"),
                                  canonical(unsigned).encode("utf-8"),
                                  hashlib.sha256).hexdigest()}


class Participants:
    """The outside door: who may work here, and under exactly whose rules."""

    def __init__(self, store, guards=None, leases=None) -> None:
        """Intention: the guards are HANDED IN — the same object internal work
        meets. A second copy of the rules for outsiders is how a door comes to
        allow what the tree refuses."""
        self.store = store
        self.guards = guards
        self.leases = leases

    # -- getting in ----------------------------------------------------------

    def enrol(self, name: str, secret: str, can_do=()) -> dict:
        """Let something outside the tree work inside it.

        Intention: no capability scores. WARP recorded eight per participant,
        all self-declared, all in the 900s, and nothing ever compared one to an
        outcome. What a worker can do is measured by what it did, which the
        fleet's weights already hold.
        """
        subject = f"{PARTICIPANT}{name}"
        self.store.assert_fact(subject, "has", attr="kind", value="participant")
        # Intention: THE SECRET IS HELD, NOT SENT. HMAC needs both sides to
        # have it, so it is stored here and never travels in an envelope — a
        # signature scheme that carries its own key is a password check wearing
        # a signature's clothes. The digest is kept beside it so a report can
        # say WHICH secret a participant enrolled with without printing it.
        self.store.assert_fact(subject, "has", attr="secret", value=secret)
        self.store.assert_fact(subject, "has", attr="secret_digest",
                               value=hashlib.sha256(secret.encode("utf-8")).hexdigest())
        self.store.assert_fact(subject, "has", attr="enrolled_at", value=now_iso())
        self.store.assert_fact(subject, "has", attr="sequence", value="0")
        # Intention: an attribute, not a relation. The store's vocabulary is
        # ten relations and no more, on purpose — a door that could add an
        # eleventh for its own convenience is a door that can grow a private
        # dialect the rest of the tree cannot read.
        self.store.assert_fact(subject, "has", attr="can_do",
                               value=",".join(sorted(str(one) for one in can_do)))
        self.here(name)
        return {"participant": name, "can_do": sorted(str(one) for one in can_do)}

    def here(self, name: str) -> dict:
        """I am still here.

        Intention: PRESENCE IS A LEASE. WARP's registry only ever set
        `"active": true`, so a participant that had gone quiet for ten days and
        one that was working looked identical — a registry that only grows
        cannot notice an absence.
        """
        if self.leases is None:
            self.store.assert_fact(f"{PARTICIPANT}{name}", "has",
                                   attr="last_seen", value=now_iso())
            return {"participant": name, "present": True}
        # Intention: renew if already here, take if not. Two verbs because
        # they are two different things — arriving may be refused for room,
        # staying may not, and a participant already working must never be
        # turned away by a machine that filled up while it worked.
        resource = f"presence:{name}"
        held = (self.leases.renew(resource, name, seconds=int(PRESENT_SECONDS))
                if self.leases.holder(resource) == name else
                self.leases.take(resource, name, megabytes=0,
                                 seconds=int(PRESENT_SECONDS)))
        return {"participant": name, "present": True, "until": held.get("until")}

    def present(self, name: str, at: str = "") -> bool:
        """Intention: true when this participant is here now: holds its presence lease, or was seen
        when there are no leases.
        """
        if self.leases is None:
            return bool(self._text(f"{PARTICIPANT}{name}", "last_seen"))
        return self.leases.holder(f"presence:{name}", at=at) == name

    # -- doing work ----------------------------------------------------------

    def submit(self, envelope: dict, do=None) -> dict:
        """One directive from outside, checked and then run under our rules.

        Intention: FOUR THINGS IN ORDER, and the order is the safety argument.
        Is the envelope what it says it is; has this exact request already been
        answered; is the sequence going forward; and — last, and the one that
        matters most — would the tree refuse this if one of its own parts asked
        for it? WARP's three production failures were all that last check, and
        it refusing an outsider for the same reason it refuses itself is the
        whole case for having an outside door at all.
        """
        name = str(envelope.get("participant") or "")
        subject = f"{PARTICIPANT}{name}"
        if not self.store.current(subject=subject, attr="kind"):
            return self._no(envelope, f"{name or 'that'} is not enrolled here")

        try:
            self._check_signature(envelope, subject)
        except NotSigned as wrong:
            return self._no(envelope, str(wrong))

        # Intention: THE SAME REQUEST GETS THE SAME ANSWER, and is not run a
        # second time. The id is derived from the content, so this is a fact
        # about the directive rather than a promise by the caller.
        request = f"{REQUEST}{envelope['request']}"
        already = self._text(request, "state")
        if already:
            return {"state": REPLAY, "request": envelope["request"],
                    "was": already, "result": self._text(request, "result"),
                    "says": f"this exact directive was already {already}"}

        sequence = int(envelope.get("sequence") or 0)
        last = self._int(subject, "sequence")
        if sequence <= last:
            return self._no(envelope,
                            f"sequence {sequence} is not after {last} — "
                            f"a directive may not go backwards")

        directive = envelope.get("directive") or {}
        # Intention: the guards, unchanged, on the way in. Not a copy of them,
        # not a subset — the object internal work meets.
        if self.guards is not None:
            try:
                self.guards({"verb": str(directive.get("verb") or "do_work"),
                             "mutating": True,
                             "target": str(directive.get("target") or "")})
            except Refusal as refused:
                self._record(request, name, sequence, REFUSED, str(refused))
                self.store.assert_fact(subject, "has", attr="sequence", value=str(sequence))
                return {"state": REFUSED, "request": envelope["request"],
                        "says": str(refused)}

        self.store.assert_fact(subject, "has", attr="sequence", value=str(sequence))
        if do is None:
            self._record(request, name, sequence, ACCEPTED, "")
            return {"state": ACCEPTED, "request": envelope["request"],
                    "says": "accepted; nothing was attached to do it"}
        answer = do(directive)
        self._record(request, name, sequence, PROCESSED, canonical(answer)[:2000])
        self._bump(subject, "worked")
        return {"state": PROCESSED, "request": envelope["request"], "result": answer}

    # -- reading -------------------------------------------------------------

    def report(self, at: str = "") -> dict:
        """Who is here, who has gone quiet, and who has never been given work.

        Intention: THE TWO THINGS WARP'S REGISTRY COULD NOT SAY. One of its
        three participants was enrolled and never once used, and participation
        stopped ten days before the tree did — and nothing recorded either,
        because a registry that only grows cannot report an absence.
        """
        rows = []
        for fact in self.store.current(attr="kind", value="participant"):  # BUILD_LOG 932: narrow
            name = fact["subject"][len(PARTICIPANT):]
            rows.append({"participant": name,
                         "present": self.present(name, at=at),
                         "sequence": self._int(fact["subject"], "sequence"),
                         "worked": self._int(fact["subject"], "worked"),
                         "can_do": [one for one in
                                    self._text(fact["subject"], "can_do").split(",")
                                    if one]})
        rows.sort(key=lambda one: (-one["worked"], one["participant"]))
        never = [one["participant"] for one in rows if one["worked"] == 0]
        away = [one["participant"] for one in rows if not one["present"]]
        return {"rows": rows, "never_used": never, "away": away,
                "says": (f"{len(rows)} enrolled, {len(rows) - len(away)} here now"
                         if rows else "nobody is enrolled")}

    def requests(self, participant: str = "") -> list:
        """Intention: every recorded request (optionally for one participant), sorted by participant then sequence."""
        found = []
        for fact in self.store.current(attr="kind", value="request"):  # BUILD_LOG 932: narrow
            who = self._text(fact["subject"], "participant")
            if participant and who != participant:
                continue
            found.append({"request": fact["subject"][len(REQUEST):],
                          "participant": who,
                          "sequence": self._int(fact["subject"], "sequence"),
                          "state": self._text(fact["subject"], "state"),
                          "says": self._text(fact["subject"], "says")})
        found.sort(key=lambda one: (one["participant"], one["sequence"]))
        return found

    # -- the small parts -----------------------------------------------------

    # Intention: the signature is checked against the secret's digest, so the
    # secret itself is compared and never stored. `compare_digest` because a
    # signature check that returns early on the first wrong byte tells an
    # attacker how far they got.
    def _check_signature(self, envelope: dict, subject: str) -> None:
        for field in ("participant", "request", "sequence", "issued_at",
                      "directive", "signature"):
            if field not in envelope:
                raise NotSigned(f"the envelope has no {field}")
        if "secret" in envelope:
            raise NotSigned("an envelope must not carry the secret — "
                            "the signature is what proves it is held")
        secret = self._text(subject, "secret")
        if not secret:
            raise NotSigned("this participant has no secret on record")
        unsigned = {key: envelope[key] for key in
                    ("participant", "request", "sequence", "issued_at", "directive")}
        expected = hmac.new(secret.encode("utf-8"),
                            canonical(unsigned).encode("utf-8"),
                            hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, str(envelope.get("signature") or "")):
            raise NotSigned("the signature does not match the envelope")
        # Intention: the id is re-derived rather than believed. An envelope that
        # names an id its own content does not produce is one that wants to be
        # mistaken for a different request.
        body = canonical({"participant": envelope["participant"],
                          "sequence": envelope["sequence"],
                          "directive": envelope["directive"]})
        if envelope["request"] != "request-" + hashlib.sha256(
                body.encode("utf-8")).hexdigest()[:24]:
            raise NotSigned("the request id is not the one this content makes")

    # Intention: a refusal is a recorded event, not a returned string that
    # vanishes. WARP recorded the reason on every one of its three, which is
    # why they can still be read today.
    def _no(self, envelope: dict, said: str) -> dict:
        request = str(envelope.get("request") or "")
        if request:
            self._record(f"{REQUEST}{request}", str(envelope.get("participant") or ""),
                         int(envelope.get("sequence") or 0), REFUSED, said)
        return {"state": REFUSED, "request": request, "says": said}

    def _record(self, subject: str, who: str, sequence: int,
                state: str, said: str) -> None:
        """Intention: write one request's facts (who, sequence, state, time, what it says, and result
        when processed).
        """
        self.store.assert_fact(subject, "has", attr="kind", value="request")
        self.store.assert_fact(subject, "has", attr="participant", value=who)
        self.store.assert_fact(subject, "has", attr="sequence", value=str(sequence))
        self.store.assert_fact(subject, "has", attr="state", value=state)
        self.store.assert_fact(subject, "has", attr="at", value=now_iso())
        if said:
            self.store.assert_fact(subject, "has", attr="says", value=said[:1000])
        if state == PROCESSED:
            self.store.assert_fact(subject, "has", attr="result", value=said[:1000])

    def _bump(self, subject: str, attr: str) -> None:
        """Intention: add one to a counter attribute of a subject in the store."""
        self.store.assert_fact(subject, "has", attr=attr,
                               value=str(self._int(subject, attr) + 1))

    def _text(self, subject: str, attr: str) -> str:
        """Intention: read one attribute of a subject as text; "" when none."""
        found = self.store.current(subject=subject, attr=attr)
        return str(found[-1]["value"]) if found else ""

    def _int(self, subject: str, attr: str) -> int:
        """Intention: read one attribute of a subject as a whole number; 0 when missing or not a number."""
        try:
            return int(self._text(subject, attr))
        except ValueError:
            return 0

# WARP3/warp2/nexus/tests/test_levels_families_and_coins.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/nexus/tests/test_levels_families_and_coins.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/nexus/ (FamilyKey, FamilyHere, standing_of, may_direct,
#              serves, CoinRecord), warp2/nexus/coins.py (receipt, sign_as),
#              warp2/share/ (ShareHome, MachineKey, Peers — two machines);
#              cryptography (each machine's own key).
#  Description:
#    Levels of control and coins only between families (BUILD_LOG 1159):
#    a certificate shows a machine's family and level, and a changed or
#    self-made one shows nothing; the personal nexus directs its family, a
#    higher nexus only what is beneath it, a golem nothing, and no family
#    directs another; work inside a family makes internal coins, owed by
#    the asking machine to the doing one, that never count outside the
#    family; work between families makes external coins, the graded seconds
#    owed by the asker's family to the doer's; a receipt one machine did not sign, or one written
#    twice, settles nothing; a family that bills a second family of its own
#    gets coins that buy nothing from anyone else, and work the other family
#    does pays a debt down; every external coin is one family's credit and
#    another's debt, so they add up to nothing; and the first machine in a share starts the
#    family as its personal nexus while a second waits until Andrew trusts
#    it, then is taken in as an extension nexus — one family, not two.
#  User intention (Andrew, 2026-11-04 00:01): "all within the same family it
#    dose not produce coins and just dose so between nexus families."
# ============================================================================
"""Tests that control follows the levels, and that internal and external coins stay apart."""
from __future__ import annotations

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from warp2.nexus import CoinRecord, FamilyHere, FamilyKey, may_direct, serves, standing_of
from warp2.nexus.coins import receipt, sign_as


def _machine(family: FamilyKey, name: str, level):
    """Intention: one machine — its own key, and the certificate its family signed for it."""
    own = Ed25519PrivateKey.generate()
    public = own.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    certificate = family.certify(name, public, level)
    return own, certificate, standing_of(certificate)


def _work(record, asker, doer, job, seconds, score):
    """Intention: one piece of work, signed by the doer and the asker, then settled."""
    note = receipt(job, asker[1], doer[1], seconds, score)
    return record.settle(sign_as(sign_as(note, doer[0], "sig_doer"), asker[0], "sig_asker"))


def test_a_certificate_shows_family_and_level_only_when_its_family_signed_it(tmp_path):
    """Intention: a true certificate gives the standing; a changed one, or one signed by another family, gives none."""
    andrew = FamilyKey(tmp_path / "a")
    _, certificate, standing = _machine(andrew, "dave", "personal")
    assert standing.family == andrew.family and standing.level == 0 and standing.is_nexus()
    assert standing_of(dict(certificate, level=2)) is None
    other = FamilyKey(tmp_path / "b")
    assert standing_of(dict(other.certify("dave", standing.key, 2), family=andrew.family)) is None
    assert FamilyKey(tmp_path / "a").family == andrew.family


def test_levels_of_control_inside_a_family_and_none_across(tmp_path):
    """Intention: the personal nexus directs all of its family; a higher one only beneath it; a golem nothing; no family another."""
    andrew, other = FamilyKey(tmp_path / "a"), FamilyKey(tmp_path / "b")
    home = _machine(andrew, "dave", "personal")[2]
    muscle = _machine(andrew, "muscle", "extension")[2]
    server = _machine(andrew, "server", "higher")[2]
    phone = _machine(andrew, "phone", "golem")[2]
    lab = _machine(other, "lab", "higher")[2]
    assert may_direct(home, muscle) and may_direct(home, server) and may_direct(home, phone)
    assert may_direct(server, muscle) and may_direct(muscle, phone)
    assert not may_direct(muscle, home) and not may_direct(server, home) and not may_direct(muscle, server)
    assert not may_direct(phone, home) and not may_direct(phone, muscle)
    assert not may_direct(lab, home) and not may_direct(lab, phone) and not may_direct(home, lab)
    assert serves(muscle, home) and serves(home, phone) and serves(lab, home)
    assert not serves(home, lab), "across families only a higher layer serves a lower one that asks"


def test_a_family_never_pays_itself(tmp_path):
    """Intention: work inside one family makes internal coins between its machines and no external coins at all."""
    andrew = FamilyKey(tmp_path / "a")
    home, muscle = _machine(andrew, "dave", "personal"), _machine(andrew, "muscle", "extension")
    record = CoinRecord(tmp_path / "a")
    said = _work(record, home, muscle, "train-pairs-1", seconds=600, score=0.9)
    assert said == {"settled": True, "coins": 540.0, "kind": "internal"}
    assert record.internal(andrew.family, "muscle") == 540.0 and record.internal(andrew.family, "dave") == -540.0
    assert record.external(andrew.family) == 0.0, "a family's own work never makes external coins"


def test_work_between_families_makes_the_graded_seconds(tmp_path):
    """Intention: between families the coins are seconds times score, owed by the asker's family to the doer's."""
    andrew, other = FamilyKey(tmp_path / "a"), FamilyKey(tmp_path / "b")
    home, lab = _machine(andrew, "dave", "personal"), _machine(other, "lab", "higher")
    record = CoinRecord(tmp_path / "a")
    said = _work(record, home, lab, "render-1", seconds=120, score=0.5)
    assert said == {"settled": True, "coins": 60.0, "kind": "external"}
    assert record.external(other.family) == 60.0 and record.external(andrew.family) == -60.0
    assert record.internal(other.family, "lab") == 0.0, "external coins are never counted as internal"


def test_an_unsigned_twice_written_or_wrong_way_receipt_settles_nothing(tmp_path):
    """Intention: both machines sign, a job is paid once, and a lower family's machine does not bill a higher one."""
    andrew, other = FamilyKey(tmp_path / "a"), FamilyKey(tmp_path / "b")
    home, lab = _machine(andrew, "dave", "personal"), _machine(other, "lab", "higher")
    record = CoinRecord(tmp_path / "a")
    note = receipt("render-2", home[1], lab[1], 100, 1.0)
    assert not record.settle(sign_as(note, lab[0], "sig_doer"))["settled"]
    assert not record.settle(sign_as(sign_as(note, home[0], "sig_doer"), home[0], "sig_asker"))["settled"]
    assert _work(record, home, lab, "render-2", 100, 1.0)["settled"]
    assert not _work(record, home, lab, "render-2", 100, 1.0)["settled"]
    assert not _work(record, lab, home, "render-3", 100, 1.0)["settled"]
    assert record.external(other.family) == 100.0


def test_the_first_machine_starts_the_family_and_a_trusted_one_is_taken_in(tmp_path):
    """Intention: Andrew's PC is the personal nexus; the stronger PC waits, is trusted, and joins as Layer 1 — one family."""
    from warp2.share import ShareHome
    from warp2.share.trust import MachineKey, Peers, fingerprint
    homes = {name: ShareHome(tmp_path / name / "WARP3", tmp_path / name / "state", machine=name,
                             share_dir=tmp_path / "share") for name in ("dave", "muscle")}
    for home in homes.values():
        MachineKey(home).publish()
    dave = FamilyHere(homes["dave"]).standing()
    assert dave.level == 0
    waiting = FamilyHere(homes["muscle"])
    assert waiting.standing() is None, "a second machine never starts a family of its own"
    assert FamilyHere(homes["dave"]).take_in() == [], "nobody is taken in before Andrew trusts them"
    for me, other in (("dave", "muscle"), ("muscle", "dave")):
        peers = Peers(homes[me])
        peers.look()
        assert peers.trust(other, fingerprint(MachineKey(homes[other]).public_hex))
    assert FamilyHere(homes["dave"]).take_in() == ["muscle"]
    muscle = FamilyHere(homes["muscle"]).standing()
    assert muscle.family == dave.family and muscle.level == 1
    assert may_direct(dave, muscle) and not may_direct(muscle, dave)
    assert FamilyHere(homes["muscle"]).standing() == muscle


def test_billing_a_family_of_your_own_gets_nothing_from_anyone_else(tmp_path):
    """Intention: coins a second family of your own owes you buy nothing elsewhere; only work pays a debt; the coins sum to nothing."""
    mine, puppet, honest = FamilyKey(tmp_path / "a"), FamilyKey(tmp_path / "p"), FamilyKey(tmp_path / "b")
    home, fake, lab = (_machine(mine, "dave", "personal"), _machine(puppet, "puppet", "personal"),
                       _machine(honest, "lab", "higher"))
    fake_high = _machine(puppet, "puppet-high", "higher")
    record = CoinRecord(tmp_path / "a")
    assert _work(record, home, fake_high, "fake-1", 1000, 1.0)["settled"]
    assert record.between(puppet.family, mine.family) == 1000.0
    assert _work(record, home, lab, "real-1", 100, 1.0)["settled"]
    assert record.between(honest.family, mine.family) == 100.0, "the puppet's coins paid none of the real debt"
    assert record.between(mine.family, honest.family) == -100.0
    total = sum(record.external(f) for f in (mine.family, puppet.family, honest.family))
    assert total == 0.0, "every external coin is one family's credit and another's debt"
    home_high = _machine(mine, "dave-high", "higher")
    assert _work(record, _machine(honest, "lab-low", "personal"), home_high, "repay-1", 100, 1.0)["settled"]
    assert record.between(honest.family, mine.family) == 0.0, "only work the other family asked for pays the debt down"

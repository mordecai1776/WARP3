# WARP2/projects/behemoth_eye/eye/tests/test_the_gap_finder_reads_the_relations_once.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_the_gap_finder_reads_the_relations_once.py
#  Used by   : pytest; WARP2/CHECK_FIXES.bat.
#  Uses      : eye/relations/mixes.py (between, between_each, signed_cov),
#              eye/relations/gram.py (Gram), eye/growth/gaps.py (find_gaps),
#              the Eye; torch.
#  Description:
#    The gap finder scores every found pair against every other pair, and
#    part of the score is how the two go together in the relation sums.
#    It used to rebuild the whole covariance of the sums for every two
#    pairs; one train_eye turn on the PC spent about 8 of its 19 minutes
#    there (state/diagnostics/late_train_eye_1793942998.txt, 2026-11-06).
#    These tests hold that (1) `between_each` gives exactly what `between`
#    gives for every two names, and (2) one search reads the sums once,
#    and still picks the same merge for every found pair.
#  User intention (Andrew, 2026-10-16): fix what is slow, keep what it
#    does; (2026-09-27) "make sure all eye networks are always trying to
#    murge into one. but always keep networks for each concept".
# ============================================================================
"""The gap finder reads the relation sums once per search, and gets the same answers."""
from __future__ import annotations

import inspect
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.growth import gaps as gaps_module  # noqa: E402
from behemoth_eye.eye.relations import mixes  # noqa: E402
from behemoth_eye.eye.relations.gram import Gram  # noqa: E402


def _gram() -> Gram:
    """Intention: sums over looks where some names go together, some opposite, one never moves."""
    torch.manual_seed(3)
    gram = Gram()
    names = ["a", "b", "c", "d", "still"]
    for _ in range(30):
        base = torch.rand(16) * 2 - 1
        rows = torch.stack([base, (0.7 * base + 0.3 * (torch.rand(16) * 2 - 1)).clamp(-1, 1),
                            (-base + 0.1 * torch.rand(16)).clamp(-1, 1), torch.rand(16) * 2 - 1,
                            torch.zeros(16)])
        gram.add(names, rows)
    return gram


def test_between_each_is_between_for_every_two_names():
    gram = _gram()
    each = mixes.between_each(gram)
    for a in gram.names:
        for b in gram.names:
            if a == b:
                continue
            want = mixes.between(gram, {a: 1.0}, {b: 1.0})
            got = float(each[gram.index[a], gram.index[b]])
            assert abs(got - want) < 1e-9, (a, b, got, want)
    print("\n  [OK] every two names read at once agree with between, the still one reads 0")


def _eye_with_found_pairs() -> Eye:
    """Intention: two concepts a person gave and four found pairs, all seen together in the relation sums."""
    eye = Eye(slots=4, device="cpu")
    eye.define("bright", "a lot of light", "Andrew")
    eye.define("dark", "little light", "Andrew")
    found = [eye.concepts.add_hidden([f"piece {k}"]).name for k in range(4)]
    for name in found:
        eye.concept_activation.join(name)
    torch.manual_seed(5)
    for _ in range(40):
        light = torch.rand(20) * 2 - 1
        seen = {"bright": light, "dark": (-light).clamp(-1, 1)}
        for k, name in enumerate(found):
            seen[name] = (light * (1 if k % 2 == 0 else -1) + (torch.rand(20) * 2 - 1) * 0.3 * (k + 1)).clamp(-1, 1)
        eye.concept_relations.saw(seen)
    return eye


def _merge_choice_by_between(eye) -> dict:
    """Intention: the merge each found pair would choose, read pair by pair with `between` (the old way)."""
    gram = eye.concept_relations.own if eye.concept_relations.own.names else eye.concept_relations.train
    out = {}
    for name, pair in eye.concepts.pairs.items():
        if pair.kind not in gaps_module.FOUND_KINDS:
            continue
        best, best_score = None, -float("inf")
        for other, other_pair in eye.concepts.pairs.items():
            if other == name:
                continue
            score = 10.0 if other_pair.kind == "concept" else 0.0
            key = (name, other) if (name, other) in eye.together else (other, name)
            score += float(eye.together.get(key, 0))
            if name in gram.index and other in gram.index:
                score += float(mixes.between(gram, {name: 1.0}, {other: 1.0})) * 5.0
            if score > best_score:
                best, best_score = other, score
        out[name] = best
    return out


def test_one_search_reads_the_relation_sums_once_and_merges_the_same(monkeypatch):
    eye = _eye_with_found_pairs()
    want = _merge_choice_by_between(eye)
    real = mixes.signed_cov
    reads = []

    def counted(gram):
        callers = [f.function for f in inspect.stack()[1:4]]
        if "find_gaps" in callers:
            reads.append(callers)
        return real(gram)

    monkeypatch.setattr(mixes, "signed_cov", counted)
    found = gaps_module.find_gaps(eye)
    assert len(reads) == 1, f"the gap finder read the relation sums {len(reads)} times in one search"
    merges = {g["names"][0]: g["names"][1] for g in found if g["kind"] == "merge"}
    for name, target in merges.items():
        assert want[name] == target, (name, target, want[name])
    print(f"\n  [OK] one read of the sums for {len(want)} found pairs; merges {merges}")

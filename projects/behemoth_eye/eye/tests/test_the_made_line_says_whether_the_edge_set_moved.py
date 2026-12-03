# Pathway: projects/behemoth_eye/eye/tests/test_the_made_line_says_whether_the_edge_set_moved.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: eye/edge_set_digest.py (EdgeSet), eye/concept_web_parts.py (WebParts), eye/concept_web_key.py (KeptWeb);
#   json, pathlib.
# Description: BUILD_LOG 2228 (Grok 747 via Muse 2299: input-move is not output-move). A save that makes the concept
#   web keeps the digest of its edge set (which edges are drawn, which stand; not their values) with the key, and the
#   receipt's line says "edge_set": before, after, moved. Fails on the old code: no edge_set_digest module, WebParts
#   had no edge_set, KeptWeb had no edges and no receipt carried edge_set.
# User intention: Andrew, 2026-10-25: say what you SEE vs what was inferred.
"""Intention: a made web's receipt says whether its edges moved, not only its inputs."""
import json
from pathlib import Path

from projects.behemoth_eye.eye.concept_web_key import KeptWeb
from projects.behemoth_eye.eye.concept_web_parts import WebParts
from projects.behemoth_eye.eye.edge_set_digest import EdgeSet

EDGES = [{"source": "a", "target": "b", "side": "concepts", "value": 0.5, "stands": True},
         {"source": "b", "target": "c", "side": "concepts", "value": 0.2, "stands": False},
         {"source": "task: x", "target": "a", "side": "task_use", "value": 1.0, "stands": True}]


def digest_of(edges) -> str:
    """Intention: the digest of a list of edges."""
    taking = EdgeSet()
    for edge in edges:
        taking.add(edge)
    return taking.digest()


def test_the_same_set_in_any_order_or_with_other_values_is_the_same_digest():
    again = [dict(e, value=e["value"] + 0.1) for e in reversed(EDGES)]
    assert digest_of(EDGES) == digest_of(again)
    assert digest_of(EDGES).startswith("3:")


def test_an_edge_that_stops_standing_or_goes_moves_the_digest():
    flipped = [dict(EDGES[0], stands=False)] + EDGES[1:]
    assert digest_of(flipped) != digest_of(EDGES)
    assert digest_of(EDGES[:2]) != digest_of(EDGES)


class Drawn(WebParts):
    """WebParts over fixed edges, counting how often they are drawn."""

    def __init__(self) -> None:
        super().__init__(eye=None)
        self.passes = 0

    def _drawn(self):
        self.passes += 1
        yield from EDGES


def test_the_web_takes_its_edge_set_on_the_first_full_pass_only():
    parts = Drawn()
    assert parts.edge_set is None
    first = list(parts.edges())
    assert parts.edge_set == digest_of(EDGES)
    held = parts.edge_set
    assert list(parts.edges()) == first and parts.edge_set == held and parts.passes == 2


def lines(home: Path):
    return [json.loads(x) for x in (home / "save_keys.jsonl").read_text(encoding="utf-8").splitlines()]


def test_the_made_line_carries_edge_set_before_after_and_moved(tmp_path: Path):
    web = tmp_path / "concept_web.json"
    web.write_bytes(b"{}")
    kept = KeptWeb(web)
    action, reason = kept.decide("k1")
    kept.edges = "3:aa"
    kept.mark("k1", moved=True)
    kept.receipt("k1", action, reason, True)
    kept = KeptWeb(web)
    action, reason = kept.decide("k1")
    kept.left_alone()
    kept.receipt("k1", action, reason, None)
    kept = KeptWeb(web)
    action, reason = kept.decide("k2")
    kept.edges = "3:aa"
    kept.mark("k2", moved=True)
    kept.receipt("k2", action, reason, True)
    kept = KeptWeb(web)
    action, reason = kept.decide("k3")
    kept.edges = "2:bb"
    kept.mark("k3", moved=True)
    kept.receipt("k3", action, reason, True)
    got = lines(tmp_path)
    assert got[0]["edge_set"] == {"before": None, "after": "3:aa", "moved": None}
    assert "edge_set" not in got[1]
    assert got[2]["edge_set"] == {"before": "3:aa", "after": "3:aa", "moved": False}
    assert got[3]["edge_set"] == {"before": "3:aa", "after": "2:bb", "moved": True}
    assert json.loads((tmp_path / "concept_web.json.key.json").read_text())["edges"] == "2:bb"


def test_a_make_without_a_digest_carries_the_last_one_on(tmp_path: Path):
    web = tmp_path / "concept_web.json"
    web.write_bytes(b"{}")
    kept = KeptWeb(web)
    kept.decide("k1")
    kept.edges = "3:aa"
    kept.mark("k1", moved=True)
    kept = KeptWeb(web)
    kept.decide("k2")
    kept.mark("k2", moved=True)
    assert json.loads((tmp_path / "concept_web.json.key.json").read_text())["edges"] == "3:aa"


def test_the_save_hands_the_made_webs_edge_set_to_the_kept_web_before_mark():
    source = (Path(__file__).resolve().parents[1] / "warp_eye.py").read_text(encoding="utf-8")
    at = source.index('kept = KeptWeb(self.home / "concept_web.json")')
    below = source[at:at + 2600]
    assert 'self._json_if_changed("concept_web.json", WebParts(self.eye).sections())' in below
    assert below.index("self.eye.made_edge_set = None") < below.index('WebParts(self.eye).sections()')
    assert below.index('kept.edges = getattr(self.eye, "made_edge_set", None)') < below.index("kept.mark(key")


class Eye:
    """A stand-in Eye: only what the web hands it."""


def test_the_web_hands_its_edge_set_to_the_eye_it_was_made_from():
    parts = Drawn()
    parts.eye = Eye()
    list(parts.edges())
    assert parts.eye.made_edge_set == digest_of(EDGES)

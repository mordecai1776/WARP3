# WARP2/warp2/seed/tests/test_three_ways_to_start_from_a_seed.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/seed/tests/test_three_ways_to_start_from_a_seed.py
#  Used by   : pytest.
#  Uses      : warp2/seed/{grow,card,parts,ways,start,bloom}.py, warp2/share/{home,trust}.py.
#  Description:
#    A grown seed carries its maker's signed card; a start checks it and takes
#    one of three ways: your own (no tie), building on the maker (one tie,
#    only on the maker's fingerprint), or something different (the parts
#    chosen and what they need). A changed file or a changed card unpacks
#    nothing. The family line carries on into the next seed.
#  User intention (Andrew, 2026-11-09 01:40): "an adaptive system that can
#    accommodate a person just wanting to start their own, a person wanting to
#    build off of something else, or a person wanting to build something
#    different ... Clean, adaptive, smooth, modular." (BUILD_LOG 1467.)
# ============================================================================
from __future__ import annotations

import json
import zipfile

import pytest

from warp2.record.kept_file import read_kept
from warp2.seed.grow import SeedGrower
from warp2.seed.parts import Parts, imported_parts
from warp2.seed.start import Refused, Start, listing
from warp2.share.home import ShareHome
from warp2.share.trust import TRUSTED, Peers


def _tree(root):
    """Intention: a small warp - a core that needs one part, and parts that need others."""
    files = {"warp2/__init__.py": "", "warp2/main.py": "import projects.alpha.x\n",
             "projects/alpha/x.py": "VALUE = 1\n", "projects/beta/y.py": "from projects.gamma import z\n",
             "projects/gamma/z.py": "Z = 2\n", "projects/delta/w.py": "W = 3\n", "pyproject.toml": "[project]\n"}
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


@pytest.fixture
def seed(tmp_path, monkeypatch):
    """Intention: a seed grown by a maker whose share folder is the test's own."""
    monkeypatch.delenv("WARP2_SHARE_DIR", raising=False)
    maker = _tree(tmp_path / "maker" / "WARP2")
    state = maker / "state"
    said = SeedGrower(maker, state, slicer=lambda eye, out: {"exported": False, "why": "no eye"}).turn()
    return {"zip": state / "seed" / "warp_seed.zip", "said": said, "state": state, "maker": maker,
            "fingerprint": said["maker_fingerprint"]}


def test_parts_and_what_they_need_are_read_from_the_imports():
    """Intention: the core always comes with what it needs; a chosen part brings its own needs; an unknown part is said."""
    assert imported_parts("import projects.alpha.x\nfrom projects.beta import y\nfrom . import z\n") == {"alpha", "beta"}
    parts = Parts({"warp2/a.py": b"import projects.alpha", "projects/alpha/x.py": b"", "projects/beta/y.py":
                   b"from projects.gamma import z", "projects/gamma/z.py": b"", "projects/delta/w.py": b""})
    assert parts.closed([]) == ["core", "alpha"]
    assert parts.closed(["beta"]) == ["core", "alpha", "beta", "gamma"]
    with pytest.raises(ValueError):
        parts.closed(["nope"])
    bare = Parts({"warp2/a.py": b"import layers.deep\nimport json", "projects/adaptive/src/layers/__init__.py": b"",
                  "projects/adaptive/src/layers/deep.py": b"", "projects/other/json.py": b""})
    assert bare.closed([]) == ["core", "adaptive"]


def test_a_grown_seed_carries_its_makers_signed_card(seed):
    """Intention: the card names the maker and its fingerprint, the share folder and the parts; the record says the fingerprint."""
    assert seed["said"]["card"] == "signed" and seed["said"]["light_eye"]["why"] == "no eye.pt yet"
    card = json.loads(zipfile.ZipFile(seed["zip"]).read("seed_card.json"))
    assert card["maker"]["fingerprint"] == seed["fingerprint"] and card["parts"]["beta"] == ["gamma"]
    assert card["share"]["folder"].endswith("WARP2_SHARE") and "key" in card["maker"] and "private" not in str(card)
    assert "Maker's fingerprint: " + seed["fingerprint"] in listing(seed["zip"])
    assert "The core always comes, with: alpha\n" in listing(seed["zip"])


def test_start_your_own_takes_everything_and_ties_nothing(seed, tmp_path):
    """Intention: every part; no peer trusted; where it came from kept as history."""
    got = Start(seed["zip"], tmp_path / "mine", "own", name="Mine").run()
    assert got["way"] == "own" and got["tied"] == {"tied": False}
    assert got["parts"] == ["core", "alpha", "beta", "delta", "gamma"]
    assert (tmp_path / "mine" / "projects" / "delta" / "w.py").is_file()
    start = read_kept(tmp_path / "mine" / "state" / "seed" / "start.json", {})
    assert start["from"]["fingerprint"] == seed["fingerprint"] and start["name"] == "Mine"
    assert Peers(ShareHome(tmp_path / "mine", tmp_path / "mine" / "state")).known == {}


def test_building_on_the_maker_ties_one_link_only_on_its_fingerprint(seed, tmp_path):
    """Intention: a wrong fingerprint ties nothing; the right one trusts the maker, keeps its folder and offers this key back."""
    with pytest.raises(Refused):
        Start(seed["zip"], tmp_path / "wrong", "build_on", fingerprint_said="0000-0000").run()
    got = Start(seed["zip"], tmp_path / "on", "build_on", fingerprint_said=seed["fingerprint"].upper()).run()
    home = ShareHome(tmp_path / "on", tmp_path / "on" / "state")
    maker = got["tied"]["maker"]
    assert Peers(home).known[maker]["state"] == TRUSTED and len(Peers(home).known) == 1
    assert home.dir == tmp_path / "maker" / "WARP2_SHARE"
    assert (home.own_feed() / "key.pub").is_file() and home.machine != maker


def test_building_something_different_takes_the_parts_chosen_and_their_needs(seed, tmp_path):
    """Intention: the core and what it needs, the chosen part and what it needs - and nothing else."""
    got = Start(seed["zip"], tmp_path / "branch", "different", chosen=["beta"]).run()
    assert got["parts"] == ["core", "alpha", "beta", "gamma"] and got["tied"] == {"tied": False}
    assert not (tmp_path / "branch" / "projects" / "delta").exists()
    with pytest.raises(Refused):
        Start(seed["zip"], tmp_path / "bad", "different", chosen=["nope"]).run()


def test_a_changed_file_or_a_changed_card_unpacks_nothing(seed, tmp_path):
    """Intention: the manifest and the maker's signature are checked before anything is written."""
    for change in ("file", "card"):
        bent = tmp_path / f"bent_{change}.zip"
        with zipfile.ZipFile(seed["zip"]) as src, zipfile.ZipFile(bent, "w") as out:
            for item in src.namelist():
                data = src.read(item)
                if change == "file" and item == "projects/alpha/x.py":
                    data = b"VALUE = 666\n"
                if change == "card" and item == "seed_card.json":
                    card = json.loads(data)
                    card["share"]["folder"] = "somewhere else"
                    data = json.dumps(card).encode("utf-8")
                out.writestr(item, data)
        with pytest.raises(Refused):
            Start(bent, tmp_path / f"out_{change}", "own").run()
        assert not (tmp_path / f"out_{change}").exists()


def test_the_family_line_carries_into_the_next_seed(seed, tmp_path, monkeypatch):
    """Intention: a warp started from a seed grows seeds whose line names where it came from."""
    Start(seed["zip"], tmp_path / "child", "different", chosen=["delta"]).run()
    child = tmp_path / "child"
    said = SeedGrower(child, child / "state", slicer=lambda eye, out: {"exported": False}).turn()
    card = json.loads(zipfile.ZipFile(said["zip"]).read("seed_card.json"))
    assert [(a["fingerprint"], a["way"]) for a in card["line"]] == [(seed["fingerprint"], "different")]
    assert card["maker"]["fingerprint"] != seed["fingerprint"]


def test_an_eye_that_cannot_be_read_says_why_for_torch_and_for_json(tmp_path):
    """Intention (BUILD_LOG 1468): a failed Light Eye slice names torch's reason, not only the JSON try's."""
    from warp2.seed.bloom import export_light_eye_slice
    eye = tmp_path / "eye.pt"
    eye.write_bytes(b"\x80not a checkpoint")
    said = export_light_eye_slice(eye, tmp_path / "light.pt")
    assert said["exported"] is False and said["why"].startswith("torch could not read it (") and "JSON" in said["why"]


def test_the_eye_code_is_on_the_path_when_the_slice_is_cut(tmp_path):
    """Intention (BUILD_LOG 1469): the projects' src/ folders are importable when torch reads the Eye's file."""
    import sys
    root = _tree(tmp_path / "W")
    (root / "projects" / "alpha" / "src" / "layers_here").mkdir(parents=True)
    (root / "state" / "models" / "eye").mkdir(parents=True)
    (root / "state" / "models" / "eye" / "eye.pt").write_bytes(b"x")
    seen = []
    SeedGrower(root, root / "state", slicer=lambda eye, out: seen.append(list(sys.path)) or {"exported": False}).turn()
    assert str(root / "projects" / "alpha" / "src") in seen[0]

# WARP3/warp2/models/tests/test_the_house_cycles_through_models_of_its_own.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_the_house_cycles_through_models_of_its_own.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/models/lifecycle/{house_scout,tend,roster_edit}.py.
#  Description:
#    While only internal models are used the fleet used to do nothing at all:
#    tend.turn() said "only internal models are used" and stopped, because
#    enlisting and pulling both mean Ollama. It now runs the HOUSE cycle - a
#    repository the house itself could run, found on the Hub and judged by the
#    layer (no layer can be bigger than the shard that holds it), fetched into
#    the house's own store, kept in its small form, and only then added to the
#    roster as a candidate tried on every kind of work.
#  User intention (Andrew, 2026-12-17 20:14): "We should have the ability to
#    run models from the warp itself instead of Ollama, and that should be
#    cycling through models." 20:47: "judge by the layer."
# ============================================================================
from __future__ import annotations

import types

from warp2.models.lifecycle.house_scout import HouseScout, house_name

GB = 2 ** 30

# Intention: one page of search results, as the Hub gives them.
PAGE = [{"id": "good/Open-8B", "tags": ["license:apache-2.0"], "downloads": 900},
        {"id": "shut/Closed-8B", "tags": ["license:other"], "downloads": 5000},
        {"id": "huge/Giant-70B", "tags": ["license:mit"], "downloads": 4000},
        {"id": "wide/Spread-9B", "tags": ["license:mit"], "downloads": 3000}]

# Intention: each repository's files, as the tree endpoint gives them.
TREES = {
    "good/Open-8B": [{"path": "config.json", "size": 900},
                     {"path": "model-00001-of-00002.safetensors", "lfs": {"size": 3 * GB}},
                     {"path": "model-00002-of-00002.safetensors", "lfs": {"size": 2 * GB}}],
    "shut/Closed-8B": [{"path": "model.safetensors", "lfs": {"size": 2 * GB}}],
    # one shard bigger than the room: a layer inside it might not fit, so it is passed over
    "huge/Giant-70B": [{"path": "model-00001-of-00002.safetensors", "lfs": {"size": 20 * GB}},
                       {"path": "model-00002-of-00002.safetensors", "lfs": {"size": 20 * GB}}],
    # every shard small, but the whole download is larger than the disk
    "wide/Spread-9B": [{"path": f"model-{n:05d}-of-00100.safetensors", "lfs": {"size": 2 * GB}}
                       for n in range(1, 101)],
}


# Intention: the model type each repository's own config.json names.
KINDS = {"good/Open-8B": "a_kind_this_tree_knows", "shut/Closed-8B": "a_kind_this_tree_knows",
         "huge/Giant-70B": "a_kind_this_tree_knows", "wide/Spread-9B": "a_kind_this_tree_knows"}


def _hub(asked=None):
    """Intention: a Hub that answers the search with PAGE and each tree from TREES, remembering what was asked."""
    def get(url):
        """Intention: the one answer this Hub gives for a search or a tree, and nothing else."""
        if asked is not None:
            asked.append(url)
        if "/tree/main" in url:
            repo = url.split("/api/models/", 1)[1].split("/tree/main", 1)[0]
            return TREES.get(repo, [])
        if "/api/models?" in url:
            return PAGE
        if url.endswith("/resolve/main/config.json"):
            repo = url.split("huggingface.co/", 1)[1].split("/resolve/", 1)[0]
            return {"model_type": KINDS.get(repo, "a_kind_this_tree_knows")}
        return {}
    return get


def _scout(asked=None):
    """Intention: a scout on the stand-in Hub that knows the stand-in architecture (the real one asks the
    installed transformers, which knows nothing of these made-up names)."""
    scout = HouseScout(get=_hub(asked))
    scout.known_here = staticmethod(lambda kind: kind == "a_kind_this_tree_knows")
    return scout


def test_a_repository_whose_architecture_this_tree_cannot_load_is_never_found():
    """Intention: found the hard way - Qwen3.5-9B was downloaded whole, 18 GB, then refused with "Transformers
    does not recognize this architecture". One read of config.json before the download answers that."""
    scout = HouseScout(get=_hub())
    scout.known_here = staticmethod(lambda kind: False)
    assert scout.find("instruct", layer_room=40 * GB, disk_free=500 * GB, known=set(), most=4) == []
    assert HouseScout(get=_hub()).kind_of("good/Open-8B") == "a_kind_this_tree_knows"


def test_a_repository_is_taken_only_when_every_layer_fits_the_room():
    """Intention: judged by the biggest shard - no layer can be bigger than the shard that holds it."""
    found = _scout().find("instruct", layer_room=4 * GB, disk_free=50 * GB, known=set(), most=4)
    assert [row["name"] for row in found] == ["open-8b"]
    # the weights alone are sized: a config of 900 bytes is not part of what has to fit anywhere
    assert found[0]["biggest"] == 3 * GB and found[0]["bytes"] == 5 * GB
    assert found[0]["taken"] == ["*.safetensors"] and found[0]["licence"] == "apache-2.0"


def test_a_licence_the_fetcher_would_refuse_is_never_found():
    """Intention: nothing is found that the door would turn away - the same frozen set decides both."""
    found = _scout().find("instruct", layer_room=40 * GB, disk_free=500 * GB, known=set(), most=4)
    assert "closed-8b" not in [row["name"] for row in found]
    assert "giant-70b" in [row["name"] for row in found]


def test_a_whole_download_bigger_than_the_disk_is_passed_over():
    """Intention: the one place a whole model does have to fit is the disk."""
    found = _scout().find("instruct", layer_room=4 * GB, disk_free=10 * GB, known=set(), most=4)
    assert [row["name"] for row in found] == ["open-8b"]


def test_a_model_already_known_is_not_found_again():
    """Intention: the ledger, the roster and the cold store are all "already tried"."""
    found = _scout().find("instruct", layer_room=4 * GB, disk_free=50 * GB, known={"open-8b"}, most=4)
    assert found == []


def test_a_repository_name_becomes_a_plain_folder_name():
    """Intention: a folder name with nothing in it that a path cannot hold."""
    assert house_name("Qwen/Qwen3.5-9B") == "qwen3.5-9b"
    assert house_name("odd/name with spaces!") == "name-with-spaces"


def _tending(tmp_path, scout):
    """Intention: a Tending over a root that uses only internal models, with its slow half never started."""
    from warp2.models.lifecycle.tend import Tending
    from warp2.record.kept_file import write_kept
    write_kept(tmp_path / "models.json", {"internal_only": True, "models": [
        {"name": "qwen3-1.7b", "how": "house", "path": str(tmp_path / "held" / "qwen3-1.7b"),
         "kinds": ["build"], "enabled": True}]})
    tend = Tending(tmp_path, tmp_path / "state",
                   fleet=types.SimpleNamespace(names=lambda: ["qwen3-1.7b"], standing=lambda kind: []),
                   house_scout=scout)
    tend._job = lambda: {}
    tend._retire_one = lambda: {}
    tend._budget_bytes = lambda: 7 * GB
    started = {}
    tend._start = lambda job: started.update(job) or job
    return tend, started


def test_the_turn_fetches_one_model_into_the_house(tmp_path, monkeypatch):
    """Intention: the whole way through - the house scout is asked, and the slow half is started with the
    repository, the folder it goes in, and the weight patterns the fetcher is to ask for."""
    from warp2.models.lifecycle import cold
    monkeypatch.setattr(cold, "ColdStore", lambda *a, **k: types.SimpleNamespace(names=lambda: set()))
    tend, started = _tending(tmp_path, _scout())
    said = tend.turn()
    assert said["did"] == "fetching" and said["model"] == "open-8b" and said["repo"] == "good/Open-8B"
    assert started["do"] == "fetch_house" and started["taken"] == ["*.safetensors"]
    assert started["folder"].endswith("open-8b") and started["state"] == str(tmp_path / "state")


def test_a_fetched_model_joins_the_roster_as_a_house_candidate(tmp_path):
    """Intention: the roster is written by the parent when the fetch ENDED fetched - never by the child, so a
    half download is never a model the fleet tries."""
    tend, _ = _tending(tmp_path, _scout())
    job = {"do": "fetch_house", "name": "open-8b", "folder": str(tmp_path / "held" / "open-8b"),
           "found": {"repo": "good/Open-8B", "licence": "apache-2.0", "downloads": 900,
                     "bytes": 5 * GB, "biggest": 3 * GB}, "status": str(tmp_path / "nothing.jsonl")}
    said = tend._finish(job, {"ended": "fetched", "said": "12 files, 5 GB, 2 kept small"})
    assert said["did"] == "enlisted" and said["how"] == "house"
    from warp2.record.kept_file import read_kept
    rows = read_kept(tmp_path / "models.json", {})["models"]
    added = [r for r in rows if r["name"] == "open-8b"]
    assert added and added[0]["how"] == "house" and added[0]["role"] == "candidate"
    assert "every layer fits the room" in added[0]["note"]


def test_a_fetch_that_did_not_end_fetched_adds_nothing(tmp_path):
    """Intention: a refused or failed fetch leaves the roster alone."""
    tend, _ = _tending(tmp_path, _scout())
    job = {"do": "fetch_house", "name": "open-8b", "folder": str(tmp_path / "held" / "open-8b"),
           "found": {}, "status": str(tmp_path / "nothing.jsonl")}
    tend._finish(job, {"ended": "refused", "said": "licence 'other' is not one that lets it be used here"})
    from warp2.record.kept_file import read_kept
    rows = read_kept(tmp_path / "models.json", {})["models"]
    assert [r for r in rows if r["name"] == "open-8b"] == []

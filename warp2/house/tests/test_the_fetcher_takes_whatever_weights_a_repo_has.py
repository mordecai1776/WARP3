# WARP3/warp2/house/tests/test_the_fetcher_takes_whatever_weights_a_repo_has.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_the_fetcher_takes_whatever_weights_a_repo_has.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/house/fetch_model.py (named_files, weights_wanted, fetch).
#  Description:
#    The fetcher used to ask only for *fp16.safetensors, so every repository
#    that names its shards any other way came back with configs and no weights
#    at all. The repository's own file list now decides which one naming to
#    take - half-size when it has one, else its safetensors however they are
#    sharded, else its older .bin - and a list nobody can read falls back to
#    every safetensors naming. The licence refusal is untouched.
#  User intention (Andrew, 2026-12-17 20:47): "Build it to be able to take
#    anything and judge by the layer."
# ============================================================================
from __future__ import annotations

import pytest

from warp2.house.fetch_model import BESIDE, Refused, fetch, named_files, weights_wanted


class _Named:
    """Intention: a repository file as the hub names it."""

    def __init__(self, name: str) -> None:
        """Intention: the file's name, as a sibling carries it."""
        self.rfilename = name


class _Info:
    """Intention: a repository card - its licence, its author, its file list."""

    def __init__(self, licence: str, names) -> None:
        """Intention: a card with a licence and a file list, the two things the fetcher reads."""
        self.card_data = {"license": licence}
        self.author = "somebody"
        self.siblings = [_Named(name) for name in names]


class _Hub:
    """Intention: a hub that answers with one card and remembers what was asked for."""

    def __init__(self, info) -> None:
        """Intention: the one card this hub answers with, and nothing asked for yet."""
        self.info = info
        self.asked = None

    def model_info(self, repo):
        """Intention: the card, whichever repository is asked for."""
        return self.info

    def snapshot_download(self, repo_id, local_dir, allow_patterns):
        """Intention: the patterns the fetcher asked for, kept instead of downloaded."""
        self.asked = list(allow_patterns)


def test_a_repository_with_a_half_size_copy_is_taken_by_that_alone():
    """Intention: the smallest download that still answers is still preferred."""
    names = ["config.json", "model.fp16.safetensors", "model.safetensors"]
    assert weights_wanted(names) == ["*fp16.safetensors"]


def test_a_repository_whose_shards_are_numbered_is_taken_whole():
    """Intention: the naming that used to come back with no weights at all."""
    names = ["config.json", "model-00001-of-00004.safetensors", "model-00004-of-00004.safetensors"]
    assert weights_wanted(names) == ["*.safetensors"]


def test_a_repository_with_only_older_weights_is_taken_by_those():
    """Intention: a repository that never shipped safetensors is still taken."""
    assert weights_wanted(["config.json", "pytorch_model.bin"]) == ["*.bin"]


def test_a_repository_whose_files_cannot_be_read_is_asked_for_every_safetensors():
    """Intention: a file list nobody can read refuses nothing - it asks widely instead."""
    assert weights_wanted([]) == ["*.safetensors"]
    assert named_files(_Info("mit", [])) == []


def test_the_fetch_asks_for_the_naming_the_repository_actually_has(tmp_path):
    """Intention: the whole way through - the card read, the naming chosen, the download asked for it."""
    hub = _Hub(_Info("apache-2.0", ["config.json", "model-00001-of-00002.safetensors"]))
    said = fetch("a/model", tmp_path, hub=hub)
    assert hub.asked == BESIDE + ["*.safetensors"]
    assert said["taken"] == BESIDE + ["*.safetensors"]
    assert said["licence"] == "apache-2.0"


def test_files_asked_for_by_hand_are_still_obeyed(tmp_path):
    """Intention: the .bat's own patterns are not overruled by the repository's list."""
    hub = _Hub(_Info("mit", ["model-00001-of-00002.safetensors"]))
    fetch("a/model", tmp_path, hub=hub, taken=["*.json", "*.pt"])
    assert hub.asked == ["*.json", "*.pt"]


def test_a_repository_with_no_open_licence_is_still_refused_before_anything_is_taken(tmp_path):
    """Intention: taking anything is about weights, never about licences."""
    hub = _Hub(_Info("", ["model.safetensors"]))
    with pytest.raises(Refused):
        fetch("a/model", tmp_path, hub=hub)
    assert hub.asked is None

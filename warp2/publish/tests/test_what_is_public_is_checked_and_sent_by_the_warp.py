# WARP2/warp2/publish/tests/test_what_is_public_is_checked_and_sent_by_the_warp.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/publish/tests/test_what_is_public_is_checked_and_sent_by_the_warp.py
#  Used by   : pytest.
#  Uses      : warp2/publish/{compromising,public_seed,public_place,publisher}.py,
#              warp2/work/side/{publish,turns}.py; git, with a folder on this
#              machine standing in for the page (nothing leaves the machine).
#  Description:
#    The warp publishes its own public side. The check names each thing that
#    could help someone into a machine and passes plain text, names and
#    paths. The public seed carries the tree without the maker's
#    conversations and with a new build log, signed, and the tree is left as
#    it was. A turn sends the seed and the feed to the public place; a second
#    turn has nothing new; a new chunk is sent on its own; a moved seed is
#    sent again. Anything compromising holds the whole turn back: nothing is
#    written to the public place and nothing is sent. With no public place,
#    nothing is done. The step is in the warp's turns, after the seed and the
#    share.
#  User intention (Andrew, 2026-11-10 01:57): "This updates as we update the
#    warp, correct?" 02:13: "we need an automatic ... as long as it didn't
#    have any compromising information that could actually mean something to
#    owning my computer." (BUILD_LOG 1492.)
# ============================================================================
from __future__ import annotations

import gzip
import json
import subprocess
import zipfile
from pathlib import Path

from warp2.publish.compromising import Compromising, found_in
from warp2.publish.public_place import PublicPlace
from warp2.publish.public_seed import PublicSeed, carried
from warp2.publish.publisher import Publisher

# Built here from pieces, so this file itself holds nothing the check would stop.
TOKEN = ("gh" + "p_" + "a" * 36).encode()
KEY_BLOCK = ("-----BEGIN " + "PRIVATE KEY-----").encode()
PASSWORD = ("pass" + "word = " + '"' + "x" * 12 + '"').encode()
HOME_ADDRESS = (".".join(["192", "168", "1", "20"])).encode()


def test_the_check_names_what_could_help_someone_in_and_passes_who_the_maker_is():
    """Intention: a token, a key, a password written out, a home address are each named; a name, a path and plain
    talk of passwords are not."""
    assert found_in(b"x " + TOKEN) == ["an access token"]
    assert found_in(KEY_BLOCK) == ["a private key"]
    assert found_in(PASSWORD) == ["a password or key written out"]
    assert found_in(b"at " + HOME_ADDRESS) == ["a home-network address"]
    assert found_in(b"Andrew, C:\\Users\\someone\\WARP2, the password is kept in the vault, 127.0.0.1") == []
    check = Compromising()
    assert not check.clean(), "nothing looked at is not clean"
    check.look("a.py", b"plain")
    assert check.clean()
    check.look("b.json", b"k " + TOKEN)
    assert not check.clean() and check.found == [{"in": "b.json", "what": "an access token"}]


def _tree(root: Path) -> Path:
    """Intention: a small code tree with a build log and a conversation in it."""
    for rel, text in (("pyproject.toml", "[project]\nname='w'\n"), ("warp2/a.py", "x = 1\n"),
                      ("warp2/seed/START_FROM_SEED.bat", "@echo off\n"), ("docs/BUILD_LOG.md", "## 9. his words\n"),
                      ("docs/relay/talk.md", "a private talk\n"), ("docs/PLAN.md", "a plan\n")):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


class _Card:
    """A stand-in card maker: signs nothing real, records what it was shown."""

    def make(self, code, manifest, grown_at):
        self.code = sorted(code)
        return {"sig": "signed-by-the-test", "manifest_sha256": manifest}

    def put_in(self, zip_path, card):
        with zipfile.ZipFile(zip_path, "a") as packed:
            packed.writestr("seed_card.json", json.dumps(card))


def test_the_public_seed_leaves_the_conversations_behind_and_starts_a_new_log(tmp_path):
    """Intention: the plan and the code go; the talk does not; the log is a new one; the tree is as it was."""
    root = _tree(tmp_path / "tree")
    assert carried(["warp2/a.py", "docs/relay/talk.md", "docs/BUILD_LOG.md", "docs/PLAN.md"]) == [
        "warp2/a.py", "docs/PLAN.md", "docs/BUILD_LOG.md"]
    made = PublicSeed(root, tmp_path / "state", card_maker=_Card()).make(tmp_path / "out")
    assert made["signed"] and made["files"] == 5
    with zipfile.ZipFile(made["zip"]) as packed:
        names = set(packed.namelist())
        assert "docs/PLAN.md" in names and "warp2/a.py" in names and "seed_card.json" in names
        assert not any(n.startswith("docs/relay/") for n in names)
        log = packed.read("docs/BUILD_LOG.md").decode()
    assert "Started from a public seed" in log and "his words" not in log
    assert (tmp_path / "out" / "START_FROM_SEED.bat").is_file()
    assert (root / "docs" / "BUILD_LOG.md").read_text(encoding="utf-8") == "## 9. his words\n"
    assert (root / "docs" / "relay" / "talk.md").is_file()


def _git(folder, *args):
    """Intention: git in a folder, said aloud when it fails."""
    done = subprocess.run(["git", *args], cwd=str(folder), capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


def _page(tmp_path):
    """Intention: a public place connected to a page that is a folder on this machine."""
    page = tmp_path / "page.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(page)], capture_output=True, check=True)
    place = tmp_path / "warp_public"
    place.mkdir()
    _git(place, "init", "-b", "main")
    _git(place, "config", "user.name", "test")
    _git(place, "config", "user.email", "test@users.noreply.github.com")
    _git(place, "remote", "add", "origin", str(page))
    return page, place


class _Seed:
    """A stand-in seed maker: one small zip, counted."""

    def __init__(self, inside=b"code"):
        self.made, self.inside = 0, inside

    def make(self, folder):
        self.made += 1
        path = Path(folder) / "warp_seed.zip"
        with zipfile.ZipFile(path, "w") as packed:
            packed.writestr("warp2/a.py", self.inside + b" # made %d" % self.made)
        (Path(folder) / "START_FROM_SEED.bat").write_text("@echo off\n", encoding="utf-8")
        return {"zip": str(path), "files": 1, "signed": True, "manifest_sha256": "m"}


def _chunk(feeds: Path, number: int, text: bytes, machine: str = "machine1") -> None:
    """Intention: one chunk of a machine's feed, with its note and head."""
    feed = feeds / machine
    feed.mkdir(parents=True, exist_ok=True)
    with gzip.open(feed / f"{number:09d}.jsonl.gz", "wb") as out:
        out.write(text)
    (feed / f"{number:09d}.note.json").write_text(json.dumps({"seq": number}), encoding="utf-8")
    (feed / "head.json").write_text(json.dumps({"chunks": number + 1}), encoding="utf-8")


def _grown(state: Path, fingerprint: str) -> None:
    """Intention: the warp's own record of the seed it last grew."""
    (state / "seed").mkdir(parents=True, exist_ok=True)
    (state / "seed" / "last.json").write_text(json.dumps({"tree_sha256": fingerprint}), encoding="utf-8")


def _on_the_page(page: Path) -> list:
    """Intention: the files the page holds now."""
    listed = subprocess.run(["git", "ls-tree", "-r", "--name-only", "main"], cwd=str(page), capture_output=True, text=True)
    return sorted(listed.stdout.split())


def test_the_seed_and_the_feed_are_sent_then_only_what_is_new(tmp_path):
    """Intention: first turn sends seed and chunk; second has nothing new; a new chunk goes alone; a moved seed goes
    again."""
    page, place = _page(tmp_path)
    state, feeds, seed = tmp_path / "state", tmp_path / "feeds", _Seed()
    _grown(state, "tree-one")
    _chunk(feeds, 0, b'{"fact": "water is wet"}\n')
    publisher = Publisher(tmp_path, state, place=PublicPlace(tmp_path, folder=place), seed=seed, feeds=feeds)
    first = publisher.turn()
    assert first["did"] == "sent" and first["seed"] and first["chunks"] == 1, first
    held = _on_the_page(page)
    assert "warp_seed.zip" in held and "START_FROM_SEED.bat" in held and ".gitattributes" in held
    assert "knowledge/feeds/machine1/000000000.jsonl.gz" in held and "knowledge/feeds/machine1/head.json" in held
    assert publisher.turn() == {"did": "nothing new"} and seed.made == 1
    _chunk(feeds, 1, b'{"fact": "ice is cold"}\n')
    third = publisher.turn()
    assert third["did"] == "sent" and not third["seed"] and third["chunks"] == 1 and seed.made == 1
    assert "knowledge/feeds/machine1/000000001.jsonl.gz" in _on_the_page(page)
    _grown(state, "tree-two")
    fourth = publisher.turn()
    assert fourth["did"] == "sent" and fourth["seed"] and fourth["chunks"] == 0 and seed.made == 2


def test_a_seed_made_again_that_came_out_the_same_is_not_made_a_third_time(tmp_path):
    """Intention: the tree's fingerprint moved (a file touched) but the seed is the same bytes: nothing is sent, and
    the next turn does not make it again."""
    page, place = _page(tmp_path)
    state, feeds = tmp_path / "state", tmp_path / "feeds"

    class Same(_Seed):
        def make(self, folder):
            self.made += 1
            path = Path(folder) / "warp_seed.zip"
            path.write_bytes(b"always the same bytes")
            return {"zip": str(path), "files": 1, "signed": True, "manifest_sha256": "m"}

    seed = Same()
    monkey = Publisher(tmp_path, state, place=PublicPlace(tmp_path, folder=place), seed=seed, feeds=feeds)
    import zipfile as real
    _grown(state, "tree-one")
    # a zip the check can open
    def make(folder):
        seed.made += 1
        path = Path(folder) / "warp_seed.zip"
        with real.ZipFile(path, "w") as packed:
            packed.writestr(real.ZipInfo("warp2/a.py", date_time=(2026, 1, 1, 0, 0, 0)), b"same")
        return {"zip": str(path), "files": 1, "signed": True, "manifest_sha256": "m"}
    seed.make = make
    assert monkey.turn()["did"] == "sent" and seed.made == 1
    _grown(state, "tree-two")
    assert monkey.turn() == {"did": "nothing new"} and seed.made == 2
    assert monkey.turn() == {"did": "nothing new"} and seed.made == 2


def test_anything_compromising_holds_the_whole_turn_back(tmp_path):
    """Intention: a token in a new chunk, or in the seed: nothing reaches the public place, nothing is sent, and what
    was found is named with where."""
    page, place = _page(tmp_path)
    state, feeds = tmp_path / "state", tmp_path / "feeds"
    _grown(state, "tree-one")
    _chunk(feeds, 0, b'{"fact": "a key: ' + TOKEN + b'"}\n')
    publisher = Publisher(tmp_path, state, place=PublicPlace(tmp_path, folder=place), seed=_Seed(), feeds=feeds)
    said = publisher.turn()
    assert said["did"] == "held back" and said["found"][0] == {"in": "knowledge/000000000.jsonl.gz", "what": "an access token"}
    assert not (place / "warp_seed.zip").exists() and not (place / "knowledge").exists()
    assert _on_the_page(page) == []
    clean_feeds = tmp_path / "feeds2"
    _chunk(clean_feeds, 0, b'{"fact": "fine"}\n')
    bad_seed = Publisher(tmp_path, state, place=PublicPlace(tmp_path, folder=place),
                         seed=_Seed(inside=b"k = 1  # " + KEY_BLOCK), feeds=clean_feeds).turn()
    assert bad_seed["did"] == "held back" and bad_seed["found"][0]["in"] == "warp_seed.zip/warp2/a.py"
    assert _on_the_page(page) == []


def test_from_the_warps_own_share_folder_only_this_machines_feed_is_sent(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 1494: the first turn on the PC ended on reading the share folder, which no test had
    done): with no feed folder handed in, the publisher finds the share folder itself, sends this machine's feed
    and leaves the feeds of the other machines in that folder alone."""
    from warp2.share.home import SHARE_DIR_SETTING, ShareHome
    page, place = _page(tmp_path)
    state, share = tmp_path / "state", tmp_path / "share"
    monkeypatch.setenv(SHARE_DIR_SETTING, str(share))
    mine = ShareHome(tmp_path, state).machine
    _chunk(share / "feeds", 0, b'{"fact": "mine"}\n', machine=mine)
    _chunk(share / "feeds", 0, b'{"fact": "theirs"}\n', machine="another")
    said = Publisher(tmp_path, state, place=PublicPlace(tmp_path, folder=place), seed=_Seed()).turn()
    assert said["did"] == "sent" and said["chunks"] == 1, said
    held = _on_the_page(page)
    assert f"knowledge/feeds/{mine}/000000000.jsonl.gz" in held
    assert not [name for name in held if "/another/" in name]


def test_with_no_public_place_nothing_is_done(tmp_path):
    """Intention: a folder that is not connected is not a public place."""
    (tmp_path / "not_connected").mkdir()
    said = Publisher(tmp_path, tmp_path / "state", place=PublicPlace(tmp_path, folder=tmp_path / "not_connected"),
                     seed=_Seed(), feeds=tmp_path / "feeds").turn()
    assert said["did"] == "no public place"


def test_publishing_is_one_of_the_warps_own_turns_after_the_seed_and_the_share():
    """Intention: the step is in the order, after what it sends."""
    from warp2.work.side import turns
    from warp2.work.side.publish import PublishStep
    from warp2.work.side.seed import SeedStep
    from warp2.work.side.share import ShareStep
    order = list(turns.ORDER)
    assert PublishStep.verb == "publish_what_is_public"
    assert order.index(SeedStep) < order.index(PublishStep) and order.index(ShareStep) < order.index(PublishStep)

# WARP2/warp2/publish/publisher.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/publish/publisher.py
#  Used by   : warp2/work/side/publish.py (PublishStep), warp2/publish/tests/.
#  Uses      : warp2/publish/{public_seed,public_place,compromising}.py,
#              warp2/seed/grow.py (SeedRecord - which seed the warp last grew),
#              warp2/share/home.py (ShareHome - the public feed's folder),
#              warp2/record/kept_file.py; (stdlib) shutil, zipfile.
#  Description:
#    ONE TURN OF PUBLISHING. When the warp's seed has moved since the last
#    publish, the public seed is made again; every chunk of the public feed
#    not yet in the public place is copied in, with its signed note. Every
#    file about to be sent for the first time is checked for anything that
#    could help someone into a machine (compromising.py). Clean: it is sent.
#    Anything found: what was added is taken back out, nothing is sent, and
#    what was found, and where, is said. What was published is kept in
#    state/publish/last.json. With no public place connected, nothing is done.
#  User intention (Andrew, 2026-11-10 01:57): "This updates as we update the
#    warp, correct?" 02:13: "we need an automatic." (BUILD_LOG 1492.)
# ============================================================================
"""The public seed and the new public chunks, checked and sent."""
from __future__ import annotations

import gzip
import shutil
import zipfile
from pathlib import Path


class Publisher:
    """What is new for the outside, checked, and sent."""

    def __init__(self, root, state, place=None, seed=None, feeds=None) -> None:
        """Intention: the tree, its state, the public place, the seed maker and the feed folder (the warp's own
        unless a test hands in others)."""
        from warp2.publish.public_place import PublicPlace
        from warp2.publish.public_seed import PublicSeed
        self.root, self.state = Path(root), Path(state)
        self.place = place or PublicPlace(self.root)
        self.seed = seed or PublicSeed(self.root, self.state)
        self.feeds = Path(feeds) if feeds is not None else None
        self.kept = self.state / "publish" / "last.json"

    def _feeds(self) -> tuple:
        """(the folder every feed is in, the folder to publish from).

        Intention (BUILD_LOG 1494): ONLY THIS MACHINE'S OWN FEED IS PUBLISHED. The share folder also holds the feeds
        of the other machines it shares with; those are theirs to publish, not this machine's. A folder handed in
        (a test's) is published whole.
        """
        if self.feeds is not None:
            return self.feeds, self.feeds
        from warp2.share.home import ShareHome
        home = ShareHome(self.root, self.state)
        return Path(home.feeds), Path(home.own_feed())

    def _grown(self) -> str:
        """Intention: the fingerprint of the tree the warp's own seed was last grown from; "" with none."""
        from warp2.seed.grow import SeedRecord
        return str(SeedRecord(self.state).read().get("tree_sha256") or "")

    def turn(self) -> dict:
        """Intention: publish what is new; say what was done, or why nothing was. Everything is checked where it is
        made or where it lies; the public place is only written to once all of it is clean."""
        import tempfile
        from warp2.publish.compromising import Compromising
        from warp2.record.kept_file import read_kept, write_kept
        if not self.place.connected():
            return {"did": "no public place", "folder": str(self.place.folder)}
        last = read_kept(self.kept, {})
        check, made = Compromising(), {}
        grown = self._grown()
        stage = Path(tempfile.mkdtemp(prefix="publish_"))
        try:
            if grown and grown != last.get("tree_sha256"):
                made = self.seed.make(stage)
                with zipfile.ZipFile(made["zip"]) as packed:
                    for name in packed.namelist():
                        check.look(f"warp_seed.zip/{name}", packed.read(name))
            fresh = self._fresh_feed_files()
            for source, _to in fresh:
                if source.name.endswith(".gz"):
                    with gzip.open(source, "rb") as lines:
                        check.look(f"knowledge/{source.name}", lines.read())
                else:
                    check.look(f"knowledge/{source.name}", source.read_bytes())
            if not made and not fresh:
                return {"did": "nothing new"}
            if not check.clean():
                return {"did": "held back", "found": list(check.found), "looked": check.looked}
            for path in sorted(stage.iterdir()):
                shutil.copyfile(path, self.place.folder / path.name)
            for source, to in fresh:
                to.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, to)
        finally:
            shutil.rmtree(stage, ignore_errors=True)
        chunks = len([1 for source, _to in fresh if source.name.endswith(".gz")])
        sent = self.place.send(f"The public seed and knowledge, as of tree {grown or 'unknown'}")
        # Intention: a seed made again that came out the same, byte for byte, is published already - it is recorded
        # so the next turn does not make it again.
        if sent["sent"] or sent.get("same"):
            write_kept(self.kept, {"tree_sha256": grown, "seed": made, "chunks": chunks}, indent=1)
        if sent.get("same"):
            return {"did": "nothing new"}
        return {"did": "sent" if sent["sent"] else "not sent", "why": sent["why"], "seed": bool(made),
                "chunks": chunks, "looked": check.looked}

    def _fresh_feed_files(self) -> list:
        """Intention: (where it lies, where it goes) for every feed file the public place does not hold as it is
        now - a chunk, its note, the key, the certificate, the head."""
        every, own = self._feeds()
        fresh = []
        if not own.is_dir():
            return fresh
        for path in sorted(p for p in own.rglob("*") if p.is_file()):
            to = self.place.folder / "knowledge" / "feeds" / path.relative_to(every)
            same = to.is_file() and to.stat().st_size == path.stat().st_size and (
                path.name.endswith(".gz") or to.read_bytes() == path.read_bytes())
            if not same:
                fresh.append((path, to))
        return fresh

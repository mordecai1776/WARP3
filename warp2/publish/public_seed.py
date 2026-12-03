# WARP3/warp2/publish/public_seed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/publish/public_seed.py
#  Used by   : warp2/publish/publisher.py, warp2/publish/tests/.
#  Uses      : warp2/seed/grow.py (TreeFingerprint - which files a seed
#              carries), warp2/seed/bloom.py (pack_thin_seed), warp2/seed/card.py
#              (SeedCard - signed by this machine's own key, which never
#              leaves it), warp2/util.py (now_iso); (stdlib) shutil, tempfile.
#  Description:
#    THE SEED AS IT IS GIVEN TO THE OUTSIDE. It is the warp's own seed - the
#    same files, the same packer, the same signed card - with two things left
#    behind: the maker's working conversations (docs/relay) and the maker's
#    build log, which hold his chat words. A new build log, with one entry,
#    takes the log's place, so the warp a stranger starts has its own.
#    It is made from a scratch copy of the tree; the tree he works in is not
#    touched.
#  User intention (Andrew, 2026-11-10 01:25): "everything embarrassing left
#    out ... personal thoughts about myself"; 01:49: "place it up there."
#    (BUILD_LOG 1492.)
# ============================================================================
"""The public seed: the warp's seed without the maker's conversations and build log."""
from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

# Intention: what the public seed leaves behind, and why - both hold the maker's chat words as they were said.
LEFT_BEHIND_FOLDERS = ("docs/relay/",)
BUILD_LOG = "docs/BUILD_LOG.md"
NEW_LOG = ("# Build log\n\n## 1. Started from a public seed - {at} UTC\n\n"
           "This warp's own build log starts here. Every change made to it gets the next number, with what was wrong, "
           "what changed and what was measured.\nThe log of the warp this seed was grown from is kept by its maker "
           "and is not part of the seed.\n")


def carried(files: list) -> list:
    """Intention: the tree's seed files without what is left behind; the build log's place is kept."""
    kept = [f for f in files if f != BUILD_LOG and not f.startswith(LEFT_BEHIND_FOLDERS)]
    return kept + [BUILD_LOG]


class PublicSeed:
    """One public seed made from the tree as it is now, into a folder."""

    def __init__(self, root, state, packer=None, card_maker=None) -> None:
        """Intention: the tree, its state (for this machine's key), and the seed's own packer and card unless given."""
        self.root, self.state = Path(root), Path(state)
        self.packer, self.card_maker = packer, card_maker

    def make(self, folder) -> dict:
        """Intention: warp_seed.zip and START_FROM_SEED.bat in `folder`; how many files, whether signed, and its
        manifest's hash."""
        from warp2.seed.grow import TreeFingerprint
        from warp2.util import now_iso
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        files = carried(TreeFingerprint(self.root).files())
        scratch = Path(tempfile.mkdtemp(prefix="public_seed_"))
        try:
            for rel in files:
                to = scratch / rel
                to.parent.mkdir(parents=True, exist_ok=True)
                if rel == BUILD_LOG:
                    to.write_text(NEW_LOG.format(at=time.strftime("%Y-%m-%d %H:%M", time.gmtime())),
                                  encoding="utf-8", newline="\n")
                else:
                    shutil.copyfile(self.root / rel, to)
            packer = self.packer
            if packer is None:
                from warp2.seed.bloom import pack_thin_seed
                packer = pack_thin_seed
            zip_path = folder / "warp_seed.zip"
            packed = packer(scratch, zip_path, author="warp2", include_paths=tuple(files))
            card = self._card(scratch, files, packed.get("manifest_sha256", ""), now_iso(), zip_path)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
        starter = self.root / "warp2" / "seed" / "START_FROM_SEED.bat"
        if starter.is_file():
            shutil.copyfile(starter, folder / "START_FROM_SEED.bat")
        return {"zip": str(zip_path), "files": len(files), "signed": bool(card.get("sig")),
                "manifest_sha256": packed.get("manifest_sha256", "")}

    def _card(self, scratch: Path, files: list, manifest: str, grown_at: str, zip_path: Path) -> dict:
        """Intention: the seed's card, signed by this machine's key and put in the zip."""
        maker = self.card_maker
        if maker is None:
            from warp2.seed.card import SeedCard
            maker = SeedCard(scratch, self.state)
        card = maker.make({rel: (scratch / rel).read_bytes() for rel in files if rel.endswith(".py")}, manifest, grown_at)
        maker.put_in(zip_path, card)
        return card

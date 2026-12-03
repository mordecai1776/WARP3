# WARP3/warp2/record/evidence_behind.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/evidence_behind.py
#  Used by   : warp2/record/evidence.py (Evidence._stored - a payload whose own file is not in the evidence
#              folder any more); tests.
#  Uses      : warp2/corpus/convert/state_text.py (text_parts, file_back - the state's text held small in shared
#              parts); stdlib zlib (a payload the corpus holds was kept from its old <digest>.z file), pathlib.
#  Description:
#    A PAYLOAD READ FROM THE CORPUS BEHIND THE EVIDENCE FOLDER. The warp's dehydrate step keeps the evidence files
#    in shared parts of the state's corpus (state/corpus/text/<collection>), many payloads to a part - smaller
#    than each kept alone. When a payload's own file is not in the evidence folder, it is asked for here: the
#    state is found above the folder (the first folder up that has corpus/text), the file's name under the state
#    is made, and the corpus gives the file back as the very bytes it was; the payload is opened from them. None
#    when there is no corpus, or it does not hold the file. The evidence door checks the digest of whatever comes
#    back, so a wrong payload is never handed on. Nothing is removed here: this is the reading half that has to
#    be in place before any payload's own file is ever taken out.
#  User intention (Andrew, 2026-11-28 14:43): "Everything in the kg should be dehydrated". 17:47: "if there is
#    something still to build keep building do not leave things unbuilt". BUILD_LOG 2387.
# ============================================================================
"""A payload given back from the state's corpus when its own file is not in the evidence folder."""
from __future__ import annotations

import zlib
from pathlib import Path

OLD = ".z"


class Behind:
    """Intention: the corpus behind one evidence folder - found once, its parts opened only when first asked."""

    def __init__(self, root) -> None:
        """Intention: the evidence folder; the state above it and the corpus are looked for at the first asking."""
        self.root = Path(root)
        self._looked = False
        self._state = None
        self._parts = None

    def _find(self) -> None:
        """Intention: the state - the first folder above the evidence folder that has corpus/text - and the parts of
        the collection the folder is in; neither when the folder is not under a state with a corpus."""
        from warp2.corpus.convert.state_text import text_parts
        self._looked = True
        for above in self.root.parents:
            if (above / "corpus" / "text").is_dir():
                self._state = above
                self._parts = text_parts(above, self.root.relative_to(above).parts[0])
                return

    def payload(self, digest: str) -> bytes | None:
        """Intention: the payload the corpus holds under this digest's old file name, or None when it holds none."""
        from warp2.corpus.convert.state_text import file_back
        if not self._looked:
            self._find()
        if self._state is None:
            return None
        name = (self.root.relative_to(self._state) / digest[:2] / f"{digest}{OLD}").as_posix()
        if not self._parts.holds(name):
            return None
        return zlib.decompress(file_back(self._state, name, self._parts))

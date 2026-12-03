# WARP3/warp2/progress/changes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/progress/changes.py
#  Used by   : warp2/progress/gather.py.
#  Uses      : warp2/progress/files.py; reads docs/BUILD_LOG.md.
#  Description:
#    The newest changes made to the warp, from the build log's own headings
#    ("## 294. A picture round ... — 2026-10-16"): number, title, day. This is
#    where the hourly runs and the chat both write what they changed.
#  User intention (Andrew, 2026-10-16): "you should be telling me what's going
#    on"; the hourly run reports what it changed.
# ============================================================================
from __future__ import annotations

import re
from pathlib import Path

from warp2.progress import files

_HEADING = re.compile(r"^## (\d+)\.\s+(.+?)\s+[—-]\s+(\d{4}-\d{2}-\d{2}(?:/\d{2})?)\s*$")


class Changes:
    """The newest numbered entries of the build log."""

    def __init__(self, root, most: int = 10) -> None:
        """Intention: where the build log is, and how many of its newest entries to show."""
        self.path = Path(root) / "docs" / "BUILD_LOG.md"
        self.most = int(most)

    def read(self) -> dict:
        """Intention: [{number, title, day}], newest first."""
        found = []
        for line in files.text(self.path).splitlines():
            match = _HEADING.match(line.strip())
            if match:
                found.append({"number": int(match.group(1)), "title": match.group(2), "day": match.group(3)})
        found.sort(key=lambda c: c["number"], reverse=True)
        return {"entries": found[:self.most]}

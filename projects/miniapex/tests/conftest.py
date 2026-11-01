"""Test-path setup for running MiniAPEX from the APEX workspace root."""

from __future__ import annotations

import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "src"
PROTOTYPES_ROOT = PROJECT_ROOT.parent

# The workspace also contains a tag-backed top-level ``apex`` package. Put the
# MiniAPEX source tree first so this project's ``apex.core`` resolves locally.
source_roots = [
    SRC_ROOT,
    PROTOTYPES_ROOT / "adaptive_layers_by_attention" / "src",
    PROTOTYPES_ROOT / "UHE" / "src",
]
for source_root in reversed(source_roots):
    source = str(source_root)
    if source in sys.path:
        sys.path.remove(source)
    sys.path.insert(0, source)

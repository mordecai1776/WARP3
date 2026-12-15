# WARP3/projects/behemoth_eye/eye/tests/test_prerequisites_loads_on_its_own_by_its_path.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_prerequisites_loads_on_its_own_by_its_path.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/prerequisites.py (loaded by its file path, no package).
#  Description:
#    BUILD_LOG 2963: 2962 gave prerequisites.py a package-only import of chain_turns. Andrew's design test loads
#    the file on its own by its path, so the start-up tests failed and the warp could not start (07:24-07:50Z,
#    2026-12-15). Fails on the 2962 code with ImportError; passes now.
#  User intention (Andrew, 2026-11-05 17:37): "We have to build from the bottom up."
# ============================================================================
from __future__ import annotations

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent


def test_prerequisites_loads_by_its_path_and_walks_its_tree():
    """Intention: loaded with no package around it, the book still walks a tree, deepest first."""
    spec = importlib.util.spec_from_file_location("_prerequisites_alone", HERE / "prerequisites.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    book = module.PrerequisiteBook()
    book.link("dog", ["leg"])
    book.link("leg", ["toe"])
    assert book.tree("dog") == ["toe", "leg"]

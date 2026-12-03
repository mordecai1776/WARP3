# WARP3/warp2/work/tests/test_the_header_mend_names_every_import.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_the_header_mend_names_every_import.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/gate/header_mend.py.
#  Description:
#    The header the mend writes names every file the file imports, also an
#    import inside a try/except or a function, in the order they appear.
#  User intention (Andrew):
#    "Each file will also have a header that will have all files that are
#    using said file and what files it uses." Found 2026-11-28 on the real
#    refused projects/centering_image/tests/test_gui.py, whose only use of
#    another file sits in a try/except (BUILD_LOG 2365).
# ============================================================================
from __future__ import annotations

import ast

from warp2.gate.header_mend import HeaderMend, _imports

BODY = ("import os\n\ntry:\n    from demo.gui import Observer\nexcept ImportError:\n"
        "    Observer = None\n\n\ndef test_size():\n    \"\"\"Assert the side.\"\"\"\n"
        "    import json\n    assert os.sep and json and Observer is not None or True\n")
SAID = "update_test was refused for 1 unmet obligations:\n- the file's header: first line should be ..."


def test_imports_inside_try_and_functions_are_named_in_order():
    """Intention: the old reader saw only `os`; every import is a use."""
    assert _imports(ast.parse(BODY)) == ["os", "demo.gui", "json"]


def test_the_mended_header_names_the_file_it_uses(tmp_path):
    """Intention: a module in the tree is named by its file in the Uses field."""
    (tmp_path / "projects" / "demo" / "tests").mkdir(parents=True)
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "gui.py").write_text("class Observer:\n    pass\n", encoding="utf-8")
    full = tmp_path / "projects" / "demo" / "tests" / "test_gui.py"
    full.write_text(BODY, encoding="utf-8")
    mended = HeaderMend(tmp_path)(full, BODY, SAID, {"proves_intention": "keep the gui test"})
    header = mended.split("# ====", 2)[1] if mended else ""
    assert "demo/gui.py" in header
    assert "json" in header and "os" in header

# WARP2/warp2/work/tests/test_gui_conversational_evolution.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_gui_conversational_evolution.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py, warp2/ask/thread.py, warp2/ask/taking.py,
#              warp2/store/overgraph.py, warp2/record/sandbox.py.
#  Description:
#    End-to-end verification of user conversation driving GUI evolution:
#    1. User makes a comment about a GUI component in conversation thread.
#    2. The loop ingests the turn under user_intention at the pass point.
#    3. Overgraph distills terms and connects the conversation to the GUI file.
#    4. Revision work is queued and picked up for the GUI component.
#    5. The GUI is revised and proven, updating Last Known Good (LKG).
#    6. If a broken revision is attempted, cellular self-healing restores LKG.
#  User intention (Andrew):
#    He talks to the warp through its window, and what he says there is meant
#    to become work rather than chat. These hold that a comment drives a real
#    change to the GUI, and that a defective revision of it is healed rather
#    than shipped.
# ============================================================================
from __future__ import annotations

from pathlib import Path
import pytest

from warp2.ask.taking import INTENTION, SAID
from warp2.ask.thread import ANDREW, WARP, Thread
from warp2.work.loop import Loop
from warp2.util import sha256_hex


def _setup_gui_tree(tmp_path):
    root = tmp_path / "tree"
    proj = root / "projects" / "centering_image"
    proj.mkdir(parents=True, exist_ok=True)
    tests = proj / "tests"
    tests.mkdir(parents=True, exist_ok=True)

    (proj / "__init__.py").write_text("", encoding="utf-8")
    (tests / "__init__.py").write_text("", encoding="utf-8")

    initial_gui = (
        "# Centering Image GUI\n"
        "class Observer:\n"
        "    def __init__(self, root):\n"
        "        self.root = root\n"
        "        self.canvas_width = 400\n"
        "        self.canvas_height = 260\n"
        "        self.status = 'ready'\n"
    )
    gui_path = proj / "gui.py"
    gui_path.write_text(initial_gui, encoding="utf-8")

    test_gui = (
        "from projects.centering_image.gui import Observer\n"
        "def test_observer_basic():\n"
        "    obs = Observer(None)\n"
        "    assert obs.status == 'ready'\n"
        "    assert obs.canvas_width >= 400\n"
    )
    (tests / "test_gui.py").write_text(test_gui, encoding="utf-8")

    return root


def test_conversational_comment_drives_gui_evolution(tmp_path):
    """A comment in conversation triggers GUI intention tagging, revision, and proof."""
    root = _setup_gui_tree(tmp_path)
    state = tmp_path / "state"

    gui_rel = "projects/centering_image/gui.py"
    test_rel = "projects/centering_image/tests/test_gui.py"

    improved_gui = (
        "# Centering Image GUI - Revised per User Intention\n"
        "class Observer:\n"
        "    def __init__(self, root):\n"
        "        self.root = root\n"
        "        self.canvas_width = 600\n"
        "        self.canvas_height = 400\n"
        "        self.status = 'ready'\n"
    )

    def mock_worker(item, sliced):
        if item["kind"] == "revise" and item["target"] == gui_rel:
            return {
                "outcome": "ok",
                "test": test_rel,
                "files": {gui_rel: improved_gui},
                "said": "enlarged canvas width and height per user intention"
            }
        return {"outcome": "not_attempted"}

    loop = Loop(root, state, run_id="conv_gui_test", worker=mock_worker)

    # 1. Andrew speaks in the conversation thread about the GUI
    thread = Thread(state)
    thread.add(ANDREW, "centering_image: please improve the gui canvas preview resolution and width")

    # Warp speaks too (to verify model speaker rejection)
    thread.add(WARP, "Acknowledged. I will look into revising the GUI canvas dimensions.")

    # 2. Execute pass_once(index=True)
    report = loop.pass_once(index=True, occurrence="pass_1")

    # 3. Verify conversation turn ingestion under user_intention
    intentions = loop.store.current(attr=INTENTION)
    assert len(intentions) >= 1
    # Model words are not in user_intention
    assert not any("Acknowledged" in f["value"] for f in intentions)

    # Andrew's words ARE recorded as user_intention
    user_turn = next(f for f in intentions if "centering_image:" in f["value"])
    assert user_turn["value"] == "centering_image: please improve the gui canvas preview resolution and width"

    # 4. Verify Overgraph tagged the GUI component
    gui_terms = loop.overgraph.terms_of(gui_rel)
    assert any("canvas" in t for t in gui_terms), f"Overgraph terms missing canvas: {gui_terms}"
    assert any("preview" in t for t in gui_terms), f"Overgraph terms missing preview: {gui_terms}"

    # 5. Verify the GUI was revised and written through the gate
    updated_content = (root / gui_rel).read_text(encoding="utf-8")
    assert "Revised per User Intention" in updated_content
    assert "self.canvas_width = 600" in updated_content

    # 6. Verify proof passed and recorded LKG
    assert report["proved"].get("passed") is True
    lkg_sha = loop.reconstitution.get_lkg(gui_rel)
    assert lkg_sha == sha256_hex((root / gui_rel).read_bytes())


def test_cellular_self_healing_protects_gui_on_defective_revision(tmp_path):
    """If a proposed GUI revision causes tests to fail, cellular reconstitution restores LKG."""
    root = _setup_gui_tree(tmp_path)
    state = tmp_path / "state"

    gui_rel = "projects/centering_image/gui.py"
    test_rel = "projects/centering_image/tests/test_gui.py"

    broken_gui = (
        "# Broken GUI revision\n"
        "class Observer:\n"
        "    def __init__(self, root):\n"
        "        self.root = root\n"
        "        self.canvas_width = 100\n"
        "        self.status = 'broken'\n"
    )

    def mock_broken_worker(item, sliced):
        if item["kind"] == "revise" and item["target"] == gui_rel:
            return {
                "outcome": "ok",
                "test": test_rel,
                "files": {gui_rel: broken_gui},
                "said": "made a flawed revision"
            }
        return {"outcome": "not_attempted"}

    loop = Loop(root, state, run_id="self_healing_gui_test", worker=mock_broken_worker)

    # Establish initial LKG for gui.py
    initial_bytes = (root / gui_rel).read_bytes()
    initial_sha = sha256_hex(initial_bytes)
    loop.reconstitution.record_lkg(gui_rel, initial_sha)
    loop.store.assert_fact(gui_rel, "has", attr="verified_by", value=test_rel)

    # Andrew submits a request in the thread
    thread = Thread(state)
    thread.add(ANDREW, "centering_image: adjust observer gui dimensions")

    # Run loop pass
    report = loop.pass_once(index=True, occurrence="pass_broken")

    # The proof failed
    assert report["proved"].get("passed") is False

    # Cellular self-healing reconstituted the file to its LKG
    current_content = (root / gui_rel).read_text(encoding="utf-8")
    assert "self.canvas_width = 400" in current_content
    assert "status = 'ready'" in current_content
    assert "Broken GUI revision" not in current_content
    assert sha256_hex((root / gui_rel).read_bytes()) == initial_sha

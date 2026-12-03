# WARP3/warp2/vault/tests/test_recovering_a_packed_project.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/tests/test_recovering_a_packed_project.py
#  Used by   : pytest.
#  Uses      : warp2/vault/recover.py.
#  Description:
#    What comes back out of the vault and what stays in it, and that running a
#    recovery twice does not undo somebody's work.
#  User intention (Andrew, 2026-09-07):
#    "We need to get all of that in the new warp." Four projects were captured
#    on 2026-07-17, their folders deleted, and nobody took them back out.
# ============================================================================
from __future__ import annotations

from warp2.vault.recover import LARGEST, Recovery, worth_taking


class FakeVault:
    """Stands in for the packs, so this can be tested without 24 GB of them."""

    def __init__(self, files):
        self.files = files
        self.asked = []

    def find(self, root, fragment, limit=50):
        return [{"path": path, "kind": "file", "size": len(body)}
                for path, body in self.files.items() if fragment in path][:limit]

    def restore(self, root, path, target):
        self.asked.append(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.files[path], encoding="utf-8")
        return target


FILES = {
    "prototype_systems/UHE/run.py": "def main():\n    return 1\n",
    "prototype_systems/UHE/BUILD.md": "# how it works\n",
    "prototype_systems/UHE/src/uhe/model.py": "class Model:\n    pass\n",
    "prototype_systems/UHE/configs/default.toml": "[run]\nseed = 1\n",
    # everything below is what must stay in the vault
    "prototype_systems/UHE/.venv/Lib/site-packages/PIL/Image.py": "x = 1\n",
    "prototype_systems/UHE/__pycache__/run.cpython-311.pyc": "junk",
    "prototype_systems/UHE/.vscode/settings.json": "{}",
    "prototype_systems/UHE/old/superseded.py": "gone = True\n",
    "prototype_systems/UHE/runs/epoch_0001.pt": "weights",
    "prototype_systems/UHE/samples/attempt.png": "image",
}


def test_the_source_comes_back_and_the_rest_stays_packed(tmp_path):
    """Intention: 20 GB was captured across the four projects and about 7 MB of
    it is source. Bringing the rest back would put a checked-in .venv and 1,225
    PNGs into a tree that indexes every .py it can see."""
    vault = FakeVault(FILES)
    got = Recovery(vault, tmp_path).take("other", "prototype_systems/UHE/", "uhe")
    assert got["wrote"] == 4
    assert got["left"] == 6
    home = tmp_path / "projects" / "uhe"
    assert (home / "run.py").read_text(encoding="utf-8") == "def main():\n    return 1\n"
    assert (home / "src" / "uhe" / "model.py").is_file()
    assert (home / "configs" / "default.toml").is_file()
    assert not (home / ".venv").exists()
    assert not (home / "__pycache__").exists()
    assert not (home / "old").exists()


def test_where_it_used_to_live_is_not_part_of_what_it_is(tmp_path):
    """Intention: `prototype_systems/UHE/src/uhe/model.py` comes back as
    `src/uhe/model.py`. The folder it sat in on a machine that no longer has it
    is not part of the file."""
    vault = FakeVault(FILES)
    Recovery(vault, tmp_path).take("other", "prototype_systems/UHE/", "uhe")
    assert (tmp_path / "projects" / "uhe" / "src" / "uhe" / "model.py").is_file()
    assert not (tmp_path / "projects" / "uhe" / "prototype_systems").exists()


def test_a_file_already_in_the_tree_is_left_alone(tmp_path):
    """Intention: one of these trees is 43,003 entries, so a recovery has to be
    something you can stop and run again. A file already there is somebody's
    work — possibly edited since — and is never written over."""
    vault = FakeVault(FILES)
    home = tmp_path / "projects" / "uhe"
    home.mkdir(parents=True)
    (home / "run.py").write_text("# I changed this\n", encoding="utf-8")
    got = Recovery(vault, tmp_path).take("other", "prototype_systems/UHE/", "uhe")
    assert got["already"] == 1
    assert (home / "run.py").read_text(encoding="utf-8") == "# I changed this\n"
    assert "prototype_systems/UHE/run.py" not in vault.asked


def test_it_can_be_taken_a_few_at_a_time(tmp_path):
    """Intention: bounded and resumable, because 43,003 files is not one
    action, and `more` says how much is left rather than making a caller
    count."""
    vault = FakeVault(FILES)
    bringing = Recovery(vault, tmp_path)
    first = bringing.take("other", "prototype_systems/UHE/", "uhe", limit=2)
    assert first["wrote"] == 2 and first["more"] == 2
    second = bringing.take("other", "prototype_systems/UHE/", "uhe")
    assert second["wrote"] == 2 and second["more"] == 0


def test_a_run_output_wearing_a_source_extension_stays_behind(tmp_path):
    """MEASURED ON THE FOUR REAL TREES.

    Intention: a 1.7 MB `trials.json` is a run's output with a source file's
    extension. `.jsonl` is worse — a stream, a line per event, written by a run
    and never by a person. With them: 744 files and 34.7 MB, most of it one
    project's logs. Without: 593 files and 3.1 MB, and nothing a person wrote
    is missing.
    """
    assert worth_taking("src/thing.py", 4_000)
    assert worth_taking("src/uhe/gui.py", 80_629)
    assert worth_taking("runs/one/summary.json", 955)
    assert not worth_taking("runs/one/events.jsonl", 400)
    assert not worth_taking("profiles/v2/trials.json", LARGEST + 1)
    assert not worth_taking("weights/model.pt", 4_000)
    assert not worth_taking("src/.venv/lib/thing.py", 100)

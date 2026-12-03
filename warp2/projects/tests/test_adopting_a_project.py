# WARP3/warp2/projects/tests/test_adopting_a_project.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/projects/tests/test_adopting_a_project.py
#  Used by   : pytest.
#  Uses      : warp2/projects/adopt.py, warp2/projects/card.py,
#              warp2/store/projects.py, warp2/store/store.py.
#  Description:
#    Adoption held to what it promises: a folder holding work becomes a project
#    without anybody registering it, what its card already said survives the
#    registration, residue is left alone, and running it twice changes nothing.
#  User intention (Andrew, 2026-09-07):
#    "All projects should be wired into the warp" — and "all projects should be
#    wired in like this", so none of these tests names a particular project.
# ============================================================================
from __future__ import annotations

from warp2.projects.adopt import Adopt
from warp2.store.projects import CARD, Projects
from warp2.store.store import Store


def _tree(tmp_path):
    root = tmp_path / "tree"
    (root / "projects").mkdir(parents=True)
    store = Store(tmp_path / "state", run="adopt", view_path=tmp_path / "view.sqlite3")
    projects = Projects(store, root)
    return root, store, projects, Adopt(projects, root)


def _place(root, name, card_text="", code=True):
    folder = root / "projects" / name
    folder.mkdir(parents=True, exist_ok=True)
    if code:
        (folder / "thing.py").write_text("VALUE = 1\n", encoding="utf-8")
    if card_text:
        (folder / CARD).write_text(card_text, encoding="utf-8")
    return folder


CARD_TEXT = """# Project: CENTERING_IMAGE

**Path:** projects/centering_image/_project.md

- **What it is for:** Test centering training through image generation.
- **State:** open
- **Areas:** 2 (2 built, 100%)

| Area | What it is for | Artifact | Built |
|---|---|---|---|
| Image model | Build image generation on the Eye structure. | `projects/centering_image/generator.py` | yes |
| Reader evidence | Collect partial reader observations. | `projects/centering_image/readers.py` | yes |

This card is written from the store every time it changes.
"""


def test_a_folder_holding_work_becomes_a_project_without_being_registered(tmp_path):
    """Intention: THE FOLDER IS THE EVIDENCE. CENTERING_IMAGE sat in the tree
    for two days with five built areas and four runs while the store held zero
    facts about it, because registering was a step somebody had to remember."""
    root, store, projects, adopt = _tree(tmp_path)
    _place(root, "somework")
    assert adopt.unknown() == ["somework"]
    report = adopt.sweep()
    assert report["adopted"] == ["somework"]
    assert store.current(subject="project:somework", attr="kind")[0]["value"] == "project"


def test_what_the_card_already_said_survives_being_registered(tmp_path):
    """THE ORDER MATTERS AND THIS IS WHY.

    Intention: `Projects.open` rewrites the card from the store, so a
    hand-written card is destroyed by the act of registering the project it
    describes. Read first, then open — and the areas a person wrote come
    through as areas rather than being lost.
    """
    root, store, projects, adopt = _tree(tmp_path)
    _place(root, "centering_image", CARD_TEXT)
    adopt.sweep()
    standing = projects.state("CENTERING_IMAGE")
    assert standing["areas"] == 2
    assert standing["intention"] == "Test centering training through image generation."
    names = [area["name"] for area in projects.areas("CENTERING_IMAGE")]
    assert names == ["Image model", "Reader evidence"]
    artifacts = [area["artifact"] for area in projects.areas("CENTERING_IMAGE")]
    assert "projects/centering_image/generator.py" in artifacts


def test_the_name_on_the_card_is_kept_and_the_folder_is_not_moved(tmp_path):
    """Intention: a project's name is what a person calls it — BEHEMOTH_EYE —
    and its folder is the slug of that. The title is taken only when it lands
    in the same folder, so a card cannot make `open` create a second folder
    beside the real one."""
    root, store, projects, adopt = _tree(tmp_path)
    _place(root, "centering_image", CARD_TEXT)
    _place(root, "elsewhere", "# Project: SOMETHING ENTIRELY ELSE\n")
    adopt.sweep()
    assert sorted(projects.names()) == ["CENTERING_IMAGE", "elsewhere"]
    assert (root / "projects" / "elsewhere" / CARD).is_file()
    assert not (root / "projects" / "something_entirely_else").exists()


def test_a_folder_with_only_a_test_in_it_is_residue_and_is_left_alone(tmp_path):
    """Intention: `projects/active_projects` and `projects/adaptive_layers-by-
    attention` each held one test file and nothing else on 2026-09-07.
    Adopting residue puts empty projects in the store for the loop to derive
    work about, which is the scaffolding-forever failure this tree exists to
    avoid."""
    root, store, projects, adopt = _tree(tmp_path)
    folder = root / "projects" / "active_projects" / "tests"
    folder.mkdir(parents=True)
    (folder / "test_active_projects.py").write_text("def test_nothing():\n    pass\n",
                                                    encoding="utf-8")
    assert adopt.candidates() == []
    assert adopt.sweep()["adopted"] == []


def test_adopting_twice_changes_nothing(tmp_path):
    """Intention: this runs on every pass of the loop that re-reads the tree.
    A sweep that re-registered what it registered last time would restate every
    project's every area for ever, which is the write-in-a-loop failure the
    change discipline names."""
    root, store, projects, adopt = _tree(tmp_path)
    _place(root, "centering_image", CARD_TEXT)
    adopt.sweep()
    before = len(store.current())
    assert adopt.sweep()["adopted"] == []
    assert len(store.current()) == before


def test_a_card_left_behind_by_facts_stated_elsewhere_is_made_true_again(tmp_path):
    """THE DEFECT THAT STARTED ALL OF THIS, PREVENTED FROM RETURNING.

    Intention: the card is the readable face and the store is the truth, and
    that was only ever enforced at the moment a project or an area was added.
    An area stated any other way — a merged contribution, a repair — left the
    card saying something the store does not, which is exactly what
    CENTERING_IMAGE's hand-written card was.
    """
    root, store, projects, adopt = _tree(tmp_path)
    _place(root, "centering_image", CARD_TEXT)
    adopt.sweep()
    assert adopt.refresh() == []
    store.assert_fact("area:centering_image/late", "has", attr="kind", value="area")
    store.assert_fact("area:centering_image/late", "has", attr="name", value="Late area")
    store.assert_fact("area:centering_image/late", "has", attr="user_intention",
                      value="stated by a contribution, not by add_area")
    store.assert_fact("area:centering_image/late", "has", attr="artifact",
                      value="projects/centering_image/late.py")
    store.assert_fact("project:centering_image", "contains", "area:centering_image/late")
    assert adopt.sweep()["refreshed"] == ["CENTERING_IMAGE"]
    card = (root / "projects" / "centering_image" / CARD).read_text(encoding="utf-8")
    assert "Late area" in card
    assert "**Areas:** 3" in card


def test_a_card_that_cannot_be_made_to_agree_is_not_rewritten_for_ever(tmp_path):
    """DEFECT 32, AND THE OLD GRAPH IS FULL OF WHAT TRIGGERS IT.

    Intention: the card is a markdown table, so an intention containing a `|`
    splits into extra cells and can never read back as what was written. Every
    intention in WARP's graph was written by a model with no reason to avoid
    one. Without this the sweep rewrites that card on every indexing pass, for
    ever, on a tree that lives on OneDrive.
    """
    root, store, projects, adopt = _tree(tmp_path)
    _place(root, "centering_image", CARD_TEXT)
    adopt.sweep()
    projects.add_area("CENTERING_IMAGE", "Piped",
                      "an intention with a | in it, which the table cannot hold")
    assert adopt.refresh() == ["CENTERING_IMAGE"]
    assert store.current(subject="project:centering_image", attr="card_cannot_agree")
    # And it is left alone from then on, rather than rewritten every pass.
    assert adopt.refresh() == []


def test_and_the_card_repairs_itself_once_the_facts_change(tmp_path):
    """Intention: a bare flag would silence the project for ever, including
    after the area that broke the table is gone. The mark is signed with the
    facts it failed on, so it stops applying the moment they move."""
    root, store, projects, adopt = _tree(tmp_path)
    _place(root, "centering_image", CARD_TEXT)
    adopt.sweep()
    projects.add_area("CENTERING_IMAGE", "Piped", "an intention with a | in it")
    adopt.refresh()
    assert adopt.refresh() == []
    projects.add_area("CENTERING_IMAGE", "Ordinary", "an intention the table can hold")
    assert adopt.refresh() == ["CENTERING_IMAGE"]

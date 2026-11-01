# WARP2/warp2/projects/adopt.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/projects/adopt.py
#  Used by   : warp2/work/loop.py, on the pass that re-reads the tree.
#  Uses      : warp2/store/projects.py (the one owner of what a project is),
#              warp2/projects/card.py (reads the face before the store rewrites
#              it); stdlib pathlib.
#  Description:
#    A folder under `projects/` that the store has never heard of is registered
#    from what is already written in it. Nothing is invented: the name, the
#    purpose and the areas are read off the card, and a folder with no card
#    becomes a project with no areas rather than a project with guessed ones.
#  User intention (Andrew, 2026-09-07):
#    "All projects should be wired into the warp" — and "all projects should be
#    wired in like this", so the mechanism is general.
#    THE MEASURED REASON: CENTERING_IMAGE was placed in the tree on 2026-09-06
#    and by 2026-09-07 had five built areas, four runs and 426 MB of state, and
#    the store held ZERO facts about it. Registering by hand is a step somebody
#    has to remember, and this is the second time it was not remembered.
#  Principles: Adaptive — the limit is removed rather than raised: a project is
#    registered because its folder is there, so there is no state in which the
#    tree holds a project the store does not. Clean — adoption reads and states,
#    and owns no facts of its own.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.projects import card
from warp2.store.projects import CARD, PROJECTS
from warp2.util import sha256_hex


class Adopt:
    """Registers the projects that are in the tree and not in the store.

    Intention: THE FOLDER IS THE EVIDENCE. Everything else about a project can
    be argued with — whether its areas are right, whether its card is current —
    but a folder full of code under `projects/` is a thing being built, and a
    store that does not know it exists cannot slice context for it, cannot
    derive work about it, and cannot say what its runs did.
    """

    def __init__(self, projects, root) -> None:
        """Intention: keep the project register and the root folder that adopted projects live under."""
        self.projects = projects
        self.root = Path(root)

    # -- what is there -------------------------------------------------------

    # Intention: WHAT LOOKS LIKE A PROJECT, decided by content and not by a
    # list. A folder holding a card, or holding code that is not a test, is
    # somebody's work. A folder holding one test file and nothing else is
    # residue — `projects/active_projects` and `projects/adaptive_layers-by-
    # attention` are both exactly that on 2026-09-07 — and adopting residue
    # would put empty projects in the store for the loop to derive work about.
    def candidates(self) -> list:
        """Every folder under `projects/` that holds somebody's work."""
        home = self.root / PROJECTS
        if not home.is_dir():
            return []
        found = []
        for folder in sorted(p for p in home.iterdir() if p.is_dir()):
            if folder.name.startswith((".", "_")):
                continue
            if (folder / CARD).is_file():
                found.append(folder.name)
                continue
            # Intention: ASK WHETHER ONE EXISTS, not for all of them. This
            # walks a folder that may hold thousands of files, on every
            # indexing pass, to answer a yes-or-no question — and the answer is
            # usually found in the first few entries.
            code = (path for path in folder.rglob("*.py")
                    if "tests" not in path.parts and "__pycache__" not in path.parts
                    and not path.name.startswith("test_"))
            if next(code, None) is not None:
                found.append(folder.name)
        return found

    # Intention: KNOWN IS DECIDED BY HOME, NOT BY NAME. A project's name is
    # what a person calls it — BEHEMOTH_EYE — and its folder is the slug of
    # that. Comparing folder names to project names would have adopted every
    # project in the tree a second time.
    def unknown(self) -> list:
        """The candidate folders the store holds no project for."""
        registered = {self.projects.home(name).name for name in self.projects.names()}
        return [name for name in self.candidates() if name not in registered]

    # -- taking one in -------------------------------------------------------

    # Intention: READ THE CARD BEFORE OPENING, because opening writes the card.
    # `Projects.open` rewrites `_project.md` from the store, so a hand-written
    # card that has not been read yet is destroyed by the act of registering
    # the project it describes. Found by reasoning about the order rather than
    # by losing CENTERING_IMAGE's five stated areas, which is the only reason
    # it is written down here.
    def take_in(self, name: str) -> dict:
        """Register one folder, from whatever its card already says."""
        folder = self.root / PROJECTS / name
        text = ""
        if (folder / CARD).is_file():
            text = (folder / CARD).read_text(encoding="utf-8", errors="replace")
        # Intention: the person's name for it, but only when it lands in the
        # same folder. A title whose slug points somewhere else would make
        # `open` create a second folder beside the real one.
        called = card.title(text)
        if not called or self.projects.home(called).name != name:
            called = name
        made = self.projects.open(called, intention=card.intention(text),
                                  source=str((folder / CARD).name) if text else "")
        added = []
        for area in card.areas(text):
            made_area = self.projects.add_area(called, area["name"], area["intention"],
                                               artifact=area["artifact"])
            added.append(made_area["area"])
        return {"project": made["project"], "name": called,
                "home": made["home"], "areas": added,
                "from_card": bool(text)}

    # -- keeping the face true -----------------------------------------------

    # Intention: THE CARD IS THE READABLE FACE AND THE STORE IS THE TRUTH, and
    # that rule was only ever enforced at the moment a project or an area was
    # added. Facts stated any other way — a merged contribution, a repair —
    # left the card behind saying something the store does not, which is the
    # exact defect CENTERING_IMAGE's hand-written card was. Rewritten only when
    # the card and the facts actually disagree, because rewriting ten files on
    # every indexing pass is sync churn for nothing.
    def refresh(self) -> list:
        """Rewrite the card of any project whose face no longer matches its facts."""
        stale = []
        for name in self.projects.names():
            if self._settled_for_now(name) or not self._disagrees(name):
                continue
            # Intention: DEFECT 32 — A CARD THAT CANNOT BE MADE TO AGREE MUST
            # NOT BE REWRITTEN FOR EVER. The card is a markdown table, so an
            # area intention containing a `|` splits into extra cells and can
            # never read back as what was written — and every intention in the
            # old WARP graph was written by a model that had no reason to avoid
            # one. Rewriting a file on every indexing pass, on a tree that
            # lives on OneDrive, is the churn this whole method exists to
            # avoid. So it is written ONCE, checked, and if it still disagrees
            # that is stated as a fact about the project and left alone.
            self.projects.write_card(name)
            stale.append(name)
            if self._disagrees(name):
                # Intention: THE MARK CARRIES WHAT IT WAS TRUE OF. A bare flag
                # would silence this project for ever, including after the area
                # that broke the table is fixed or removed. Signed with the
                # facts it failed on, it stops applying the moment they change,
                # so the card repairs itself without anyone clearing anything.
                self.projects.store.assert_fact(
                    _project_subject(self.projects, name), "has",
                    attr="card_cannot_agree", value=self._signature(name))
        return stale

    # Intention: skip only while the thing that could not be written is the same
    # thing. Read before the comparison, because a project already known not to
    # fit its card should not even be compared.
    def _settled_for_now(self, name: str) -> bool:
        marked = self.projects.store.current(
            subject=_project_subject(self.projects, name), attr="card_cannot_agree")
        return bool(marked) and str(marked[0]["value"]) == self._signature(name)

    # Intention: what the card would have to say, as one short string, so "the
    # facts have changed" is a comparison rather than a judgement.
    def _signature(self, name: str) -> str:
        rows = [(row["name"], row["intention"], row["artifact"])
                for row in self.projects.areas(name)]
        rows.append(("", self.projects.state(name)["intention"] or "", ""))
        return sha256_hex(repr(rows).encode("utf-8"))[:16]

    # Intention: one comparison, asked twice — before writing and after — so the
    # writing and the checking cannot drift into asking different questions.
    def _disagrees(self, name: str) -> bool:
        path = self.projects.home(name) / CARD
        text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        said = [(row["name"], row["intention"], row["artifact"]) for row in card.areas(text)]
        true = [(row["name"], row["intention"], row["artifact"])
                for row in self.projects.areas(name)]
        return said != true or card.intention(text) != self.projects.state(name)["intention"]

    # Intention: NO CAP AND NO BUDGET, because the thing being counted is
    # folders a person made. It is bounded by how many projects exist, which is
    # the design bounding it rather than a number bounding it — and a limit
    # here would mean a tree could hold a project the store never got round to.
    def sweep(self) -> dict:
        """Register every project the store has not heard of, and true up the faces."""
        taken = []
        for name in self.unknown():
            taken.append(self.take_in(name))
        return {"adopted": [row["name"] for row in taken],
                "areas": sum(len(row["areas"]) for row in taken),
                "refreshed": self.refresh(),
                "known": len(self.projects.names())}


# Intention: the project's subject, derived from its home the way the board
# derives it — the same one owner of the slug, and not a second spelling.
def _project_subject(projects, name: str) -> str:
    return f"project:{projects.home(name).name}"

# WARP2/warp2/work/side/components.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/components.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/capability/components.py (ComponentBook, ComponentSearch), projects/behemoth_eye/eye/grown.py
#              (Grown), projects/behemoth_eye/eye/warp_eye.py (EyeBook), warp2/work/side/step.py,
#              warp2/work/side/asked_child.py (put_down_picture_work), warp2/work/side/true_image_lessons.py
#              (UNTRAINED_TURN_SECONDS).
#  Description:
#    One turn of the component search: the concept pair furthest over the Eye's average pair has its parts
#    named by the small models, found by search and taught to the Eye as concepts of their own, in a
#    child process (the Eye's memory ends with the child). What grew is noted in the components book by whoever
#    had the Eye open (EyeTrial, after its lesson: ComponentBook.saw), so the runner never opens the Eye to
#    look, and each growth is answered once. Nothing grown, nothing to do.
#  User intention (Andrew, 2026-11-05 17:37): "We need to have a component search for when a concept pair
#    grows ... It should do a search for those prerequisite concepts."
# ============================================================================
"""The component search as a side step."""
from __future__ import annotations

from warp2.work.side.step import Step


class ComponentSearchInChild:
    """Intention: the search for one grown concept, made of paths and words only, so it crosses into a child."""

    def __init__(self, root, state, concept: str) -> None:
        """Intention: where the tree and the state are, and which concept grew."""
        self.root, self.state, self.concept = str(root), str(state), str(concept)

    def __call__(self) -> dict:
        """Intention: inside its own turn: the search run on the Eye opened here; the Eye saved; the book noted."""
        from projects.behemoth_eye.eye.turn_clock import turn
        from projects.behemoth_eye.eye.warp_eye import EyeBook
        from warp2.capability.components import ComponentSearch
        from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
        search = ComponentSearch(self.root, self.state)
        book = EyeBook(self.state)
        with turn(float(UNTRAINED_TURN_SECONDS)):
            said = search.run(book, self.concept)
        # Intention (2026-11-07): forced - a paced save only marked the Eye unsaved and the child ended with it unwritten.
        book.warp.save(force=True)
        search.book.answered(self.concept)
        search.book.saw(book.warp.eye, parts=getattr(book.warp, "parts", {}))
        return dict(said, in_child=True)


class ComponentsStep(Step):
    """Search for the parts of the concept that grew most."""

    verb = "search_components_for_grown_concepts"
    target = "component:eye"
    produced = ("state:capability", "store:facts")
    learning = True

    def grown(self) -> list:
        """Intention: [(concept, before, now)] pending in the components book — noted by the try or lesson that had
        the Eye open (ComponentBook.saw), so the runner never opens the Eye to look."""
        from warp2.capability.components import ComponentBook
        return ComponentBook(self.shared.state).pending()

    def child(self):
        """Intention: the biggest growth goes to a child; nothing grown, nothing to run."""
        if getattr(self.shared, "state", None) is None:
            return None
        # Intention (2026-11-06; measured: three turns of ~200 s each opened the Eye in a child only to answer
        # "pictures only"): every pending concept not read from pictures is answered here, from parts.json, without
        # the Eye - all of them this turn, since each costs one file read; the first picture concept gets the child.
        from warp2.capability.components import ComponentBook
        book = ComponentBook(self.shared.state)
        self._answered = []
        for row in self.grown():
            concept = str(row[0])
            kind = self.kind_of(concept)
            if kind and kind not in ("image", "picture"):
                book.answered(concept)
                self._answered.append({"concept": concept, "parts": [], "why": f"a {kind} concept; parts are found as pictures only, so far"})
                continue
            if self._answered:
                book.save()
            self._grew = tuple(row)
            return ComponentSearchInChild(self.shared.root, self.shared.state, concept)
        if self._answered:
            book.save()
        return None

    def kind_of(self, concept: str) -> str:
        """Intention: what the concept's part reads, from parts.json beside the Eye (no Eye opened); "" when unknown."""
        import json
        from pathlib import Path
        task = str(concept).rsplit(": ", 1)[0]
        try:
            parts = json.loads((Path(self.shared.state) / "models" / "eye" / "parts.json").read_text(encoding="utf-8"))
            page = parts.get(task) if isinstance(parts, dict) else None
            return str(page.get("kind", "")) if isinstance(page, dict) else ""
        except Exception:  # noqa: BLE001 — no parts file yet, or an unreadable one, is unknown
            return ""

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child's Eye reads the latest work."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's copy dropped (the child's save is newer); said in the thread and to the KG."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)
        if not isinstance(value, dict):
            return
        grew = getattr(self, "_grew", None) or (value.get("concept", ""), 0, 0, "", 0)
        concept, before, now, side, average = (tuple(grew) + ("", 0))[:5]
        taught = value.get("taught") or {}
        prior = value.get("prior") or {}
        words = (", ".join(f"{p} ({n} pictures)" for p, n in taught.items()) if taught
                 else str(value.get("why", "nothing taught")))
        self.shared.tell(f"'{concept}' is bigger than the average pair ({side} side {now} nodes, average {average};"
                         f" was {before} when last looked at), so its parts were searched: "
                         f"{', '.join(value.get('parts') or []) or 'none named'}; already concepts: "
                         f"{', '.join(prior.values()) or 'none'}; taught: {words}")
        store = getattr(getattr(self.shared, "loop", None), "store", None)
        if store is not None:
            subject = f"concept:{concept}"
            store.assert_fact(subject, "has", attr="bigger_than_average", value=f"{side} {now} vs {average}")
            store.assert_fact(subject, "has", attr="parts", value=", ".join(value.get("parts") or [])[:300])
            store.assert_fact(subject, "has", attr="parts_taught", value=", ".join(taught)[:300])

    def body(self) -> dict:
        """Intention: a concept answered without the Eye is said here; otherwise nothing was over the average."""
        answered = getattr(self, "_answered", None) or []
        for said in answered:
            self._grew = None
            self.after_child(said)
        if answered:
            return {"said": "answered without opening the Eye", "concepts": [a["concept"] for a in answered]}
        return {"said": "no concept was over the average since the last look"}

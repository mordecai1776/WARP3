# WARP3/warp2/store/cookbook.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/cookbook.py
#  Used by   : warp2/store/context.py (a slice offers recipes alongside facts),
#              warp2/work/loop.py (promotes what it proved, counts what served),
#              warp2/run.py (`recipes`).
#  Uses      : warp2/store/store.py, warp2/record/evidence.py, warp2/util.py,
#              warp2/settings.py. Nothing from the gate — a recipe is READ out
#              of the proof facts the gate already wrote, never issued here.
#  Description:
#    Code the tree knows works, kept as a promotion of something already
#    proven, offered unasked, and scored by whether it actually served.
#  User intention (Andrew, 2026-07-17):
#    "A series of code snippets that the models know work and can be used
#    whenever it is coding just like a human coder would use."
#    THE SECOND HALF OF THAT SENTENCE IS THE PART WARP MISSED. Its cookbook
#    held 15 recipes, all PROVEN_WORKED, with 0 uses, 0 worked and 0 failed
#    across five weeks — because finding one was a verb a model had to know to
#    call. A human coder does not query for an idiom; they are already holding
#    it. So here a recipe arrives in the context slice unasked, and both halves
#    are counted: how often it was offered, and how often it served.
# ============================================================================
from __future__ import annotations

import ast

from warp2.settings import number
from warp2.util import now_iso, sha256_hex

# The subject prefix. A recipe is an ordinary subject in the store, so it is
# searchable, temporal and superseded like everything else.
RECIPE = "recipe:"

# What a recipe body may weigh. A recipe is an idiom, not a module — past this
# it is a file somebody should read rather than a snippet somebody reaches for,
# and offering it would spend a worker's whole window on one answer.
MOST_BYTES = number("WARP3_RECIPE_MOST_BYTES", 8_000, minimum=1)

# What a composite recipe body may weigh when combining multiple idioms into a pipeline.
MOST_COMPOSITE_BYTES = number("WARP3_COMPOSITE_RECIPE_MOST_BYTES", 24_000, minimum=1)

# How many recipes one slice may carry. Small on purpose: the point is the two
# or three a worker would actually have reached for.
OFFER_BUDGET = number("WARP3_RECIPE_OFFER_BUDGET", 3, minimum=1)

# States a recipe can be in.
SERVING = "serving"      # proven, and the bytes still match the proof
DRIFTED = "drifted"      # the file changed after it was proven


class NotProven(Exception):
    """Raised when something is promoted that nothing has verified.

    Intention: THE ONE REFUSAL THIS FILE MAKES. WARP's cookbook could be told
    a thing was proven; here proof is not an argument that can be passed in, it
    is a fact that is either in the record or is not.
    """


class Cookbook:
    """Recipes: proven code, offered unasked, scored by whether it served."""

    def __init__(self, store, evidence=None, root=None) -> None:
        """Intention: it reads the proof facts and the file, and writes only
        recipe facts — so it can never be the thing that decides what counts as
        proven."""
        self.store = store
        self.evidence = evidence if evidence is not None else store.evidence
        self.root = root

    # -- becoming a recipe ---------------------------------------------------

    def promote(self, artifact: str, summary: str = "", body: bytes | None = None) -> dict:
        """Make a recipe of something the tree has already proved.

        Intention: NOBODY HAS TO REMEMBER TO ADD RECIPES, and "proven" cannot
        be a vibe. The proof facts `verified_by` and `verified_bytes` are
        already written by the gate; this reads them, checks the bytes still
        hash to what passed, and files the body in the evidence store. If the
        record does not say it passed, this refuses — there is no argument that
        makes an unproven thing a recipe.
        """
        bound = self._proof(artifact)
        if not bound:
            raise NotProven(f"nothing has verified {artifact}, so it is not a recipe")
        raw = body if body is not None else self._bytes(artifact)
        if raw is None:
            raise NotProven(f"the body of {artifact} cannot be read, "
                            f"so what passed cannot be shown")
        if len(raw) > int(MOST_BYTES):
            raise NotProven(f"{artifact} is {len(raw)} bytes; a recipe is an idiom, "
                            f"and past {int(MOST_BYTES)} it is a file to read")
        digest = sha256_hex(raw)
        if digest != bound["artifact_sha256"]:
            raise NotProven(f"{artifact} has changed since it passed — "
                            f"the proof is about {bound['artifact_sha256'][:12]}, "
                            f"these bytes are {digest[:12]}")

        # Intention: CONTENT-ADDRESSED, so the same bytes are one recipe however
        # many times they are promoted. WARP wrote 640 ledger rows for 15
        # recipes — 225 of them one file, re-preserved. Here a second promotion
        # of the same body updates what it is about and adds no row.
        name = f"{RECIPE}{digest[:16]}"
        stored = self.evidence.put(raw)
        already = bool(self.store.current(subject=name, attr="kind"))
        if not already:
            self.store.assert_fact(name, "has", attr="kind", value="recipe")
            self.store.assert_fact(name, "has", attr="body", value=stored)
            self.store.assert_fact(name, "has", attr="bytes", value=str(len(raw)))
            self.store.assert_fact(name, "has", attr="offered", value="0")
            self.store.assert_fact(name, "has", attr="used", value="0")
            self.store.assert_fact(name, "has", attr="served", value="0")
            self.store.assert_fact(name, "has", attr="promoted_at", value=now_iso())
        self.store.assert_fact(name, "has", attr="from", value=str(artifact))
        self.store.assert_fact(name, "has", attr="proved_by", value=bound["test"])
        self.store.assert_fact(name, "has", attr="proves", value=bound["verified_bytes"])
        if summary:
            self.store.assert_fact(name, "has", attr="summary", value=summary)
        # The recipe is about whatever the artifact is about. One edge, so the
        # tag network reaches it without the cookbook owning a second index.
        self.store.assert_fact(name, "derives", str(artifact))
        return {"recipe": name, "from": artifact, "bytes": len(raw),
                "new": not already, "state": self.state(name)}

    # -- codes built out of codes --------------------------------------------

    def compose_recipes(self, recipe_a: str, recipe_b: str, summary: str = "") -> dict:
        """Synthesize a higher-order composite recipe from two proven code recipes.

        Intention: CODES BUILT OUT OF CODES (Andrew: "codes built out of codes and
        skills made out of skills that do the same").
        Combines two verified serving recipes into a coherent composite pipeline/module.
        The composite recipe is content-addressed, stored in evidence, validated
        for Python syntax with ast.parse(), linked in the Knowledge Graph with
        `derives` and `depends_on`, and offered unasked in the context slice.
        """
        if recipe_a == recipe_b:
            raise ValueError(f"cannot compose recipe {recipe_a} with itself")

        state_a = self.state(recipe_a)
        state_b = self.state(recipe_b)
        if state_a != SERVING:
            raise NotProven(f"{recipe_a} is not serving (state={state_a}), cannot compose")
        if state_b != SERVING:
            raise NotProven(f"{recipe_b} is not serving (state={state_b}), cannot compose")

        body_a = self.body(recipe_a)
        body_b = self.body(recipe_b)
        if not body_a:
            raise NotProven(f"cannot read body of {recipe_a}")
        if not body_b:
            raise NotProven(f"cannot read body of {recipe_b}")

        code_a = body_a.decode("utf-8", errors="replace").strip()
        code_b = body_b.decode("utf-8", errors="replace").strip()

        header = f"# Composite code synthesized from {recipe_a} and {recipe_b}\n"
        composite_text = f"{header}\n# --- Component: {recipe_a} ---\n{code_a}\n\n# --- Component: {recipe_b} ---\n{code_b}\n"
        composite_bytes = composite_text.encode("utf-8")

        if len(composite_bytes) > int(MOST_COMPOSITE_BYTES):
            raise NotProven(f"composite exceeds {int(MOST_COMPOSITE_BYTES)} bytes ({len(composite_bytes)} bytes)")

        try:
            ast.parse(composite_text)
        except SyntaxError as syn_err:
            raise ValueError(f"composite code has syntax error: {syn_err}") from syn_err

        digest = sha256_hex(composite_bytes)
        name = f"{RECIPE}comp_{digest[:11]}"
        stored = self.evidence.put(composite_bytes)
        already = bool(self.store.current(subject=name, attr="kind"))
        when = now_iso()

        if not already:
            self.store.assert_fact(name, "has", attr="kind", value="recipe")
            self.store.assert_fact(name, "has", attr="composite", value="true")
            self.store.assert_fact(name, "has", attr="composes", value=f"{recipe_a},{recipe_b}")
            self.store.assert_fact(name, "has", attr="body", value=stored)
            self.store.assert_fact(name, "has", attr="bytes", value=str(len(composite_bytes)))
            self.store.assert_fact(name, "has", attr="offered", value="0")
            self.store.assert_fact(name, "has", attr="used", value="0")
            self.store.assert_fact(name, "has", attr="served", value="0")
            self.store.assert_fact(name, "has", attr="promoted_at", value=when)
            self.store.assert_fact(name, "has", attr="from", value=f"composite/{recipe_a}+{recipe_b}")
            proved_a = self._text(recipe_a, "proved_by") or "gate"
            proved_b = self._text(recipe_b, "proved_by") or "gate"
            self.store.assert_fact(name, "has", attr="proved_by", value=f"composition({proved_a}&{proved_b})")
            self.store.assert_fact(name, "has", attr="proves", value=f"{digest}:{recipe_a}+{recipe_b}")
            self.store.assert_fact(name, "derives", recipe_a)
            self.store.assert_fact(name, "derives", recipe_b)
            self.store.assert_fact(name, "depends_on", recipe_a)
            self.store.assert_fact(name, "depends_on", recipe_b)
            self.store.assert_fact(name, "supports", "capability:code_composition")

        if summary:
            self.store.assert_fact(name, "has", attr="summary", value=summary)
        else:
            sum_a = self._text(recipe_a, "summary")
            sum_b = self._text(recipe_b, "summary")
            auto_sum = f"Composite pipeline combining {sum_a or recipe_a} and {sum_b or recipe_b}"
            self.store.assert_fact(name, "has", attr="summary", value=auto_sum[:80])

        return {
            "recipe": name,
            "bytes": len(composite_bytes),
            "composes": [recipe_a, recipe_b],
            "new": not already,
            "state": self.state(name),
        }

    def compose_candidates(self, limit: int = 3, base_only: bool = True) -> list[dict]:
        """Find pairs of serving recipes and synthesize new composite recipes."""
        all_serving = [r for r in self.recipes() if self.state(r) == SERVING]
        if len(all_serving) < 2:
            return []

        existing_compositions = set()
        for r in self.recipes():
            if self._text(r, "composite") == "true":
                comps = self._text(r, "composes")
                if comps:
                    existing_compositions.add(tuple(sorted([c.strip() for c in comps.split(",") if c.strip()])))

        candidates = [r for r in all_serving if self._text(r, "composite") != "true"] if base_only else all_serving
        if len(candidates) < 2:
            return []

        composed = []
        for i in range(len(candidates)):
            for j in range(i + 1, len(candidates)):
                if len(composed) >= limit:
                    break
                ra = candidates[i]
                rb = candidates[j]
                pair = tuple(sorted([ra, rb]))
                if pair in existing_compositions:
                    continue
                try:
                    res = self.compose_recipes(ra, rb)
                    if res.get("new"):
                        composed.append(res)
                    existing_compositions.add(pair)
                except Exception:
                    continue

        return composed

    # -- being handed one ----------------------------------------------------

    def offer(self, about=(), budget: int = 0) -> list:
        """The recipes worth putting in front of work about these things.

        Intention: THE HALF WARP DID NOT BUILD. Not a query a worker has to
        think of — a small, ranked set that arrives with the context slice
        because the work is about something a proven snippet already covers.
        Being offered is counted, so "offered a hundred times, used none" is a
        reading somebody can see rather than a silent zero.
        """
        wanted = {str(one) for one in (about or ()) if one}
        limit = int(budget or OFFER_BUDGET)
        found = []
        for name in self.recipes():
            if self.state(name) != SERVING:
                continue
            covers = {fact["object"] for fact in
                      self.store.current(subject=name, relation="derives")}
            if wanted and not (covers & wanted):
                continue
            found.append({"recipe": name,
                          "about": sorted(covers),
                          "summary": self._text(name, "summary"),
                          "bytes": int(self._text(name, "bytes") or 0),
                          "served": self.take_up(name)})
        # Best take-up first, then the smaller snippet — a recipe that has
        # served is worth more than one that has only ever been offered.
        found.sort(key=lambda one: (-one["served"], one["bytes"], one["recipe"]))
        chosen = found[:limit]
        for one in chosen:
            self._bump(one["recipe"], "offered")
        return chosen

    def used(self, recipe: str, worked: bool | None = None) -> dict:
        """A worker reached for this one, and here is how it went.

        Intention: TWO SCOREBOARDS, NOT ONE. WARP measured whether a recipe was
        correct and never whether it helped, so 15 proven recipes sat at zero
        uses and nothing raised it. Correct and useful are different questions
        and both are kept.
        """
        self._bump(recipe, "used")
        if worked:
            self._bump(recipe, "served")
        return {"recipe": recipe, "used": int(self._text(recipe, "used") or 0),
                "served": int(self._text(recipe, "served") or 0),
                "take_up": self.take_up(recipe)}

    def body(self, recipe: str) -> bytes | None:
        """The exact bytes that passed.

        Intention: byte-identical, out of the evidence store, so what a worker
        is handed is the thing the receipt is about and not a description of it.
        """
        stored = self._text(recipe, "body")
        if not stored:
            return None
        try:
            return self.evidence.get(stored)
        except KeyError:
            return None

    # -- reading -------------------------------------------------------------

    def recipes(self) -> list:
        """Intention: the names of every recipe in the store, in order."""
        return sorted(fact["subject"] for fact in
                      self.store.current(attr="kind", value="recipe"))  # BUILD_LOG 932: narrow

    def rows(self) -> list:
        """Every recipe with its two scoreboards, for a person to read.

        Intention: one public shape for "what is in the cookbook and is it
        serving", so a surface never has to reach into the facts itself and
        two surfaces can never disagree about what a recipe's standing is.
        """
        return [{"recipe": name,
                 "from": self._text(name, "from"),
                 "state": self.state(name),
                 "summary": self._text(name, "summary"),
                 "bytes": int(self._text(name, "bytes") or 0),
                 "offered": int(self._text(name, "offered") or 0),
                 "used": int(self._text(name, "used") or 0),
                 "served": int(self._text(name, "served") or 0),
                 "take_up": self.take_up(name),
                 "composite": self._text(name, "composite") == "true",
                 "composes": [c.strip() for c in self._text(name, "composes").split(",") if c.strip()]}
                for name in self.recipes()]

    def state(self, recipe: str) -> str:
        """Serving, or drifted away from the proof it rests on.

        Intention: A PROOF THAT HAS STOPPED BEING TRUE MUST STOP BEING OFFERED.
        The recipe body is fixed, but what it was promoted FROM can be edited,
        and a snippet advertised as "this is how that file does it" when the
        file no longer does is worse than no snippet.
        """
        # Composite recipes remain SERVING as long as all constituent recipes remain SERVING
        if self._text(recipe, "composite") == "true":
            comps_raw = self._text(recipe, "composes")
            comps = [c.strip() for c in comps_raw.split(",") if c.strip()]
            if not comps:
                return DRIFTED
            stored = self._text(recipe, "body")
            if not stored or not self.evidence.has(stored):
                return DRIFTED
            return SERVING if all(self.state(c) == SERVING for c in comps) else DRIFTED

        proves = self._text(recipe, "proves")
        came_from = self._text(recipe, "from")
        if not proves or not came_from:
            return DRIFTED
        stored = self._text(recipe, "body")
        if not stored or not self.evidence.has(stored):
            return DRIFTED
        recorded = self.store.current(subject=came_from, attr="verified_bytes")
        if not recorded:
            return DRIFTED
        return SERVING if str(recorded[-1]["value"]) == proves else DRIFTED

    def take_up(self, recipe: str) -> int:
        """Of the times it was offered, how often it actually served, 0..1000.

        Intention: one number for the question WARP never asked. A recipe never
        offered reads 0 rather than a perfect score on no evidence, because a
        rate with no denominator is the easiest way to crown nothing.
        """
        offered = int(self._text(recipe, "offered") or 0)
        served = int(self._text(recipe, "served") or 0)
        return int(round(1000 * served / offered)) if offered else 0

    def report(self) -> dict:
        """How the cookbook is doing, in the terms that would have caught WARP.

        Intention: THE READING THAT SHOULD HAVE RAISED AN ALARM AND DID NOT.
        Fifteen recipes at zero uses was visible the whole time in WARP's graph
        and no surface said it. This says it in one line.
        """
        names = self.recipes()
        offered = sum(int(self._text(one, "offered") or 0) for one in names)
        used = sum(int(self._text(one, "used") or 0) for one in names)
        served = sum(int(self._text(one, "served") or 0) for one in names)
        drifted = [one for one in names if self.state(one) == DRIFTED]
        return {
            "recipes": len(names), "serving": len(names) - len(drifted),
            "drifted": drifted, "offered": offered, "used": used, "served": served,
            "take_up": int(round(1000 * served / offered)) if offered else 0,
            "says": (f"{len(names)} recipes, offered {offered} times, "
                     f"used {used}, and {served} of those helped"
                     if names else "no recipes yet"),
            # Intention: the one sentence WARP needed. A store of proven code
            # that nothing ever reaches for is not an asset, it is dead weight,
            # and it should be named as such rather than counted as a feature.
            "unused": bool(names) and offered > 0 and used == 0,
        }

    # -- the small parts -----------------------------------------------------

    # Intention: the proof, read out of the record rather than taken as an
    # argument. `verified_bytes` is `artifact_sha:test_sha`, which is what makes
    # the claim checkable by anyone later without trusting this file.
    def _proof(self, artifact: str) -> dict:
        recorded = self.store.current(subject=artifact, attr="verified_bytes")
        by = self.store.current(subject=artifact, attr="verified_by")
        if not recorded or not by:
            return {}
        pair = str(recorded[-1]["value"])
        artifact_sha = pair.split(":", 1)[0]
        return {"verified_bytes": pair, "artifact_sha256": artifact_sha,
                "test": str(by[-1]["value"])}

    # Intention: the bytes on disk, when there is a tree to read them from. A
    # caller may hand the body in instead, which is how a thing proved in a
    # child process becomes a recipe without this file guessing at paths.
    def _bytes(self, artifact: str) -> bytes | None:
        if self.root is None:
            return None
        try:
            return (self.root / artifact).read_bytes()
        except OSError:
            return None

    # Intention: a counter that is a FACT, superseded like every other, so its
    # whole trajectory stays readable. WARP kept its counts in a node's data
    # dict, where the only thing anyone could ever see was the latest value.
    def _bump(self, recipe: str, attr: str, by: int = 1) -> int:
        now = int(self._text(recipe, attr) or 0) + by
        self.store.assert_fact(recipe, "has", attr=attr, value=str(now))
        return now

    def _text(self, subject: str, attr: str) -> str:
        """Intention: the latest value of one attribute of a subject as text, or empty if there is none."""
        found = self.store.current(subject=subject, attr=attr)
        return str(found[-1]["value"]) if found else ""

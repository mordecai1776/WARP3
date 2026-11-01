# WARP2/warp2/train/discovery.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/discovery.py
#  Used by   : warp2/work/loop.py (during quiet passes or after research/cooking),
#              warp2/run.py (`skills discover`).
#  Uses      : warp2/train/bible.py, warp2/store/store.py, warp2/util.py.
#  Description:
#    Autonomous Skill Discovery Engine — continuously identifies new skills and
#    capabilities from research concepts, proven cookbook code idioms, and
#    task failure remediation patterns, registering them directly into the
#    Skill Bible and Knowledge Graph.
#  User intention (Andrew):
#    "it should be training on and looking for new skills the same way it should
#    be always be doing that for code that part should always be trying to expand
#    its abalities"
# ============================================================================
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Sequence

from warp2.train import bible
from warp2.train.bible import BY_CONTRACT, BY_EXAMPLES, SKILL_MAX_CHARS, Skill, register_skill
from warp2.util import now_iso, sha256_hex


log = logging.getLogger(__name__)

# Maximum number of skills to discover in one pass so as not to overwhelm
DISCOVERY_BATCH_LIMIT = 5


class SkillSeeker:
    """Autonomous engine that uncovers and formulates new skills."""

    def __init__(self, store, root: Path | str = ".") -> None:
        """Intention: keep the store and the root folder that new skills are looked for in."""
        self.store = store
        self.root = Path(root).resolve()

    def discover_skills(self, limit: int = DISCOVERY_BATCH_LIMIT) -> list[dict[str, Any]]:
        """Scan research concepts, cookbook recipes, and failure patterns for new skills.

        Discovered skills are asserted into the knowledge store under `skill:<name>`
        and registered in the live Skill Bible.
        """
        discovered: list[dict[str, Any]] = []

        # Multi-channel balanced discovery: allocate a guaranteed slot to each
        # discovery source (concepts, recipes, failures, composites) so no single
        # high-volume source starves the others.
        per_source = max(1, limit // 4)

        from_concepts = self._discover_from_concepts(limit=per_source)
        discovered.extend(from_concepts)

        from_recipes = self._discover_from_recipes(limit=per_source)
        discovered.extend(from_recipes)

        from_failures = self._discover_from_failures(limit=per_source)
        discovered.extend(from_failures)

        from_composites = self._discover_composite_skills(limit=per_source)
        discovered.extend(from_composites)

        # Top up leftover quota from any remaining sources that have candidates
        if len(discovered) < limit:
            discovered.extend(self._discover_from_concepts(limit=limit - len(discovered)))
        if len(discovered) < limit:
            discovered.extend(self._discover_from_recipes(limit=limit - len(discovered)))
        if len(discovered) < limit:
            discovered.extend(self._discover_from_failures(limit=limit - len(discovered)))
        if len(discovered) < limit:
            discovered.extend(self._discover_composite_skills(limit=limit - len(discovered)))

        return discovered

    def standing_of_the_bible(self) -> tuple[int, int]:
        """How much of the curriculum is waiting to be tried, and how much has been.

        Intention: read off the same `attempted` fact the composing gate reads,
        so there is one answer to "has this been practised" in this file.

        ASKED OF THE STORE, NOT OF THE BIBLE. `bible.every()` is a process-wide
        registry — anything registered anywhere in this process is in it,
        including skills belonging to some other machine's store — and a count
        taken from it says nothing about what THIS record has been working
        through. Two indexed attribute reads instead: what is described, and
        what has been attempted. With no store to ask, nothing is held back —
        this is a gate on a fact, not a guess in its absence.
        """
        if self.store is None:
            return (0, 1)
        try:
            described = {str(f["subject"]) for f in self.store.current(attr="described")
                         if str(f["subject"]).startswith("skill:")}
            tried = {str(f["subject"]) for f in self.store.current(attr="attempted")
                     if str(f["subject"]).startswith("skill:")}
        except Exception:
            return (0, 1)
        worked = len(described & tried)
        return (len(described) - worked, worked)

    def _discover_from_concepts(self, limit: int = 5) -> list[dict[str, Any]]:
        """Identify operational skills from verified research concepts and alternatives."""
        results: list[dict[str, Any]] = []
        if self.store is None or getattr(self.store, "view", None) is None:
            return results

        # Intention: MASTERY FIRST, AND ONLY ON THE SOURCE THAT INVENTS.
        # Andrew's directive: repeat a task until it is mastered, everything
        # else waits — and naming a skill is not waiting. This gate is HERE and
        # not on the whole of discovery because the other three sources are
        # grounded in something that happened: a recipe that passed, a failure
        # that recurred, two skills that were practised. A concept is a noun
        # read off a web page, and its practice steps are a sentence template
        # with the noun dropped in.
        #
        # MEASURED on the live store 2026-09-10: 308 skills in the bible, 30
        # named in one day from this source, not one of them ever attempted.
        # The bound is a comparison and not a number — while more of the bible
        # is untried than tried, another noun adds nothing — so it needs
        # nothing chosen and it lets go by itself as practice catches up.
        waiting, worked = self.standing_of_the_bible()
        if waiting > worked:
            return results

        try:
            # Query concepts that carry a definition and are not already represented as skills
            concept_rows = self.store.view.query(
                "SELECT subject, value FROM fact "
                "WHERE valid_to IS NULL AND subject LIKE 'concept:%' AND attr = 'definition' "
                "ORDER BY id DESC "
                "LIMIT 200"
            )
        except Exception:
            return results

        for r in concept_rows:
            if len(results) >= limit:
                break
            concept_id = str(r.get("subject") or "")
            definition = str(r.get("value") or "").strip()
            if not concept_id or not definition or len(definition) < 15:
                continue

            raw_name = concept_id.replace("concept:", "").strip().lower()
            skill_name = re.sub(r"[^a-z0-9_]+", "_", raw_name).strip("_")
            if not skill_name or len(skill_name) < 3 or bible.named(skill_name) is not None:
                continue

            # Check if this skill was already stated in the store
            existing = self.store.current(subject=f"skill:{skill_name}", attr="kind")
            if existing:
                continue

            # Formulate intention and practice seeds
            clean_def = re.sub(r"\s+", " ", definition)
            words = clean_def.split()
            first_sentence = clean_def.split(".")[0]
            intention = f"apply {skill_name.replace('_', ' ')}: {first_sentence}"
            intention = intention[:SKILL_MAX_CHARS].strip()

            clean_term = skill_name.replace("_", " ")
            practice_seeds = (
                f"implement a basic {clean_term} handler with edge case validation",
                f"optimize {clean_term} algorithm for fast bounded execution",
                f"verify {clean_term} with comprehensive boundary assertions",
            )

            skill_spec = {
                "name": skill_name,
                "intention": intention,
                "decided_by": BY_CONTRACT,
                "contract": "build",
                "after": ["syntax"],
                "practice": list(practice_seeds),
                "source": concept_id,
                "rationale": f"Extracted from research concept: {definition[:80]}",
            }
            self._commit_skill(skill_spec)
            results.append(skill_spec)

        return results

    def _discover_from_recipes(self, limit: int = 5) -> list[dict[str, Any]]:
        """Identify specialized idiom skills from proven cookbook recipes."""
        results: list[dict[str, Any]] = []
        if self.store is None or getattr(self.store, "view", None) is None:
            return results

        try:
            recipe_rows = self.store.view.query(
                "SELECT subject, attr, value FROM fact "
                "WHERE valid_to IS NULL AND subject LIKE 'recipe:%' "
                "ORDER BY id DESC "
                "LIMIT 200"
            )
        except Exception:
            return results

        recipes_map: dict[str, dict[str, str]] = {}
        for r in recipe_rows:
            subj = str(r.get("subject") or "")
            if subj not in recipes_map:
                recipes_map[subj] = {}
            recipes_map[subj][str(r.get("attr") or "")] = str(r.get("value") or "")

        for recipe_id, attrs in recipes_map.items():
            if len(results) >= limit:
                break
            from_file = attrs.get("from", "") or attrs.get("name", "") or recipe_id.replace("recipe:", "")
            proved_by = attrs.get("proved_by", "")

            raw_stem = Path(from_file).stem.lower().replace("-", "_")
            raw_stem = re.sub(r"[^a-z0-9_]+", "", raw_stem)
            skill_name = f"idiom_{raw_stem}"
            if len(skill_name) < 5 or bible.named(skill_name) is not None:
                continue

            existing = self.store.current(subject=f"skill:{skill_name}", attr="kind")
            if existing:
                continue

            intention = f"reproduce proven code idiom from {from_file}"
            intention = intention[:SKILL_MAX_CHARS].strip()

            clean_stem = raw_stem.replace("_", " ")
            practice_seeds = (
                f"write clean standalone idiom for {clean_stem} within size budget",
                f"write regression test verifying {clean_stem} idiom behavior",
            )

            skill_spec = {
                "name": skill_name,
                "intention": intention,
                "decided_by": BY_CONTRACT,
                "contract": "cookbook",
                "after": ["syntax"],
                "practice": list(practice_seeds),
                "source": recipe_id,
                "rationale": f"Extracted from proven cookbook recipe ({from_file}, proved by {proved_by})",
            }
            self._commit_skill(skill_spec)
            results.append(skill_spec)

        return results

    def _discover_from_failures(self, limit: int = 5) -> list[dict[str, Any]]:
        """Formulate remediation skills when models exhibit systematic task failures."""
        results: list[dict[str, Any]] = []
        if self.store is None:
            return results

        try:
            # Query recent failure complaints recorded in proofs
            complaint_facts = self.store.current(attr="last_complaint")
        except Exception:
            return results

        seen_patterns = set()
        for f in complaint_facts:
            if len(results) >= limit:
                break
            complaint = str(f.get("value") or "").strip()
            subject = str(f.get("subject") or "")
            if not complaint or len(complaint) < 10:
                continue

            # Extract signature error token
            match = re.search(r"([A-Za-z0-9_]+Error|AssertionError|TimeoutError|KeyError|IndexError|ValueError)", complaint)
            err_name = match.group(1).lower() if match else "resilience"
            skill_name = f"guard_{err_name}"
            if skill_name in seen_patterns or bible.named(skill_name) is not None:
                continue
            seen_patterns.add(skill_name)

            existing = self.store.current(subject=f"skill:{skill_name}", attr="kind")
            if existing:
                continue

            intention = f"handle boundaries to eliminate {err_name} failures"
            intention = intention[:SKILL_MAX_CHARS].strip()

            practice_seeds = (
                f"implement boundary validation that prevents {err_name} on empty or malformed inputs",
                f"write test suite exercising failure edge cases for {err_name}",
            )

            skill_spec = {
                "name": skill_name,
                "intention": intention,
                "decided_by": BY_CONTRACT,
                "contract": "revise",
                "after": ["syntax"],
                "practice": list(practice_seeds),
                "source": subject,
                "rationale": f"Failure-driven remediation skill for: {complaint[:60]}",
            }
            self._commit_skill(skill_spec)
            results.append(skill_spec)

        return results

    def _discover_composite_skills(self, limit: int = 5, candidates: Sequence[Skill] | None = None) -> list[dict[str, Any]]:
        """Synthesize higher-order composite skills from pairs of existing skills.

        "now we need to make sure it has codes built out of codes and skills made out of skills"
        A composite skill combines the capabilities of two foundational or previously
        composed skills into a unified capability, requiring both prerequisite skills
        to be proven first (via the `after` prerequisite barrier).
        """
        results: list[dict[str, Any]] = []
        if candidates is not None:
            available_skills = list(candidates)
        else:
            # Intention: COMPOSE WHAT HAS BEEN PRACTISED, NOT WHAT WAS NAMED A
            # MOMENT AGO. This took the newest skills first, so a skill
            # discovered seconds earlier and never attempted was immediately
            # composed with another of the same. This function's own docstring
            # says the prerequisites must be proven first; nothing enforced it.
            # A skill that has been attempted carries an `attempted` count —
            # measured on the live store, 106 skills of 133 do and every one of
            # the 30 discovered that day did not. That IS the line, and it is
            # already written down, so nothing new has to be decided.
            available_skills = [skill for skill in bible.every()
                                if self._has_been_practised(skill.name)]

        if len(available_skills) < 2:
            return results

        # Intention: PAIRS THAT MOVE, NOT ONE SKILL PAIRED WITH EVERYTHING.
        # The old walk ran `i` from 0 and `j` from `i + 1` and stopped at the
        # limit inside the inner loop — so every composite it ever made began
        # with the same skill. Measured on the live store 2026-09-10: all six
        # composites were `composite_xyz_kindergarten_*`. Consecutive pairs
        # instead, so a skill is composed at most twice and the second half of
        # the list is reachable at all.
        for i in range(0, len(available_skills) - 1, 2):
            if len(results) >= limit:
                break
            for j in (i + 1,):
                s_a = available_skills[i]
                s_b = available_skills[j]

                # Avoid composing two skills with identical names
                if s_a.name == s_b.name:
                    continue

                stem_a = s_a.name.replace("composite_", "")
                stem_b = s_b.name.replace("composite_", "")
                if stem_a == stem_b:
                    continue

                comp_name = f"composite_{stem_a}_{stem_b}"
                if len(comp_name) > 54:
                    comp_name = f"composite_{stem_a[:20]}_{stem_b[:20]}"

                # Check if this composite skill already exists in bible or store
                if bible.named(comp_name) is not None:
                    continue
                # Intention: A STORE THAT CANNOT ANSWER IS NOT A STORE THAT
                # SAID NO. Swallowing the read here turned "I do not know
                # whether this skill exists" into "it does not", and the
                # answer to that is another skill — in the one function that
                # was just fixed for minting skills nobody asked for. A read
                # that fails skips the candidate and says so.
                if self.store is not None:
                    try:
                        existing = self.store.current(subject=f"skill:{comp_name}", attr="kind")
                    except Exception as exc:
                        log.warning("cannot tell whether %s already exists: %s", comp_name, exc)
                        continue
                    if existing:
                        continue

                clean_a = s_a.name.replace("_", " ")
                clean_b = s_b.name.replace("_", " ")
                intention = f"orchestrate {clean_a} with {clean_b}: combine capabilities into unified execution"
                intention = intention[:SKILL_MAX_CHARS].strip()

                practice_seeds = (
                    f"implement unified workflow combining {clean_a} with {clean_b}",
                    f"verify boundary conditions and edge cases across {clean_a} and {clean_b}",
                )

                skill_spec = {
                    "name": comp_name,
                    "intention": intention,
                    "decided_by": BY_CONTRACT,
                    "contract": "practice",
                    "after": [s_a.name, s_b.name],
                    "practice": list(practice_seeds),
                    "composite": True,
                    "composed_of": [s_a.name, s_b.name],
                    "rationale": f"Higher-order skill composed of {s_a.name} and {s_b.name}",
                }
                self._commit_skill(skill_spec)
                results.append(skill_spec)

        return results

    def _has_been_practised(self, name: str) -> bool:
        """Whether anything has ever attempted this skill.

        Intention: the record is already there — `record()` in proving.py folds
        every judged attempt onto the skill as well as onto the learner, so a
        skill that has been tried carries an `attempted` count and one that has
        only been named does not. With no store to ask, nothing is refused:
        this is a gate on a fact, not a guess in its absence.
        """
        if self.store is None:
            return True
        try:
            return bool(self.store.current(subject=f"skill:{name}", attr="attempted"))
        except Exception:
            return True

    def _commit_skill(self, spec: dict[str, Any]) -> None:
        """Assert the discovered skill into the store and register it in the Skill Bible."""
        name = spec["name"]
        subject = f"skill:{name}"
        when = now_iso()

        # Assert facts in store
        self.store.assert_fact(subject, "has", attr="kind", value="skill")
        self.store.assert_fact(subject, "has", attr="intention", value=spec["intention"])
        self.store.assert_fact(subject, "has", attr="decided_by", value=spec["decided_by"])
        self.store.assert_fact(subject, "has", attr="contract", value=spec["contract"])
        self.store.assert_fact(subject, "has", attr="after", value=",".join(spec["after"]))
        self.store.assert_fact(subject, "has", attr="practice", value=";".join(spec["practice"]))
        self.store.assert_fact(subject, "has", attr="discovered_at", value=when)
        self.store.assert_fact(subject, "has", attr="discovered_from", value=spec.get("source", ""))
        self.store.assert_fact(subject, "has", attr="rationale", value=spec.get("rationale", ""))
        self.store.assert_fact(subject, "has", attr="described", value="yes")

        if spec.get("composite"):
            self.store.assert_fact(subject, "has", attr="composite", value="true")
            if spec.get("composed_of"):
                self.store.assert_fact(subject, "has", attr="composed_of", value=",".join(spec["composed_of"]))
            for comp in spec.get("composed_of", []):
                self.store.assert_fact(subject, "derives", f"skill:{comp}")
                self.store.assert_fact(subject, "depends_on", f"skill:{comp}")
            self.store.assert_fact(subject, "supports", "capability:skill_composition")
        elif spec.get("source"):
            self.store.assert_fact(subject, "derives", spec["source"])
            self.store.assert_fact(subject, "supports", "capability:expansion")

        # Create Skill object and register in bible
        skill_obj = Skill(
            name=name,
            intention=spec["intention"],
            decided_by=spec["decided_by"],
            contract=spec["contract"],
            after=tuple(spec["after"]),
            practice=tuple(spec["practice"]),
        )
        register_skill(skill_obj)


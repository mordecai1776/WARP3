# WARP3/warp2/train/dataset.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/dataset.py
#  Used by   : warp2/run.py (train dataset), warp2/train/runner.py, callers.
#  Uses      : warp2.train.skills (prepare_skill_dataset), warp2.util,
#              warp2/train/part_examples.py (the proven code, part by part),
#              warp2/make/training_rows.py (what the make cycle did to make a
#              proven file), warp2/tags/dehydrate.py (every row in dehydrated tags),
#              warp2/train/tag_skill.py (reading and writing tags, as a skill),
#              warp2/tags/grounding.py (each row weighted by how it is known).
#  Description:
#    Candidate dataset extraction from projects/ and warp2/. Parsing does not
#    establish verification; source candidates remain explicitly unverified.
#  User intention (Andrew):
#    "Train models on verified ground truth to master the task."
# ============================================================================
from __future__ import annotations

import ast
from pathlib import Path
from typing import Any

from warp2.train.part_examples import PartExamples
from warp2.train.skills import prepare_skill_dataset
from warp2.util import now_iso


def beside_real(examples: list) -> list:
    """Synthetic rows kept beside the real ones, never outweighing them.

    Intention (2026-10-09, check A5; Gerstgrasser et al. 2024): accumulating
    synthetic data alongside real data avoids model collapse, replacing it
    does not — so synthetic rows stay, but each weighs no more than the median
    real row, scaled by the real rows' share of the whole, so the more
    synthetic there is, the less each one counts. With no real rows at all
    there is nothing to stand beside, and synthetic rows are left out.
    """
    real = [e for e in examples if not e.get("synthetic")]
    made = [e for e in examples if e.get("synthetic")]
    if not made:
        return examples
    if not real:
        return []
    weights = sorted(float(e.get("weight", 1.0)) for e in real)
    middle = weights[len(weights) // 2]
    share = len(real) / float(len(real) + len(made))
    return real + [{**e, "weight": round(min(float(e.get("weight", 1.0)), middle) * share, 4)}
                   for e in made]

class GroundTruthSynthesizer:
    """Extracts source candidates pending proof-bound ground truth verification."""

    def __init__(self, root: Path | str, state_dir: Path | str | None = None, store=None) -> None:
        """Intention: keep the root, the state folder beside it unless one is given, and the store."""
        # Intention: `"state"` as a default resolves against the working
        # directory, which from the tree is the LIVE state folder. A state
        # that was not given belongs beside the root it was given.
        self.root = Path(root).resolve()
        self.state_dir = Path(state_dir) if state_dir else (self.root / "state")
        self.store = store

    def _extract_project_tests(self) -> list[dict[str, Any]]:
        """Extract valid test files from projects/ and warp2/."""
        examples = []

        # 1. Project tests and source files
        projects_dir = self.root / "projects"
        if projects_dir.exists():
            for proj in sorted(projects_dir.iterdir()):
                if not proj.is_dir():
                    continue
                tests_dir = proj / "tests"
                if tests_dir.exists():
                    for tfile in sorted(tests_dir.glob("*.py")):
                        try:
                            tcontent = tfile.read_text(encoding="utf-8")
                            ast.parse(tcontent)
                            rel_path = tfile.relative_to(self.root).as_posix()
                            examples.append({
                                "instruction": f"write the test that shows the artifact works: project:{proj.name}",
                                "target_path": rel_path,
                                "response": f"# path: {rel_path}\n\n" + tcontent,
                                "kind": "test",
                            })
                        except Exception:
                            continue

        # 2. Key warp2 core tests
        warp_tests = self.root / "warp2"
        for tfile in sorted(warp_tests.rglob("test_*.py")):
            try:
                tcontent = tfile.read_text(encoding="utf-8")
                ast.parse(tcontent)
                rel_path = tfile.relative_to(self.root).as_posix()
                examples.append({
                    "instruction": f"write unit tests with pure assertions and no import side effects for: {rel_path}",
                    "target_path": rel_path,
                    "response": f"# path: {rel_path}\n\n" + tcontent,
                    "kind": "test",
                })
            except Exception:
                continue

        return examples

    def _kg_block_examples(self) -> list[dict[str, Any]]:
        """Pull verified code, logic, maths, chat and project training blocks directly from the KG."""
        try:
            from warp2.train.training_blocks import TrainingBlockIngestor
            ingestor = TrainingBlockIngestor(self.state_dir, store=self.store)
            blocks = ingestor.pull_from_kg(min_weight=0.5, limit=500)
        except Exception:
            return []

        examples = []
        for b in blocks:
            # Intention: maths blocks carry their proof code too (ingest_math, 2026-10-08);
            # chat blocks from 3 wise men carry their words as gold_behavior (2026-10-08).
            if b.domain not in ("code", "logic", "math", "chat", "project"):
                continue
            code_text = ""
            if isinstance(b.positive, dict):
                code_text = str(b.positive.get("code") or b.positive.get("gold_behavior") or "")
            elif isinstance(b.positive, str):
                code_text = b.positive

            # Intention (2026-10-16): only an empty answer is skipped. A short
            # correct answer ("56") is still something to learn; the old ten-
            # character floor kept it out of training (phase 6 finding).
            if not code_text.strip():
                continue

            instruction = str(b.intent or f"implement verified {b.domain} for: {b.subject}")
            what_does = str(b.signals.get("what_it_does") or instruction)
            rating = float(b.features.get("block_rating", 0.5))
            synthetic = bool(b.is_synthetic or (b.provenance or {}).get("is_synthetic"))
            examples.append({
                "instruction": instruction,
                "response": code_text,
                "kind": f"kg_{b.domain}",
                "verification": "synthetic_template" if synthetic else "kg_block",
                "synthetic": synthetic,
                "artifact": str(b.provenance.get("target") or b.subject),
                "what_it_does": what_does,
                "rating": rating,
                "complexity": float(b.features.get("complexity", 0.5)),
                "weight": max(0.1, float(b.weight)),
                "verified_at": b.created_at,
            })
        examples = beside_real(examples)
        # Sort examples by functional rating and weight, keeping highest yield first
        examples.sort(key=lambda x: (x.get("rating", 0.0), x.get("weight", 0.0)), reverse=True)
        return examples

    def extract_examples(self) -> list[dict[str, Any]]:
        """Extract source candidates; parsing alone does not establish correctness.

        Intention: a refusal is not a successful repair. Never turn it into
        an invented assertion and teach that assertion as ground truth.
        """
        if self.store is not None:
            return self._verified_examples()
        unverified = [{**example, "verification": "unverified"}
                      for example in self._extract_project_tests()]
        return unverified + self._kg_block_examples()

    def _verified_examples(self):
        """Intention: training examples from proven work only.

        Each proven file and its test are re-read and their hashes checked against
        the proof; only a match gives examples: the test, the file's parts, and the
        make-cycle rows for that file.
        """
        from warp2.util import sha256_hex
        from warp2.models.harvest import Harvest
        examples = []
        harvest = Harvest(self.store)
        for entry in harvest.gather()["proven"]:
            artifact = (self.root / entry["artifact"]).resolve()
            test = (self.root / entry["by"]).resolve()
            if not entry["asked"] or not entry["by"]:
                continue
            if not all(path.is_relative_to(self.root) and path.is_file() for path in (artifact, test)):
                continue
            source_bytes, test_bytes = artifact.read_bytes(), test.read_bytes()
            digest = sha256_hex(source_bytes) + ":" + sha256_hex(test_bytes)
            if digest != entry["proves"]:
                continue
            proved = {"instruction": entry["asked"],
                "response": test_bytes.decode("utf-8"), "kind": "test",
                "verification": "hash_bound", "artifact": entry["artifact"],
                "test": entry["by"], "verified_bytes": digest, "verified_at": entry["at"]}
            examples.append(proved)
            # Intention: AND THE CODE THE TEST PROVES, PART BY PART (Andrew,
            # 2026-09-23: training only on tests "is wrong"). The same proof
            # binds both, so each part is as verified as the test beside it.
            parts = PartExamples(self._web())
            examples += parts.of(entry["artifact"], source_bytes.decode("utf-8", "replace"), proved)
            # Intention: WHAT THE MAKE CYCLE DID TO MAKE THIS FILE, once this
            # exact file is proven (warp2/make/training_rows.py): its
            # understanding, plan, breakdown and every part, each as taught.
            from warp2.make.training_rows import proven_rows
            examples += proven_rows(self.state_dir, entry["artifact"], source_bytes)
        # Intention: AND WEIGHTED TRAINING BLOCKS PULLED FROM THE KG (Andrew, 2026-09-26:
        # "Everything should train from weighted training blocks with weighted training
        # blocks pulled from the kg"). Verified code/logic blocks from the KG.
        examples += self._kg_block_examples()
        # Intention (BUILD_LOG 2649; Andrew, 2026-12-04 18:51: "the dehydrated tags should just need to be hydrated
        # they should not need a adapter and trying to use then in the dehydrated form with anything other than the
        # eye will just make them do worse"): EVERY ROW IN PLAIN WORDS. From 2026-09-24 every row was put into the
        # tag form and the tag form itself was taught as a skill (warp2/train/tag_skill.py). Now a prompt that
        # carried the KG as tags is hydrated, so a language model is trained in the form it is asked in, and the
        # tag-form rows are no longer added. The Eye's own training reads the tags (warp2/train/block_pairs.py).
        from warp2.tags.dehydrate import hydrate_text
        examples = [{**e, "instruction": hydrate_text(e.get("instruction", ""))} for e in examples]
        # Intention: AND EACH ROW WEIGHTED BY HOW WELL WHAT IT RESTS ON IS
        # KNOWN (Andrew, 2026-09-25) — the artifact's grade in the KG.
        from warp2.tags import grounding
        grades: dict = {}
        for e in examples:
            about = str(e.get("artifact") or "")
            if about and about not in grades:
                grades[about] = grounding.of_thing(self.store, about)
            if about:
                e["weight"] = float(e.get("weight", 1.0)) * grounding.weight(grades[about])
        return examples

    def _web(self):
        """Intention: the connection web reads the KG this dataset is built from."""
        from warp2.parts.web import PartWeb
        return PartWeb(self.store)

    def build_datasets(self) -> dict[str, Any]:
        """Build candidate datasets, explicitly not licensed for training."""
        examples = self.extract_examples()
        out_dir = self.state_dir / "datasets"
        manifest = prepare_skill_dataset(
            output_dir=out_dir,
            skill_name="gate_compliance",
            examples=examples,
            split_ratio=0.8,
        )
        return {
            "verification": "hash_bound" if self.store is not None else "unverified",
            "training_ready": self.store is not None and len(examples) >= 2,
            "total_extracted": len(examples),
            "manifest": manifest,
            "output_dir": str(out_dir / "gate_compliance"),
            "built_at": now_iso(),
        }



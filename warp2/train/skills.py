# WARP3/warp2/train/skills.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/skills.py
#  Used by   : warp2/train/runner.py, warp2/train/__init__.py, callers.
#  Uses      : (stdlib) json, pathlib; warp2.util.
#  Description:
#    Specialized training dataset preparation for net-token skills and proven
#    cookbook idiom skills.
#  User intention (Andrew 2026-07-17):
#    "Specialists are trained to work all in dehydrated tags, one task each,
#    starting with net_tokens."
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

from warp2.util import atomic_write_bytes, canonical, now_iso


def prepare_skill_dataset(
    output_dir: Path | str,
    skill_name: str,
    examples: Sequence[dict[str, Any]],
    split_ratio: float = 0.8,
) -> dict[str, Any]:
    """Prepare 80/20 train.jsonl and test.jsonl splits for a specialized skill."""
    target_dir = Path(output_dir) / skill_name
    target_dir.mkdir(parents=True, exist_ok=True)

    # Deduplicate before splitting: a one-row dataset has no held-out sample.
    examples = list({canonical(e): e for e in examples}.values())
    n_train = max(1, min(len(examples) - 1, int(len(examples) * split_ratio))) if len(examples) > 1 else len(examples)
    train_ex = examples[:n_train]
    test_ex = examples[n_train:]
    # Intention: THE HELD-OUT SPLIT IS BY ARTIFACT, EVEN IN A MIXED CORPUS.
    # This used to need EVERY row to carry an artifact. On 2026-09-27 rows
    # with no artifact joined the corpus (the tag_form rows), the check failed
    # quietly, and the split fell back to "the last fifth of the list" — which
    # was only the combined skills' rows, none of them with a test. From then
    # on warp2/train/held_out.py found 0 held-out jobs, every candidate was
    # judged on the 3 fixed jobs alone (which never moved), no round could beat
    # the base, and the machine stopped improving (build log 272). Now a row
    # with an artifact is held out by a hash of its artifact, as before, and a
    # row with no artifact can never be judged by the held-out bench, so it
    # always trains. Only a corpus with no artifacts at all uses the plain cut.
    if examples and any("artifact" in example for example in examples):
        import hashlib
        # Intention (2026-10-09, check A10): AN ARTIFACT IS HELD OUT ONLY WHEN
        # THE BENCH CAN JUDGE IT. warp2/train/held_out.py makes jobs only from
        # rows with a test; an artifact with no such row that hashed into the
        # held-out fifth was neither trained nor judged — about one logic or
        # maths proof in five, and every graded answer with no artifact, went
        # nowhere. Every row of a held-out artifact (its parts too) stays out,
        # so nothing of a judged answer leaks into training.
        def _fifth(artifact):
            return int(hashlib.sha256(str(artifact).encode()).hexdigest()[:8], 16) % 5 == 0
        judged = {str(e["artifact"]) for e in examples
                  if "artifact" in e and e.get("test") and _fifth(e["artifact"])}

        def held(example):
            """Intention: whether an example belongs to a file set aside for judging, so it is kept out of training."""
            return "artifact" in example and str(example["artifact"]) in judged
        train_ex = [e for e in examples if not held(e)]
        test_ex = [e for e in examples if held(e)]

    train_lines = "\n".join(canonical(e) for e in train_ex) + "\n"
    test_lines = "\n".join(canonical(e) for e in test_ex) + "\n"

    atomic_write_bytes(target_dir / "train.jsonl", train_lines.encode("utf-8"))
    atomic_write_bytes(target_dir / "test.jsonl", test_lines.encode("utf-8"))

    manifest = {
        "skill_name": skill_name,
        "total_examples": len(examples),
        "train_count": len(train_ex),
        "test_count": len(test_ex),
        "prepared_at": now_iso(),
    }
    atomic_write_bytes(target_dir / "dataset_manifest.json", canonical(manifest).encode("utf-8"))
    return manifest


def spec_for(name: str) -> dict[str, Any]:
    """What a skill is, read out of the bible rather than said twice.

    Intention: ONE STATEMENT OF WHAT A SKILL IS. These two were hand-written
    dicts here — `net_tokens` and `cookbook_idioms` — describing skills the
    bible also describes, and a second description is a description that
    drifts. The old tree had exactly this shape: templates in one file,
    standing in another, dataset specs in a third, none of them agreeing on
    what a skill even was. The bible is the statement; this is a reading of it.
    """
    from warp2.train import bible

    entry = bible.named(name)
    if entry is None:
        return {"skill_name": str(name), "description": "",
                "described": False,
                "note": "nothing in the skill bible describes this name"}
    return {
        "skill_name": entry.name,
        "description": entry.line(),
        "described": True,
        "decided_by": entry.decided_by,
        "entrypoint": entry.entrypoint,
        "examples": len(entry.examples),
        "after": list(entry.after),
        "obligations": list(entry.obligations()),
    }


def net_token_skill_spec() -> dict[str, Any]:
    """The net-tokens skill, as the bible states it."""
    return spec_for("net_tokens")


def cookbook_skill_spec() -> dict[str, Any]:
    """The cookbook-idiom skill, as the bible states it."""
    return spec_for("cookbook")

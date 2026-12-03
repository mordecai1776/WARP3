# WARP3/warp2/work/side/tests/test_every_proof_check_trains.py
# Pathway   : WARP3/warp2/work/side/tests/test_every_proof_check_trains.py
# Used by   : pytest (warp2/run_tests.py); CHECK_FIXES.bat.
# Uses      : side/proofs.py; gate/proof.py; stdlib json/pathlib/types; pytest.
# Description: every proof check is written down and is a training block, pass or fail; a part that cannot be taught
#   is still written down; synthetic captures are isolated (BUILD_LOG 936; the old "measurement only" test is in
#   archive/2026-10-29_everything_done_trains/).
# User intention (Andrew, 2026-10-29): "All of the things that have been done should be training."
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from warp2.work.side.proofs import ProofStep
from warp2.gate import proof as proof_module


@pytest.mark.parametrize("passed", [True, False])
def test_each_check_is_written_down_and_taught(tmp_path, passed):
    """Intention: both outcomes are an observation row AND a code training block with the part's code."""
    told, taught = [], []
    (tmp_path / "part.py").write_text("def part():\n    return 1\n", encoding="utf-8")
    ingestor = SimpleNamespace(ingest_code=lambda **kw: taught.append(kw) or "b1")
    shared = SimpleNamespace(state=tmp_path, root=tmp_path, ingestor=ingestor,
                             tell=lambda *args, **kwargs: told.append(args))
    ProofStep(shared).record("part.py", "test_part.py", "runtime", passed, "measured")
    rows = (tmp_path / "proofs/hunter_observations.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(rows) == 1 and json.loads(rows[0])["passed"] is passed
    assert len(taught) == 1 and taught[0]["proven"] is passed and "def part" in taught[0]["code"]
    assert taught[0]["recipe_name"] == "part.py" and taught[0]["test_msg"] == "measured"
    assert len(told) == int(passed)


def test_a_part_that_cannot_be_taught_is_still_written_down(tmp_path):
    """Intention: the ingestor failing never loses the observation or stops the hunt."""
    def boom(**kw):
        raise RuntimeError("no ingestor today")
    shared = SimpleNamespace(state=tmp_path, root=tmp_path, ingestor=SimpleNamespace(ingest_code=boom),
                             tell=lambda *a, **k: None)
    ProofStep(shared).record("missing.py", "test_missing.py", "runtime", False, "said")
    assert len((tmp_path / "proofs/hunter_observations.jsonl").read_text(encoding="utf-8").splitlines()) == 1


def test_proof_child_capture_home_is_isolated_and_cleaned(tmp_path, monkeypatch):
    """Intention: a proof child cannot inherit a production capture target."""
    seen = []
    live = tmp_path / "live"
    monkeypatch.setenv("WARP3_RAW_CAPTURE_DIR", str(live))

    def run(command, seconds, **kwargs):
        """Intention: inspect the process boundary without starting a model or modifying live state."""
        home = Path(kwargs["env"]["WARP3_RAW_CAPTURE_DIR"])
        assert home.is_dir() and home != live
        (home / "synthetic.json").write_text("{}")
        seen.append(home)
        return {"how": proof_module.children.FINISHED, "code": 0, "said": "1 passed"}

    monkeypatch.setattr(proof_module, "run_watched", run)
    proof_module.Proof(None, tmp_path)._run(tmp_path / "test_part.py", tmp_path / "part.py", 1)
    assert seen and not seen[0].exists() and not live.exists()

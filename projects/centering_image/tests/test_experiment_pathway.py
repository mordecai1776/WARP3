# WARP2/projects/centering_image/tests/test_experiment_pathway.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/tests/test_experiment_pathway.py
#  Used by   : pytest, unittest.
#  Uses      : projects/centering_image/experiment.py (Run, Config),
#              projects/centering_image/tests/small_model.py (a small picture model),
#              warp2/projects/acting.py (ProjectHand),
#              warp2/record/pathway.py (Pathway),
#              warp2/projects/runs.py (Runs),
#              warp2/store/store.py (Store).
#  Description:
#    Tests that CENTERING_IMAGE's Run can execute its stages through the
#    ProjectHand pathway door, automatically creating journal actions
#    and durable store facts.
#  User intention (Andrew, 2026-09-07):
#    "The project-side half: a project's actions through the one pathway...
#    The runner's stage loop calls hand.act(...) instead of calling the stage
#    function directly."
# ============================================================================
import sys
import unittest
from pathlib import Path

CENTERING = Path(__file__).resolve().parents[1]
if str(CENTERING) not in sys.path:
    sys.path.insert(0, str(CENTERING))

WARP2_ROOT = CENTERING.parents[1]
if str(WARP2_ROOT) not in sys.path:
    sys.path.insert(0, str(WARP2_ROOT))

from experiment import Config, Run
from small_model import small_picture_model
from warp2.projects.acting import ProjectHand
from warp2.projects.runs import Runs
from warp2.record.pathway import Pathway
from warp2.store.store import Store


class MockReader:
    def __init__(self, name="mock_reader"):
        self.name = name

    def read(self, path, tag):
        return {
            "name": self.name,
            "observation": "A clear test figure",
            "difference": "matched",
            "score": 1.0,
            "quality": {"clarity": 1.0, "shape_accuracy": 1.0, "detail": 1.0, "artifact_free": 1.0},
        }


class ExperimentPathwayTests(unittest.TestCase):
    """Proves that Run routes stages through ProjectHand when provided."""

    def setUp(self):
        self.tmp = CENTERING / "tests" / "_tmp_pathway"
        self.tmp.mkdir(parents=True, exist_ok=True)
        self.root = self.tmp / "root"
        self.state = self.tmp / "state"
        self.root.mkdir(exist_ok=True)
        self.state.mkdir(exist_ok=True)

        self.store = Store(self.state / "facts.db")
        self.pathway = Pathway(self.root, self.state, run_id="run_test_pathway")
        self.runs = Runs(self.store)
        self.hand = ProjectHand(
            project="centering_image",
            run="run_test_pathway",
            pathway=self.pathway,
            runs=self.runs,
        )

    def tearDown(self):
        import shutil
        if self.tmp.exists():
            shutil.rmtree(self.tmp, ignore_errors=True)

    def test_run_stages_recorded_through_project_hand(self):
        cfg = Config(tasks=1, attempts=1, epochs=1, side=4, search=False)
        model = small_picture_model()
        readers = [MockReader("reader_a"), MockReader("reader_b")]

        runner = Run(
            self.state,
            cfg,
            model=model,
            readers=readers,
            hand=self.hand,
        )

        runner.execute()

        # Verify that generating and reading actions were recorded in the pathway journal
        entries = list(self.pathway.journal.entries())
        verbs = [e.get("verb") for e in entries]

        self.assertIn("generating", verbs)
        self.assertIn("reading", verbs)

        # Verify journal entry metadata
        gen_entry = next(e for e in entries if e.get("verb") == "generating")
        self.assertEqual(gen_entry.get("project"), "centering_image")
        self.assertEqual(gen_entry.get("run_id"), "run_test_pathway")


if __name__ == "__main__":
    unittest.main()

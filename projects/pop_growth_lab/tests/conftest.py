# WARP3/projects/pop_growth_lab/tests/conftest.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/conftest.py
#  Used by   : pytest, for every test in this folder.
#  Uses      : the lab's run files (each one's RESULTS / CHOICES path).
#  Description:
#    TESTS WRITE NOTHING INTO THE LAB'S RESULTS. Each run file writes its lines to results/; a test that runs one
#    for a moment was leaving its few lines among the real ones. Here every such path is pointed at the test's
#    own folder for the length of the test.
#  User intention (Andrew, project instructions): clean - no data left to interfere with new data.
# ============================================================================
"""Every results file is the test's own while a test runs."""
import importlib

import pytest

WRITERS = {"run": "RESULTS", "long_run": "RESULTS", "ladder_run": "RESULTS", "dial_run": "RESULTS",
           "path_run": "RESULTS", "path_on_eye": "RESULTS", "paths": "CHOICES", "chooser": "CHOICES", "study_run": "RESULTS", "settings_run": "RESULTS", "plug_run": "RESULTS", "mix_run": "RESULTS", "divide_run": "RESULTS",
           "merge_run": "RESULTS", "forms_run": "RESULTS",
           "refine_run": "RESULTS", "mine": "RESULTS", "eye_census": "RESULTS", "best": "BEST"}


@pytest.fixture(autouse=True)
def results_are_the_tests_own(tmp_path, monkeypatch):
    """Intention: point each run file's results path at this test's folder."""
    for name, held in WRITERS.items():
        module = importlib.import_module(f"pop_growth_lab.lab.{name}")
        monkeypatch.setattr(module, held, tmp_path / getattr(module, held).name)

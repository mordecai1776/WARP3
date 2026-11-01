# WARP2/projects/centering_image/tests/test_concept_store_written_once_per_update.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/tests/test_concept_store_written_once_per_update.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat).
#  Uses      : projects/centering_image/concept_separation.py.
#  Description:
#    An observation recorded with save=False is kept in memory and written
#    with the next save, not on its own (update_all rewrote the whole store
#    per sample; the practice turn's late dumps were inside that write).
# ============================================================================
from __future__ import annotations

import json

from concept_separation import ConceptSeparationStore


def test_observations_wait_for_one_save(tmp_path):
    store = ConceptSeparationStore(tmp_path / "state")
    store.record_observation(image_id="a", path="", subject="cat", concept_scores={"cat": 0.9})
    written = json.loads(store.store_path.read_text(encoding="utf-8"))["records"]
    store.record_observation(image_id="b", path="", subject="cat", concept_scores={"cat": 0.8}, save=False)
    assert set(json.loads(store.store_path.read_text(encoding="utf-8"))["records"]) == set(written) == {"a"}
    store.save()
    assert set(json.loads(store.store_path.read_text(encoding="utf-8"))["records"]) == {"a", "b"}

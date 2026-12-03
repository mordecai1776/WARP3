# WARP3/projects/behemoth_eye/eye/tests/test_refined_intake_records_refusal_errors.py
# Used by: CHECK_FIXES.bat, pytest.
# Uses: behemoth_eye.eye.refined_intake; types; pytest.
# Description: refusal bookkeeping failures name their own error, not only the unreadable proposal.
# User intention: Andrew's authorized WARP3 worker recovery; startup failed the no-new-faults gate.
"""A refusal that cannot be moved or recorded says the bookkeeping error too."""
from types import SimpleNamespace

import pytest

from behemoth_eye.eye import refined_intake


@pytest.mark.parametrize("operation", ["_leave", "_note"])
def test_refusal_bookkeeping_failure_is_logged_without_stopping_training(tmp_path, monkeypatch, caplog, operation):
    """Intention: a bad proposal stays nonfatal, but its second, distinct failure is observable."""
    pair = SimpleNamespace(name="concept:fixture")
    proposal = refined_intake.inbox(tmp_path) / refined_intake.mark_of(pair.name)
    proposal.parent.mkdir(parents=True)
    proposal.write_bytes(b"not a network")

    def unavailable(*args, **kwargs):
        """Intention: the refusal destination or ledger cannot be written."""
        raise OSError("refusal bookkeeping unavailable")

    monkeypatch.setattr(refined_intake, operation, unavailable)
    assert refined_intake.take(tmp_path, pair) is None
    assert "refusal bookkeeping unavailable" in caplog.text
    assert "OSError" in caplog.text and pair.name in caplog.text
    if operation == "_leave":
        assert proposal.read_bytes() == b"not a network"
    else:
        assert not proposal.exists()
        assert len(list((proposal.parent / "refused").glob("*.pt"))) == 1

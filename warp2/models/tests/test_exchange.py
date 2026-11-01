# WARP2/warp2/models/tests/test_exchange.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/tests/test_exchange.py
#  Used by   : pytest
#  Uses      : warp2/models/backends.py, warp2/models/exchange.py
#  Description:
#    unattended handoffs stop spending time until a listener returns.
#  User intention:
#    repair the live worker's unanswered external handoff.
# ============================================================================
import pytest

from warp2.models.backends import Unreachable
from warp2.models.exchange import Exchange


def test_timeout_withdraws_presence_and_next_call_does_not_enqueue(tmp_path):
    exchange = Exchange(tmp_path, "outside")
    exchange.heartbeat()
    with pytest.raises(Unreachable, match="expired"):
        exchange.ask("first", seconds=0.01)
    with pytest.raises(Unreachable, match="offline"):
        exchange.ask("second", seconds=0.01)
    assert len(list((exchange.home / "jobs").glob("*.json"))) == 1


def test_new_listener_heartbeat_survives_old_timeout(tmp_path):
    exchange = Exchange(tmp_path, "outside")
    old = exchange.heartbeat(seconds=30)
    exchange.heartbeat(seconds=60)
    exchange.unattended(old)
    # A new lease admits work, rather than refusing it as offline.
    with pytest.raises(Unreachable, match="expired"):
        exchange.ask("new", seconds=0.01)


def test_polling_reconnects_after_unattended_timeout(tmp_path):
    exchange = Exchange(tmp_path, "outside")
    lease = exchange.heartbeat()
    exchange.unattended(lease)
    assert exchange.jobs()["jobs"] == []
    with pytest.raises(Unreachable, match="expired"):
        exchange.ask("reconnected", seconds=0.01)

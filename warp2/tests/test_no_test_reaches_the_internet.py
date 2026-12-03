# WARP3/warp2/tests/test_no_test_reaches_the_internet.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tests/test_no_test_reaches_the_internet.py
#  Used by   : pytest (RUN_TESTS.bat).
#  Uses      : conftest.py (the offline fixture every test runs under).
#  Description:
#    Fix 7.5 (check H4). No test reaches the internet: a test that tries to
#    look up or connect to anything but this machine is refused at once with
#    a clear error, instead of reading Hugging Face page after page for over
#    40 minutes. Servers on this machine (a local model server, a test's own
#    server) are still reachable.
#  User intention: unit tests must give the same answer every run, on any
#    machine, online or not (fix plan 7.5).
# ============================================================================
from __future__ import annotations

import socket
import threading

import pytest


def test_a_name_on_the_internet_is_refused_at_once():
    """Intention: refused before any packet leaves, so nothing waits on a network."""
    with pytest.raises(OSError, match="no test may reach the internet"):
        socket.getaddrinfo("huggingface.co", 443)


def test_a_connection_to_an_outside_address_is_refused_at_once():
    """Intention: an address given as numbers is refused the same way."""
    with pytest.raises(OSError, match="no test may reach the internet"):
        socket.create_connection(("93.184.216.34", 80), timeout=5)


def test_this_machine_is_still_reachable():
    """Intention: a test's own server, or a local model server, still works."""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]
    accepted = threading.Thread(target=lambda: server.accept()[0].close(), daemon=True)
    accepted.start()
    with socket.create_connection(("localhost", port), timeout=5):
        pass
    accepted.join(timeout=5)
    server.close()

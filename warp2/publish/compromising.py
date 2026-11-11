# WARP2/warp2/publish/compromising.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/publish/compromising.py
#  Used by   : warp2/publish/publisher.py, warp2/publish/tests/.
#  Uses      : (stdlib) re.
#  Description:
#    THE ONE CHECK BEFORE ANYTHING IS PUBLISHED: does this hold something that
#    could help someone into a machine. Each kind is named, so a refusal says
#    what was found and where. What it looks for: a private key, an access
#    token of the services' known shapes, a password or key written out, a
#    sign-in inside a web address, a home-network address, a bearer header, a
#    wifi or remote-desktop detail. Who the maker is (a name, a path) is not
#    one of them - he said so.
#  User intention (Andrew, 2026-11-10 02:13): "as long as it didn't have any
#    compromising information that could actually mean something to owning my
#    computer, I give two fucks what you send it." (BUILD_LOG 1492.)
# ============================================================================
"""What could help someone into a machine, named kind by kind."""
from __future__ import annotations

import re

KINDS = {
    "a private key": re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "an access token": re.compile(
        rb"\b(ghp_[A-Za-z0-9]{30,}|gho_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|hf_[A-Za-z0-9]{30,}"
        rb"|sk-[A-Za-z0-9_-]{30,}|AKIA[0-9A-Z]{16}|xox[bpars]-[A-Za-z0-9-]{20,}|AIza[0-9A-Za-z_-]{35})"),
    "a password or key written out": re.compile(
        rb"(?i)\b(password|passwd|pwd|api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)\b"
        rb"\s*(=|:)\s*[\"'][^\s\"']{8,}[\"']"),
    "a sign-in inside a web address": re.compile(rb"https?://[^\s/:@\"']+:[^\s/@\"']+@"),
    "a home-network address": re.compile(rb"\b(192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3})\b"),
    "a bearer header": re.compile(rb"(?i)authorization\s*:\s*bearer\s+[A-Za-z0-9._-]{20,}"),
    "a wifi or remote-desktop detail": re.compile(rb"(?i)\b(ssid|wpa2?|psk|rdp password|vnc password)\b\s*(=|:)\s*\S{4,}"),
}


def found_in(data: bytes) -> list:
    """Intention: the kinds found in these bytes, by name; empty when there is nothing to hold it back."""
    return [kind for kind, shape in KINDS.items() if shape.search(data)]


class Compromising:
    """Everything looked at before a send, and what was found where."""

    def __init__(self) -> None:
        """Intention: nothing looked at yet."""
        self.looked = 0
        self.found: list = []

    def look(self, name: str, data: bytes) -> list:
        """Intention: one thing checked; what was found in it is kept with its name."""
        self.looked += 1
        kinds = found_in(data)
        for kind in kinds:
            self.found.append({"in": str(name), "what": kind})
        return kinds

    def clean(self) -> bool:
        """Intention: True only when something was looked at and nothing was found."""
        return self.looked > 0 and not self.found

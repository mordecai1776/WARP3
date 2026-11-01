# WARP2/projects/warp2_checks/tests/test_online_concepts.py
#
# ============================================================================
#  Pathway   : WARP2/projects/warp2_checks/tests/test_online_concepts.py
#  Used by   : pytest (RUN_TESTS.bat runs the project tests too, fix 7.4).
#  Uses      : warp2/ask/online_concepts.py (OnlineConceptSearcher).
#  Description:
#    The online concept searcher reads Wikipedia's random-page answer into
#    concepts, and falls back to its own list when the web cannot be reached.
#    The web is never reached here: Wikipedia's answer is a stand-in.
#  User intention (Andrew, fix plan 7.5): no test touches the internet; unit
#    tests must be repeatable. This test asked live Wikipedia and failed
#    whenever it could not be reached.
# ============================================================================
from __future__ import annotations

import io
import json
import unittest
from unittest import mock

from warp2.ask.online_concepts import OnlineConceptSearcher

# Intention: the shape of Wikipedia's random-page answer, with four drawable
# things and one page the searcher must skip (a list).
ANSWER = {"query": {"pages": {
    str(i): {"title": title, "extract": f"The {title.lower()} is a thing that can be drawn and seen.",
             "fullurl": f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}",
             "thumbnail": {"source": f"https://upload.wikimedia.org/{i}.jpg"}}
    for i, title in enumerate(["Barn owl", "Red fox", "Oak tree", "Teapot", "List of owls"])}}}


def _answer(*_args, **_kwargs):
    """Intention: Wikipedia's answer as urlopen gives it, used as a context manager."""
    return io.BytesIO(json.dumps(ANSWER).encode("utf-8"))


class TestOnlineConcepts(unittest.TestCase):

    def test_fetch_random_concepts(self):
        """Intention: each page that names a drawable thing becomes a concept from Wikipedia; a list page does not."""
        with mock.patch("urllib.request.urlopen", _answer):
            concepts = OnlineConceptSearcher().fetch_random_concepts(3)
        self.assertTrue(len(concepts) >= 3)
        for concept in concepts:
            self.assertIn("wikipedia", concept.source)
        self.assertNotIn("List of owls", [c.title for c in concepts])

    def test_offline_falls_back_to_its_own_list(self):
        """Intention: with the web unreachable the searcher still answers, and says where from."""
        with mock.patch("urllib.request.urlopen", side_effect=OSError("offline")):
            concepts = OnlineConceptSearcher().fetch_random_concepts(3)
        self.assertTrue(len(concepts) >= 1)


if __name__ == '__main__':
    unittest.main()

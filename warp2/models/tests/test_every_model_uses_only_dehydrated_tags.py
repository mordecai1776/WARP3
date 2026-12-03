# WARP3/warp2/models/tests/test_every_model_uses_only_dehydrated_tags.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_every_model_uses_only_dehydrated_tags.py
#  Used by   : pytest.
#  Uses      : warp2/models/tag_door.py, warp2/models/roster.py (assemble),
#              warp2/house/door_lessons.py, warp2/tags/dehydrate.py,
#              warp2/store/store.py, warp2/store/tagnet.py.
#  Description:
#    Every model the warp holds is given nothing but dehydrated tags, and only
#    the dehydrated tags it gives back are taken. Each exchange is kept as the
#    tags that went in and what came out, and that is what the LoRAs teach
#    from: tags in, tags out.
#  User intention (Andrew, 2026-11-15 13:59): "All of that needs to go into the
#    models in dehydrated forms when it's used. No model in the warp should use
#    anything but dehydrated tags. It should give out nothing but dehydrated
#    tags. That is the reason why the [LoRAs] were put back in."
# ============================================================================
from __future__ import annotations

import json
import sys

from warp2.models.roster import ROSTER, assemble
from warp2.models.tag_door import ANSWER, as_answer_tags, tags_in, tags_out
from warp2.store.store import Store
from warp2.store.tagnet import TagNet
from warp2.tags.dehydrate import KEY, parse, trees

# Intention: a stand-in model - it writes down what it was given, then answers with one tag and a line of words.
_MODEL = '''
import sys
told = sys.stdin.read()
open(sys.argv[1], "w", encoding="utf-8").write(told)
print('[[supports "shortest path"] heap]')
print("and some words that are not a tag")
'''


def test_a_prompt_goes_in_as_tags_only():
    """Intention: every line of a prompt reaches the model as a tag - the key to the form first, the answer's form
    last, a fenced file as one signature, a tag line as it is."""
    told = tags_in("# Task\nMake the file.\n# path: a/b.py\n```python\nx = 1\n\ny = 2\n```\n[[supports b] a]")
    assert told.startswith(KEY + "\n") and told.endswith("\n" + ANSWER)
    found = trees(told[len(KEY):])
    assert [tag[1] for tag in found] == ["prompt", "prompt", "a/b.py", "python", "a", "prompt"]
    assert found[0] == [["heading", "Task"], "prompt"] and found[1] == [["say", "Make the file."], "prompt"]
    assert found[3] == [["code", "x = 1\n\ny = 2"], "python"] and found[4] == [["supports", "b"], "a"]


def test_only_tags_are_taken_from_an_answer():
    """Intention: words outside tags are not taken; a file comes out as its path and its block; words asked for
    come out as the words."""
    said, taken = tags_out("Sure! Here you go.\n[[file ```x = 1```] a/b.py]\n[[say \"done\"] answer]")
    assert taken and "Sure" not in said
    assert "# path: a/b.py\n```python\nx = 1\n```" in said and "done" in said
    said, taken = tags_out("only words, no tags")
    assert not taken and said == ""


def test_an_answer_not_in_tags_is_taught_in_tags():
    """Intention: what the LoRAs are taught to give - a file, JSON and words each put into the tag form."""
    assert as_answer_tags("# path: a/b.py\n```python\nx = 1\n```").startswith("[[file ")
    assert as_answer_tags('{"a": 1}').startswith("[[json ")
    assert as_answer_tags("plain words") == '[[say "plain words"] answer]'
    assert as_answer_tags("[[supports b] a]") == "[[supports b] a]"


def test_every_model_in_the_roster_is_asked_through_the_door(tmp_path):
    """Intention (Andrew, 2026-11-20 16:43): default nanny LLMs in the roster receive full forms directly; models
    explicitly marked `tag_door: true` still go through the dehydrated tag door and feed DoorLessons."""
    from warp2.house.door_lessons import DoorLessons
    root, state = tmp_path / "tree", tmp_path / "state"
    root.mkdir()
    script, heard_full, heard_tag = tmp_path / "model.py", tmp_path / "full.txt", tmp_path / "tag.txt"
    script.write_text(_MODEL, encoding="utf-8")
    (root / ROSTER).write_text(json.dumps({"models": [
        {"name": "nanny", "how": "command", "argv": [sys.executable, str(script), str(heard_full)]},
        {"name": "tagged", "how": "command", "tag_door": True, "argv": [sys.executable, str(script), str(heard_tag)]},
    ]}), encoding="utf-8")
    store = Store(state, run="door")
    try:
        fleet = assemble(root, TagNet(store), state=state, with_worker=False)["fleet"]
        full_said = fleet.ask("nanny", "How does a heap relate to a shortest path?")
        tag_said = fleet.ask("tagged", "How does a heap relate to a shortest path?")
    finally:
        store.close()
    assert heard_full.read_text(encoding="utf-8").strip() == "How does a heap relate to a shortest path?"
    assert "and some words that are not a tag" in full_said
    given = heard_tag.read_text(encoding="utf-8").strip().split("\n")
    assert given[0] == KEY and given[-1] == ANSWER and all(trees(line) for line in given[1:])
    assert tag_said == '[[supports "shortest path"] heap]'
    assert parse(tag_said) == [{"subject": "heap", "relation": "supports", "object": "shortest path"}]
    lessons = DoorLessons(state).lessons()
    assert len(lessons) == 1 and lessons[0]["prompt"].split("\n")[0] == KEY
    assert lessons[0]["answer"].startswith('[[supports "shortest path"] heap]')

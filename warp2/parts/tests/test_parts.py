# WARP3/warp2/parts/tests/test_parts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/tests/test_parts.py
#  Used by   : pytest.
#  Uses      : warp2/parts/*.py, warp2/models/worker.py.
#  Description:
#    A new file is built in parts: the outline by code when code knows it,
#    each function by code when it can and otherwise by one model at a time,
#    a refused part asked again from the other model, and the imports and
#    header by code. With no usable outline the whole-file ask runs, and the
#    reason is kept.
#  User intention (Andrew, 2026-09-18):
#    "it should also be trying to do every part of a task with smaller or
#    simpler parts."
# ============================================================================
from __future__ import annotations

import ast

from warp2.models.worker import Worker
from warp2.parts import PartsBuilder
from warp2.parts.header_write import HeaderWrite
from warp2.parts.imports_fill import ImportsFill
from warp2.parts.outline_of_a_test import OutlineOfATest
from warp2.parts.part_check import PartCheck
from warp2.parts.simple_body import SimpleBody
from warp2.parts.skeleton import Skeleton

OUTLINE = '''```python
# path: projects/demo/src/demo.py
class Circle:
    def __init__(self, radius):
        """Intention: keep the radius."""
        ...

    def area(self):
        """Intention: the area of the circle."""
        ...


def double(value):
    """Intention: twice the value."""
    ...
```'''

BODIES = {
    "Circle.area": "```python\ndef area(self):\n    \"\"\"Intention: the area of the circle.\"\"\"\n    return math.pi * self.radius ** 2\n```",
    "double": "```python\ndef double(value):\n    \"\"\"Intention: twice the value.\"\"\"\n    return value * 2\n```",
}


class _Fleet:
    """Intention: two models; `a` answers from a script, `b` always writes the part well."""

    def __init__(self, outline=OUTLINE, a_fails=()):
        self.outline, self.a_fails, self.asked, self.recorded = outline, set(a_fails), [], []

    def ask(self, name, prompt):
        self.asked.append((name, prompt))
        if "write ONLY the outline" in prompt:
            return self.outline
        if "write one part" in prompt:
            part = prompt.split("`", 2)[1]
            if name == "a" and part in self.a_fails:
                return "```python\ndef double(value):\n    ...\n```"
            return BODIES[part]
        return "```python\n# path: projects/demo/src/demo.py\ndef whole():\n    return 1\n```"

    def room_for_prompt(self, name):
        return 0

    def second(self, kind, after):
        return "b" if after == "a" else "a"

    def choose(self, kind, stream=""):
        return "a"

    def record(self, *args, **kwargs):
        self.recorded.append((args, kwargs))


def _unit(tmp_path, fleet):
    worker = Worker(fleet)
    worker.parts = PartsBuilder(tmp_path)
    item = {"kind": "build", "target": "projects/demo/src/demo.py", "item": "work:build:demo"}
    sliced = {"context": {"proves_intention": "circles and doubling", "intention_source": "stated"}}
    return worker, item, sliced


def test_the_outline_says_which_parts_are_empty_and_takes_them_one_at_a_time():
    """Intention: stubs in file order, methods by Class.name, filled without touching the rest."""
    outline = Skeleton(OUTLINE.split("\n", 2)[2].rsplit("```", 1)[0])
    assert outline.stubs() == ["Circle.__init__", "Circle.area", "double"]
    filled = outline.fill("double", BODIES["double"].split("\n", 1)[1].rsplit("```", 1)[0])
    assert filled.stubs() == ["Circle.__init__", "Circle.area"]


def test_code_writes_the_outline_of_a_test_when_it_knows_it(tmp_path):
    """Intention: one test per public name, importing the artifact — no model."""
    (tmp_path / "projects" / "demo").mkdir(parents=True)
    (tmp_path / "projects" / "demo" / "demo.py").write_text("class CentreFinder:\n    pass\n\ndef _hidden():\n    pass\n")
    got = OutlineOfATest(tmp_path)("test", {"artifact_path": "projects/demo/demo.py", "artifact_module": "demo"})
    assert got.startswith("from demo import CentreFinder\n")
    assert Skeleton(got).stubs() == ["test_centre_finder"]
    assert OutlineOfATest(tmp_path)("test", {"artifact_path": "projects/demo/demo.py",
                                              "artifact_module": "demo", "in_package": True}) == ""


def test_code_writes_an_init_that_keeps_what_it_was_given():
    """Intention: the smallest part-doer — no model for `self.x = x`."""
    stub = '    def __init__(self, radius, name):\n        """Intention: keep them."""\n        ...\n'
    got = SimpleBody()("Circle.__init__", stub, ["self", "radius", "name"])
    assert "self.radius = radius" in got and "self.name = name" in got and "..." not in got
    assert SimpleBody()("Circle.area", stub, ["self"]) == ""


def test_a_part_is_cut_out_of_whatever_came_back_and_judged_alone():
    """Intention: only the definition asked for is kept; an empty one is refused."""
    check = PartCheck()
    got = check.taken("Circle.area", "class Circle:\n    def area(self):\n        return 1\n    def other(self):\n        return 2\n")
    assert got == "def area(self):\n    return 1\n"
    assert check.issue(got) == ""
    assert "empty" in check.issue("def area(self):\n    ...\n")
    assert check.issue("") != ""


def test_code_adds_the_imports_that_have_one_answer(tmp_path):
    """Intention: math and typing are known; a made-up name is left for the gate."""
    code, added = ImportsFill(tmp_path)("projects/demo/x.py", "def f(n: Any):\n    return math.pi + nowhere\n")
    assert "import math" in code and "from typing import Any" in code and added == 2
    assert "nowhere" not in code.split("def f")[0]


def test_code_writes_the_header_from_what_is_known():
    """Intention: path, what it uses, and the intention — and a model's own header is replaced."""
    got = HeaderWrite()("projects/demo/x.py", "# made up\nimport math\n", "build", "circles", "stated")
    assert got.startswith("# WARP3/projects/demo/x.py\n")
    assert "#  Uses      : math." in got and "circles (from stated)" in got
    assert "# made up" not in got


def test_a_new_file_is_built_in_parts_and_each_part_by_the_smallest_doer(tmp_path):
    """Intention: outline by a model, __init__ by code, two parts by a model, imports and header by code."""
    fleet = _Fleet()
    worker, item, sliced = _unit(tmp_path, fleet)
    got = worker.do(item, sliced)
    code = got["files"]["projects/demo/src/demo.py"]
    ast.parse(code)
    assert "import math" in code and "self.radius = radius" in code and "..." not in code
    by = {p["name"]: p["by"] for p in got["parts"]}
    assert by == {"outline": "a", "Circle.__init__": "code", "Circle.area": "a", "double": "a",
                  "imports": "code", "header": "code"}
    assert not any("complete file" in prompt for _name, prompt in fleet.asked)


def test_a_refused_part_is_asked_again_from_the_other_model(tmp_path):
    """Intention: the second try at ONE part goes to the other model, told why."""
    fleet = _Fleet(a_fails={"double"})
    worker, item, sliced = _unit(tmp_path, fleet)
    got = worker.do(item, sliced)
    double = next(p for p in got["parts"] if p["name"] == "double")
    assert double["by"] == "b" and double["tries"] == 2
    told = [prompt for name, prompt in fleet.asked if name == "b" and "`double`" in prompt]
    assert told and "refused for" in told[0]


def test_with_no_usable_outline_the_whole_file_is_asked_for_and_the_reason_kept(tmp_path):
    """Intention: the bigger way still runs; nothing about the parts way is swallowed."""
    fleet = _Fleet(outline="no code here at all")
    worker, item, sliced = _unit(tmp_path, fleet)
    got = worker.do(item, sliced)
    assert "def whole" in got["files"]["projects/demo/src/demo.py"]
    assert got["parts_fell"] == "no outline to build from"

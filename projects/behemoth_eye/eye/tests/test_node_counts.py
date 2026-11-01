"""Counts retain unknowns and never invoke ConceptPair's deferred-load property."""
from types import SimpleNamespace
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "resident_count_test", Path(__file__).parents[1] / "node_counts.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Mask:
    def __init__(self, values):
        self.values = values

    def __gt__(self, threshold):
        return Mask([value > threshold for value in self.values])

    def sum(self):
        return SimpleNamespace(item=lambda: sum(self.values))


class Concept:
    def __init__(self, resident):
        self.resident = resident

    @property
    def pair(self):
        raise AssertionError("counting must never load a pair")

    def peek_pair(self):
        return self.resident


def test_wrapper_is_unwrapped_without_loading_and_unknown_is_retained():
    normal = SimpleNamespace(model=SimpleNamespace(active_mask=Mask([0.0, 0.5, 0.6, 1.0])))
    inverse = SimpleNamespace(model=SimpleNamespace(active_mask=Mask([1.0, 0.0])))
    book = SimpleNamespace(pairs={"cat": Concept(SimpleNamespace(normal=normal, inverse=inverse)),
                                  "deferred": Concept(None)})
    rows = module.resident_node_counts(book)
    assert rows["cat"]["normal_active_nodes"] == 2
    assert rows["cat"]["inverse_active_nodes"] == 1
    assert rows["cat"]["complete"] is True
    assert rows["deferred"]["normal_active_nodes"] is None
    assert rows["deferred"]["status"] == "not_resident"


def test_missing_inverse_does_not_become_zero_or_hide_normal():
    net = SimpleNamespace(model=SimpleNamespace(active_mask=Mask([1.0])))
    rows = module.resident_node_counts(SimpleNamespace(pairs={"cat": Concept(SimpleNamespace(normal=net))}))
    assert rows["cat"]["normal_active_nodes"] == 1
    assert rows["cat"]["inverse_active_nodes"] is None
    assert rows["cat"]["complete"] is False
    assert rows["cat"]["status"] == "partial"


def test_pair_lookup_exception_records_unknown_status():
    class BrokenConcept:
        def peek_pair(self):
            raise RuntimeError("corrupted pair reference")

    rows = module.resident_node_counts(SimpleNamespace(pairs={"broken": BrokenConcept()}))
    assert rows["broken"]["complete"] is False
    assert rows["broken"]["status"] == "unknown"
    assert "resident pair lookup: RuntimeError" in rows["broken"]["error"]

# WARP2/warp2/store/action/tags.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/action/tags.py
#  Used by   : warp2/store/action/{memory,separation,motifs,persist}.py.
#  Uses      : warp2/store/action/terms.py, warp2/store/overgraph.py,
#              warp2/store/store.py.
#  Description:
#    The one door between action memory and the tag network. Every word a
#    micro-graph or one of its steps is about becomes an overgraph address
#    through the overgraph's own `carry`, so it is declared, searchable, and
#    reachable from the facts that share it.
#  User intention (Andrew, 2026-09-10):
#    "try to have common web tags and have the others as degrees of sepration
#    and have that branch off like the action paths do. We will do this to
#    reduce what is actualy there as a form of compression of data."
#    The reduction happens HERE, before anything is stored: a word shared by
#    nine steps is one address carried nine times, not nine strings. And
#    (2026-08-27) "the overgraph SHOULD BE THE TAG NETWORK" — so this file
#    never mints an address, it only asks the overgraph to.
# ============================================================================
from __future__ import annotations

from warp2.store.action.terms import ABOUT, about_id

# Intention: the address a whole micro-graph lives at. Kept as a constant here
# and imported everywhere else, because a prefix spelled in two files is a
# prefix that will one day be spelled two ways.
PROCEDURAL_PREFIX = "procedural:"
NODE_PREFIX = "node:"


def graph_subject(name: str) -> str:
    """The store address of one action's micro-graph."""
    clean = str(name).replace(PROCEDURAL_PREFIX, "").strip()
    return f"{PROCEDURAL_PREFIX}{clean}"


def node_subject(graph_name: str, node: str) -> str:
    """The store address of one step of one action.

    Intention: a step is a first-class thing, not a field of its graph. That is
    what lets a step share an address with a fact, and it is the whole basis of
    measuring separation between steps of DIFFERENT actions.
    """
    clean = str(graph_name).replace(PROCEDURAL_PREFIX, "").strip()
    return f"{NODE_PREFIX}{clean}/{str(node).strip()}"


class TagBridge:
    """Binds micro-graphs and their steps into the tag network.

    Intention: one place, one shape, one vocabulary. Everything a step is about
    is carried under a single attribute (`about`), so the store's attribute
    vocabulary grows by exactly one for the whole layer however many graphs and
    steps exist. The version that shipped wrote a new attribute per node name.
    """

    def __init__(self, store, overgraph=None) -> None:
        """Intention: keep the store and the overgraph the tags are read and written through."""
        self.store = store
        self.overgraph = overgraph

    # -- writing -------------------------------------------------------------

    def bind_graph(self, graph) -> int:
        """Hang one action off every word it is about."""
        subject = graph_subject(graph.name)
        return self._carry(subject, graph.tags)

    def bind_node(self, graph, node: str) -> int:
        """Hang one step off every word it is about, and off its action."""
        subject = node_subject(graph.name, node)
        carried = self._carry(subject, graph.tags_of(node))
        if self.store is not None:
            # Intention: `contains` because a graph HOLDS its steps — the
            # store's own vocabulary already has the word, so the layer needs
            # no relation of its own.
            self._state_edge(graph_subject(graph.name), "contains", subject)
        return carried

    def bind(self, graph) -> int:
        """Bind an action and all of its steps in one pass."""
        carried = self.bind_graph(graph)
        for node in graph.nodes:
            carried += self.bind_node(graph, node)
        return carried

    def _carry(self, subject: str, words) -> int:
        """Ask the overgraph to hang a subject off each word's address."""
        if self.overgraph is None:
            return 0
        carried = 0
        for word in words:
            text = str(word).strip().lower()
            if not text:
                continue
            try:
                self.overgraph.carry(subject, ABOUT, text)
                carried += 1
            except Exception:
                # Intention: the same rule the overgraph states for itself — a
                # distiller that can break a write is one that will one day
                # lose a fact. Binding is an index, and the graph matters more.
                continue
        return carried

    def _state_edge(self, subject: str, relation: str, obj: str) -> bool:
        """State a relation once, and never restate it.

        Intention: the store appends a row for every assertion, identical or
        not. An edge asserted on every pass is a row on every pass.
        """
        if self.store is None:
            return False
        for existing in self.store.current(subject=subject, relation=relation, obj=obj):
            if existing:
                return False
        self.store.assert_fact(subject, relation, obj=obj)
        return True

    # -- reading -------------------------------------------------------------

    def addresses_of(self, graph, node: str = "") -> list[str]:
        """The addresses a step, or a whole action, is reachable at."""
        words = graph.tags_of(node) if node else graph.tags
        return sorted({about_id(w) for w in words if str(w).strip()})

    def things_at(self, address: str, depth: int = 2) -> list[str]:
        """Everything hanging off one address, steps and facts alike.

        Intention: no filter by prefix. The point of one network is that the
        answer to "what else is about invariants" includes the code, the facts
        and the steps, and whoever asked decides which of those they wanted.
        """
        if self.overgraph is None:
            return []
        try:
            return self.overgraph.things_of(address, depth=depth)
        except Exception:
            return []

    def addresses_carrying(self, subject: str) -> list[str]:
        """Which of this layer's addresses describe a given thing."""
        if self.overgraph is None:
            return []
        try:
            return [t for t in self.overgraph.terms_of(subject) if t.startswith(f"tag:{ABOUT}=")]
        except Exception:
            return []

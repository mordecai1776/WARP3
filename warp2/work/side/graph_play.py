# WARP3/warp2/work/side/graph_play.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/graph_play.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/graph_play/ (GraphRound, PaperFacts), the loop's store,
#              fleet and ingestor.
#  Description:
#    One round of the graph playing against itself each turn (Evolve on
#    Graph): a shape from the graph, a question, the models' answers scored
#    on the graph, all of it training blocks. Before the first round, the
#    paper itself is put into the graph as facts.
#  User intention (Andrew, 2026-10-28): "Evolve on graph ... Add to the
#    knowledge graph ... try to add that in too"; "just get it all in there".
#    BUILD_LOG 894.
# ============================================================================
"""The side step that plays the graph against itself."""
from __future__ import annotations

from pathlib import Path

from warp2.work.side.step import Step


class EvolveOnGraphStep(Step):
    """Intention: one self-play round on the knowledge graph."""

    verb = "evolve_on_graph"
    target = "store:graph_play"
    produced = ("state:graph_play", "state:training_blocks", "store:facts")
    learning = True

    def body(self) -> dict:
        """Intention: the paper put in once, then one round; say what it did."""
        from warp2.graph_play import GraphRound, PaperFacts
        loop = getattr(self.shared, "loop", None)
        store = getattr(loop, "store", None)
        if store is None:
            return {"did": "no store"}
        marker = Path(self.shared.state) / "graph_play" / "paper_in.txt"
        if not marker.is_file():
            put = PaperFacts(store).put()
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(f"{put} facts\n", encoding="utf-8")
        got = GraphRound(self.shared.state, store, getattr(loop, "fleet", None), getattr(self.shared, "ingestor", None)).turn()
        self.shared.tell(f"Graph play: {got.get('did')}"
                         + (f" — {got['shape']['kind']}, scores {got['scores']}, reward {got['reward']}" if got.get("shape") and got.get("scores") else ""))
        return {k: got[k] for k in ("did", "reward", "scores") if k in got}

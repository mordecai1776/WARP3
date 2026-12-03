# WARP3/warp2/store/action/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/action/__init__.py
#  Used by   : warp2/store/procedural.py (the one public door), and through it
#              warp2/store/context.py, warp2/work/loop.py, warp2/run.py.
#  Uses      : nothing at import time, by design — one part of the action
#              memory can be used without loading the rest.
#  Description:
#    Action memory: many small procedural micro-graphs, one per action, pulled
#    together through the tag network the store already has. Split into the
#    smallest parts that stand alone — an edge, a graph, a position, a tag
#    bridge, separation, induction, motifs, a validation gate, persistence,
#    seeds, and the coordinator that holds them.
#  User intention (Andrew, 2026-09-10):
#    "There should be a lot of small ones for actions not just one big one and
#    we will pull the small ones together with the kg."
#    And: "look for papers on things that are like the current system and try
#    to get the best of what the new graph type can give us and keep what the
#    old one does for us while we keep the goal of consolidation of knowlage in
#    the best usiable form."
#    And: "take a note of the splitting of graphs to what we have and try to
#    have common web tags and have the others as degrees of sepration and have
#    that branch off like the action paths do. We will do this to reduce what
#    is actualy there as a form of compression of data."
# ============================================================================

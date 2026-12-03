# WARP3/warp2/webs/research_seed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/research_seed.py
#  Used by   : warp2/webs/builder.py (its first turn), run.py (`seed_webs`).
#  Uses      : warp2/store/store.py (assert_fact — the one door),
#              warp2/research/need.py (Needs), warp2/webs/proof.py (GIVEN).
#  Description:
#    The research behind the webs, put into the KG: each idea as a concept
#    with its definition, the links to its sources, and what part of WARP it
#    stands behind. It is GIVEN knowledge, and only one reader's word so far
#    (proof level "one model"): its sources are named, not yet read, so a
#    need is raised for each idea and the web lane looks it up. When a
#    source's bytes are kept, the idea's proof rises to "checked" by itself.
#    Written once: an idea already seeded is left as it is.
#  User intention (Andrew, 2026-09-24): "ok lets get it in there and all of
#    this reaserch to the kg".
# ============================================================================
from __future__ import annotations

from warp2.webs.proof import GIVEN

TOLD_BY = "research seed (the KG webs plan, 2026-09-24)"

# Intention: each idea — its name, what it is, where it is written, and the
# files of WARP it stands behind. Taken from docs/KG_WEBS_PLAN.md.
IDEAS = (
    ("provenance model",
     "every entity records which activity made it and from what, so how it is known can be checked again",
     ("https://www.w3.org/TR/prov-dm/",), ("warp2/webs/proof.py",)),
    ("formal concept analysis",
     "a lattice of concepts, each the largest set of things sharing exactly a set of tags; one answer for the same data",
     ("https://link.springer.com/chapter/10.1007/978-981-95-8262-4_5",
      "https://www.researchgate.net/publication/281693326",
      "https://www.sciencedirect.com/science/article/abs/pii/S0957417415000597"),
     ("warp2/webs/meaning_webs.py",)),
    ("iceberg concept lattice",
     "only the concepts that hold at least a set share of things are kept, so the lattice stays small",
     ("https://www.sciencedirect.com/science/article/abs/pii/S0957417415000597",), ("warp2/webs/meaning_webs.py",)),
    ("ologs",
     "category theory used to write knowledge as typed things and the arrows between them",
     ("https://arxiv.org/pdf/1102.1889v2",), ("warp2/webs/meaning_webs.py",)),
    ("adaptive resonance theory",
     "a vigilance setting decides if a new thing joins a category or starts a new one, keeping old categories stable",
     ("http://www.scholarpedia.org/article/Adaptive_resonance_theory",), ("warp2/webs/meaning_webs.py",)),
    ("hebbian strengthening",
     "two things used together in work that went well grow a stronger link",
     ("https://en.wikipedia.org/wiki/Spreading_activation",), ("warp2/webs/use_links.py",)),
    ("spreading activation",
     "activation flows from a start along weighted links, fading with distance, to find what is related",
     ("https://en.wikipedia.org/wiki/Spreading_activation",), ("warp2/webs/reader.py", "warp2/store/context.py")),
    ("pheromone evaporation",
     "as in ant colonies, every trail fades a little each step, so paths not used are forgotten",
     ("https://web2.qatar.cmu.edu/~gdicaro/15382/additional/aco-book.pdf",), ("warp2/webs/use_links.py",)),
    ("leiden community detection",
     "finds groups in a weighted graph and guarantees every group is connected, which louvain did not",
     ("https://arxiv.org/abs/1810.08473",), ("warp2/webs/use_webs.py",)),
    ("growing neural gas",
     "a network that grows its own structure from use, adding and removing links as data arrives",
     ("https://proceedings.neurips.cc/paper/1994/file/d56b9fc4b0f1be8871f5e1c40c0067e7-Paper.pdf",),
     ("warp2/webs/use_links.py",)),
    ("complementary learning systems",
     "a slow stable store and a fast episodic one; the fast one replays into the slow one what repeats",
     ("https://stanford.edu/~jlmcc/papers/McCMcNaughtonOReilly95.pdf", "https://pubmed.ncbi.nlm.nih.gov/27315762/"),
     ("warp2/webs/task_trees.py",)),
    ("hierarchical task networks",
     "a task is broken into smaller tasks by methods until each is a step that can be done",
     ("https://www.cs.umd.edu/~nau/papers/erol1994umcp.pdf",), ("warp2/webs/task_trees.py", "warp2/make/levels.py")),
    ("options framework",
     "a finished sub-task with its own start and end is reused as one action",
     ("http://incompleteideas.net/papers/SPS-aij.pdf",), ("warp2/webs/task_trees.py",)),
    ("packnet",
     "each task keeps its own part of a network so learning a new task does not overwrite an old one",
     ("https://ar5iv.labs.arxiv.org/html/1711.05769",), ("warp2/webs/task_trees.py",)),
    ("task arithmetic",
     "what a model learned for one task is a vector that can be added or taken away",
     ("https://arxiv.org/abs/2212.04089",), ("warp2/webs/task_trees.py",)),
    ("oracle guided synthesis",
     "propose an answer, ask the oracle about the case that tells answers apart, and repair",
     ("https://people.eecs.berkeley.edu/~sseshia/pubdir/synth-icse10.pdf",), ("warp2/webs/oracle.py",)),
    ("counterexample guided inductive synthesis",
     "a learner proposes, a checker finds a counterexample, and the learner is fixed until none is found",
     ("https://arxiv.org/abs/1505.03953",), ("warp2/webs/oracle.py",)),
    ("thompson sampling",
     "each choice is tried in proportion to how likely it is the best, from its record of outcomes",
     ("https://en.wikipedia.org/wiki/Thompson_sampling",), ("warp2/webs/settings.py",)),
    # Intention: the research behind the tag system and how it and the KG work together (2026-09-24).
    ("merkle dag",
     "nodes named by the hash of what they hold, linking to children by hash, so the same thing is kept once and nothing can hold itself",
     ("https://docs.ipfs.tech/concepts/merkle-dag/", "https://github.com/ipfs/specs/blob/main/MERKLE_DAG.md"),
     ("warp2/tags/ids.py", "warp2/tags/tree.py")),
    ("hash consing",
     "every term built once and shared, so equal terms are the same term and can be compared by their name",
     ("https://www.philipzucker.com/notes/Logic/egraphs/",), ("warp2/tags/tree.py",)),
    ("rdf star quoted triples",
     "a statement can itself be the subject of another statement, so facts can be signed and tagged",
     ("https://www.ontotext.com/knowledgehub/fundamentals/what-is-rdf-star/",
      "https://graphdb.ontotext.com/documentation/11.3/rdf-sparql-star.html"),
     ("warp2/tags/facts.py",)),
    ("category of elements",
     "the schema is a category of types and the data a functor into sets; each element carries its type, as each tag carries its type",
     ("https://en.wikipedia.org/wiki/Category_of_elements", "https://arxiv.org/pdf/1009.1166"),
     ("warp2/tags/types.py", "warp2/tags/facts.py")),
    ("attributed c-sets",
     "databases as functors from a small schema category, kept as in-memory data structures with attributes",
     ("https://arxiv.org/abs/2106.04703v5", "https://github.com/AlgebraicJulia/ACSets.jl"),
     ("warp2/tags/types.py",)),
    ("semi naive datalog",
     "rules applied again only to what is new since the last round, until nothing new comes; layered rules always end",
     ("https://mwhittaker.github.io/papers/html/green2013datalog.html", "https://arxiv.org/pdf/2511.00865"),
     ("warp2/tags/apply.py", "warp2/tags/rules.py")),
    ("egglog",
     "datalog rules and e-graphs in one: terms kept once, rules applied to a fixpoint, and things proven equal merged",
     ("https://arxiv.org/abs/2304.04332",), ("warp2/tags/apply.py", "warp2/tags/proposals.py")),
    ("e graphs",
     "a structure that keeps many equal terms together in classes, merging classes when two are shown the same",
     ("https://dl.acm.org/doi/pdf/10.1145/3434304", "https://arxiv.org/html/2501.02413"),
     ("warp2/webs/web_tags.py",)),
    ("z sets",
     "sets with whole-number weights, plus one for added and minus one for taken away, so every change is a small sum",
     ("https://arxiv.org/pdf/2203.16684",), ("warp2/tags/lane.py", "warp2/store/small_kg/edge.py")),
    ("dbsp incremental view maintenance",
     "a view kept up to date from the stream of changes alone, by lifting and delaying, never computed again whole",
     ("https://www.vldb.org/pvldb/vol16/p1601-budiu.pdf",), ("warp2/store/small_kg/edge.py", "warp2/webs/order.py")),
    ("semiotic dynamics of tagging",
     "how shared tags grow from use: new tags are made less and less often as the ones used before are used again",
     ("https://ar5iv.arxiv.org/html/cs/0605015",), ("warp2/tags/proposals.py", "warp2/webs/web_tags.py")),
)


def subject(name: str) -> str:
    """Intention: the concept's name in the store, the way the research lane names concepts."""
    return "concept:" + name.replace(" ", "_")


def seed(store) -> dict:
    """Intention: every idea not yet seeded written in, with a need to read each source; how many."""
    from warp2.research.need import Needs, NotAQuestion
    needs = Needs(store)
    wrote = raised = 0
    for name, definition, sources, parts in IDEAS:
        about = subject(name)
        if store.current(subject=about, attr="seeded_by"):
            continue
        store.assert_fact(about, "has", attr="kind", value="concept")
        store.assert_fact(about, "has", attr="name", value=name)
        store.assert_fact(about, "has", attr="definition", value=definition)
        store.assert_fact(about, "has", attr="origin", value=GIVEN)
        store.assert_fact(about, "has", attr="told_by", value=TOLD_BY)
        for url in sources:
            store.assert_fact(url, "supports", about)
        for part in parts:
            store.assert_fact(about, "supports", part)
        try:
            needs.raise_need(about, f"What is {name}, and how is it used to organise a knowledge graph?",
                             seed=TOLD_BY)
            raised += 1
        except NotAQuestion:
            pass
        store.assert_fact(about, "has", attr="seeded_by", value=TOLD_BY)
        wrote += 1
    return {"ideas": wrote, "needs": raised, "known": len(IDEAS)}

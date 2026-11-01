# Evolve on Graph in our knowledge graph, the paper as facts, and a public and private side — plan (2026-10-28)

Andrew, 2026-10-28 19:28-19:45 (words in design/ANDREW_DESIGN.md): find the "Evolve on graph" paper, see if they got
further than we have; "Add to the knowledge graph ... after you're done with what we're doing, try to add that in
too" (asked: all of it; both — its method built in, and the paper put in as facts); "We also need to have a public
and private side of the kg for when we start to add others."

## The paper
Evolve on Graph: Self-Evolving Knowledge Graph Reasoning without Question Annotations — Sun, Zhao, Shu, Zhu, Wu, Lin,
Wang, Li, Du, Luu, Luo; arXiv 2610.35598, 2026-10-26; code github.com/Szy5/EoG.
- One model plays two parts: a Proposer writes questions, a Solver answers them on the graph.
- Questions come from the graph itself (SVTS): sample a shape — 1, 2, 3-hop chains, a two-anchor join, and two
  nested mixes — on real facts, run it as a logic query, keep the complete answer set; drop empty, huge or unnamed
  sets. The Proposer sees the anchors and the shape (middle and answers hidden), explores, and writes a question that
  keeps the chain without giving away the hidden ones. Checked: format, no leak, and answered right from its evidence.
- The Solver tries 5 times; each try scored by F1 against the full answer set.
- The Proposer's reward is a Gaussian of the variance of the Solver's 5 scores: highest when it gets some right and
  some wrong — questions at the edge of what it can do. Harder shapes come in by themselves as it improves.
- Solver trained by GRPO, Proposer by REINFORCE. Results: +7.5 Hit@1 / +12 F1 over the best annotation-free method
  on five public sets; 84.8% vs 67.0% on an industrial graph. Random walks instead of shapes: 50.6 -> 35.9 on CWQ.
- Limits: needs a graph you can run queries on; one-try check throws out some good questions; no cost figures.

## Where we are against it
- Ours: facts as subject / relation / object in one store (nine relations, confidence, time); logic tags with a
  signed temperature; the KG agent plans facts; the Socratic agent asks questions for research; the 3 wise men ask,
  vote, answer and vote, and every question and answer becomes a weighted training block.
- They are further on: questions made from the graph's own shapes, answers checked by running the query (no vote
  needed, never wrong), and the question-maker pushed to the edge of the answerer's ability by the variance reward.
- We have what they do not: confidence and time on every fact, contradictions kept, logic temperature, voting where
  no query can check (open questions).

## To build (after the readings plan)
1. The paper into the graph as facts (subject "Evolve on Graph (arXiv 2610.35598)": has title, authors, date, link;
   defines SVTS, the variance reward, Proposer / Solver; supports its results), through the store's one door.
2. Shapes from our graph: sample chains (1-3 hops), two-anchor joins and nested mixes on the store's current facts;
   run each as a query; keep the full answer set; drop empty or too large.
3. A graph round beside the wise men's: a model writes the question from the shape (middle and answers hidden), is
   checked (no leak, answerable), the models answer 5 times by walking the graph (related / current), each scored by
   F1 on the set; the question's weight is the Gaussian of the scores' variance; both go in as weighted training
   blocks (our way of learning from a reward, in place of GRPO).
4. A public and a private side: every fact on one side (private unless said public); what others add is theirs and
   public or private as they say; a reader from outside sees only the public side; private never leaves.
   (Each fact's side in the lane and the view; the queries and the graph round read only the side they are allowed.)

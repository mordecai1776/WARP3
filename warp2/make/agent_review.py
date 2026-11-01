# WARP2/warp2/make/agent_review.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/make/agent_review.py
#  Used by   : warp2/make/stage.py (after the research, Socratic, common
#              problem and KG agents each give their work).
#  Uses      : warp2/make/judges.py (the same judges, the same trust),
#              warp2/make/agents/who.py (played — the role's record).
#  Description:
#    The agents' own work is judged and tagged by the other models, like
#    anything made: the research agent's questions, the Socratic agent's
#    doubts, the problems the common problem agent found, and the facts the
#    KG agent planned — or its word that there is nothing. Each gets a score
#    and tags from every other model (tempered by trust, as all judging is).
#    The score goes straight into that model's record in that role. Work that
#    does not pass is not used: its questions are not raised, its problems are
#    not marked, its facts are not written; work that passes is used without
#    the items most of the judges said are wrong. When no judge could answer,
#    it is used as it is — nothing could tell against it.
#  User intention (Andrew, 2026-09-24): "What were the confidence tags in the
#    socratic agents like by the other models they should get tags to".
# ============================================================================
from __future__ import annotations

from warp2.make.agents.who import played
from warp2.make.judges import Judges

# Intention: what each agent's work must get right, as the judges are told.
CHECKS = {
    "research": ["each question asks something not already known above",
                 "each question is needed to do this work", "each question can be looked up"],
    "socratic": ["each doubt is a real doubt about this work, not a general one",
                 "each doubt is a question someone could look up"],
    "common_problems": ["each problem could really happen in this work",
                        "each way to avoid it would work"],
    "kg_plan": ["each fact is true", "each fact is about this work or what was learned for it"],
}

# Intention: what an agent's empty answer claims, so the claim itself is judged.
EMPTY = {
    "research": "(no questions: it says nothing needs looking up first)",
    "socratic": "(no doubts: it says nothing about this work is unclear or assumed)",
    "common_problems": "(no problems: it says none of the known problems could happen here)",
    "kg_plan": "(no facts: it says nothing learned here belongs in the knowledge graph)",
}


def listed(items) -> str:
    """Intention: an agent's work as plain lines, one a line."""
    lines = []
    for item in items:
        if isinstance(item, (tuple, list)):
            lines.append("- " + " — ".join(str(x) for x in item))
        else:
            lines.append(f"- {item}")
    return "\n".join(lines)


def reviewer(ctx, node: dict, role: str, target: str = ""):
    """A callable that judges and tags one agent's work: what of it may be used, or None.

    Intention: the verdict is kept on the node beside the role's name, so
    the cockpit and the lesson show what the other models said of it. Work
    that passes is used without the items most of the judges called wrong;
    work that does not pass is not used at all (None).
    """
    item = getattr(ctx, "item", None) or {}
    join_target = str(target or item.get("path") or item.get("target") or item.get("item") or "")

    def review(items, model: str):
        """Intention: judge one agent's work, keep the verdict on the node, and return the items that may be
        used, or None.
        """
        text = listed(items) or EMPTY[role]
        verdict = Judges(ctx.fleet, ctx.ledger).judge(
            f"{node['level']}:{role}", f"the {role.replace('_', ' ')} agent's work on {node['what']}",
            text, CHECKS[role], maker=model, context=ctx.known(node), target=join_target)
        node["data"].setdefault("agent_verdicts", {})[role] = {**verdict, "model": model, "work": text}
        items = list(items)
        if not verdict["by"]:
            return items
        played(ctx.ledger, role, model, verdict["score"])
        if not verdict["passed"]:
            return None
        return [item for at, item in enumerate(items, start=1) if at not in verdict["wrong_items"]]
    return review

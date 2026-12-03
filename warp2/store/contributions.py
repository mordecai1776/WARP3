# WARP3/warp2/store/contributions.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/contributions.py
#  Used by   : warp2/run.py `merge`, for a staged contribution a person chose.
#  Uses      : warp2/store/{schema,store}.py, warp2/util.py; stdlib json.
#  Description:
#    Reads and validates a portable fact contribution, or THE_LOOM's canonical
#    nodes/edges contribution shape, then states it through the WARP3 store.
#    Preview and validation happen before the first write.
#  User intention (Andrew, 2026-08-29):
#    "get all of the functions from the warp and the previous loom into warp2."
#    THE_LOOM's canonical FUNCTIONS.md names `kg_tool.py merge` as its only safe
#    graph change. The function comes forward; the mutable graph file does not.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.store import schema
from warp2.util import canonical, sha256_hex


# The relations whose direction and meaning survived unchanged. A relation not
# on this list is preserved as a reified edge instead of being guessed into the
# new vocabulary — lossless and honest is better than a convenient false edge.
_RELATIONS = {
    "supports": "supports",
    "derives": "derives",
    "derived_from": "derives",
    "depends_on": "depends_on",
    "requires": "depends_on",
    "contradicts": "contradicts",
    "conflicts_with": "contradicts",
    "invalidates": "invalidates",
    "triggers": "triggers",
    "updates": "updates",
    "refines": "updates",
    "corrects": "updates",
    "contains": "contains",
    "defines": "defines",
}

_NODE_FIELDS = {
    "type": "kind",
    "label": "label",
    "status": "status",
    "summary": "summary",
    "reason": "reason",
    "intention": "intention",
    "current_state": "current_state",
    "research_note": "research_note",
    "evidence": "evidence",
    "research_refs": "research_refs",
    "open_questions": "open_questions",
    "alternate_paths": "alternate_paths",
    "code_note_refs": "code_note_refs",
    "tags": "tags",
    "change_signature": "change_signature",
}


class ContributionError(ValueError):
    """A contribution is unreadable or unsafe to merge, with every reason.

    Intention: NO PARTIAL MERGE ON A BAD FILE. THE_LOOM validated the complete
    result before replacing `graph.json`; WARP3 validates every proposed fact
    before appending any of them to its durable lane.
    """


def inspect(store, path: Path) -> dict:
    """Plan one contribution without changing the store.

    Intention: preview is the default human verb. The report distinguishes
    facts that would be new from facts already present, so rerunning a merge is
    visibly idempotent rather than merely harmless.
    """
    path = Path(path)
    payload, digest = _read(path)
    metadata = dict(payload.get("metadata") or {})
    errors = _signature_errors(metadata)
    facts = _facts(store, payload, digest, path)
    for number, fact in enumerate(facts, start=1):
        try:
            schema.validate(fact)
        except (TypeError, ValueError) as exc:
            errors.append(f"fact {number}: {exc}")

    existing, new = 0, 0
    if not errors:
        for fact in facts:
            if _present(store, fact):
                existing += 1
            else:
                new += 1
    shape = "loom" if ("nodes" in payload or "edges" in payload) else "facts"
    return {
        "path": str(path),
        "digest": digest,
        "shape": shape,
        "facts": len(facts),
        "new": new,
        "existing": existing,
        "errors": errors,
        "source_agent": str(metadata.get("source_agent") or metadata.get("altered_by") or ""),
        "reason": str(metadata.get("reason") or metadata.get("purpose") or ""),
        "_rows": facts,
    }


def merge(store, path: Path) -> dict:
    """Validate completely, then state every not-yet-present fact.

    Intention: WARP3's fact lane is the change history and the snapshot. Nothing
    is overwritten: attributes supersede with a timestamp, every earlier value
    remains queryable, and the view can be rebuilt from the lane. A crash after
    some assertions is recoverable by rerunning the same content-addressed
    contribution; facts already present are skipped.
    """
    report = inspect(store, path)
    if report["errors"]:
        raise ContributionError("; ".join(report["errors"]))
    stated = 0
    for fact in report.pop("_rows"):
        if _present(store, fact):
            continue
        store.assert_fact(
            fact["subject"], fact["relation"], fact.get("object"),
            attr=fact.get("key"), value=fact.get("value"),
            confidence=fact.get("confidence"), valid_from=fact.get("valid_from"),
        )
        stated += 1
    report["stated"] = stated
    return report


# Intention: JSON and JSONL were both accepted by THE_LOOM. A JSONL file is a
# sequence of complete contributions; joining only the three declared arrays
# prevents one line's metadata from silently replacing another's identity.
def _read(path: Path) -> tuple[dict, str]:
    try:
        body = path.read_bytes()
    except OSError as exc:
        raise ContributionError(f"cannot read {path}: {exc}") from exc
    digest = sha256_hex(body)
    try:
        if path.suffix.lower() == ".jsonl":
            pieces = [json.loads(line) for line in body.decode("utf-8").splitlines()
                      if line.strip()]
            payload = {"metadata": {}, "facts": [], "nodes": [], "edges": []}
            for piece in pieces:
                if not isinstance(piece, dict):
                    raise ContributionError("every JSONL line must be an object")
                if not payload["metadata"]:
                    payload["metadata"] = dict(piece.get("metadata") or {})
                for name in ("facts", "nodes", "edges"):
                    payload[name].extend(piece.get(name) or [])
        else:
            payload = json.loads(body.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ContributionError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise ContributionError("a contribution must be a JSON object")
    return payload, digest


# Intention: THE_LOOM required a source, timestamp and reason on every changed
# node or edge. The contribution-level signature is the stronger boundary: one
# identity covers the complete file whose digest the action records.
def _signature_errors(metadata: dict) -> list[str]:
    missing = []
    if not (metadata.get("source_agent") or metadata.get("altered_by")):
        missing.append("metadata needs source_agent")
    if not metadata.get("timestamp"):
        missing.append("metadata needs timestamp")
    if not (metadata.get("reason") or metadata.get("purpose")):
        missing.append("metadata needs reason")
    return missing


def _facts(store, payload: dict, digest: str, path: Path) -> list[dict]:
    """Both generations' portable shapes, reduced to WARP3 facts.

    Intention: a relation with no WARP3 equivalent is reified with its original
    name and ends intact. It is never dropped and never assigned semantics it
    did not have. An incoming claim about an existing Loom node refines that
    node unless `promote_existing` explicitly asks to update the current view.
    """
    contribution = f"contribution:{digest}"
    metadata = dict(payload.get("metadata") or {})
    rows = [
        _attribute(contribution, "kind", "contribution"),
        _attribute(contribution, "source_agent",
                   metadata.get("source_agent") or metadata.get("altered_by")),
        _attribute(contribution, "timestamp", metadata.get("timestamp")),
        _attribute(contribution, "reason", metadata.get("reason") or metadata.get("purpose")),
        _attribute(contribution, "source_path", str(path)),
    ]
    for raw in payload.get("facts") or ():
        if not isinstance(raw, dict):
            rows.append({"subject": "", "relation": ""})
            continue
        rows.append({
            "subject": str(raw.get("subject") or ""),
            "relation": str(raw.get("relation") or ""),
            "object": raw.get("object", raw.get("obj")),
            "key": raw.get("key", raw.get("attr")),
            "value": raw.get("value"),
            "confidence": raw.get("confidence"),
            "valid_from": raw.get("valid_from"),
        })

    for node in payload.get("nodes") or ():
        if not isinstance(node, dict) or not node.get("id"):
            rows.append({"subject": "", "relation": ""})
            continue
        node_id = str(node["id"])
        known = bool(store.current(subject=node_id))
        promote = bool(node.get("promote_existing") or node.get("_promote_existing"))
        subject = node_id
        if known and not promote:
            claim_digest = sha256_hex(canonical(node).encode("utf-8"))
            subject = f"claim:{claim_digest}"
            rows.append({"subject": subject, "relation": "derives", "object": node_id})
        rows.append({"subject": contribution, "relation": "contains", "object": subject})
        for source, attr in _NODE_FIELDS.items():
            if source in node and node[source] not in (None, "", [], {}):
                rows.append(_attribute(subject, attr, node[source]))

    for edge in payload.get("edges") or ():
        if not isinstance(edge, dict):
            rows.append({"subject": "", "relation": ""})
            continue
        source, target = str(edge.get("from") or ""), str(edge.get("to") or "")
        legacy = str(edge.get("type") or "")
        relation = _RELATIONS.get(legacy)
        if relation and source and target:
            rows.append({"subject": source, "relation": relation, "object": target})
            continue
        edge_digest = sha256_hex(canonical(edge).encode("utf-8"))
        edge_id = f"legacy-edge:{edge_digest}"
        rows.extend([
            {"subject": contribution, "relation": "contains", "object": edge_id},
            _attribute(edge_id, "kind", "legacy_edge"),
            _attribute(edge_id, "source", source),
            _attribute(edge_id, "target", target),
            _attribute(edge_id, "relation", legacy),
        ])
        if edge.get("summary"):
            rows.append(_attribute(edge_id, "summary", edge["summary"]))
    return [row for row in rows if row.get("value") not in (None, "") or row["relation"] != "has"]


# Intention: one spelling of an attribute row while translating two source
# formats, so `key` cannot become `attr` on only one of their paths.
def _attribute(subject: str, key: str, value) -> dict:
    return {"subject": str(subject or ""), "relation": "has", "key": key, "value": value}


# Intention: identity is the store schema's identity, not a hand-rolled subset.
# That is what makes replay skip the exact same claim without mistaking a new
# value or relation for one already present.
def _present(store, fact: dict) -> bool:
    key = schema.fact_key(fact["subject"], fact["relation"], fact.get("object"),
                          fact.get("key"), fact.get("value"))
    return any(row.get("key") == key for row in store.current(subject=fact["subject"]))

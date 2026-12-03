# WARP3/warp2/tags/lookups.py
# Pathway   : WARP3/warp2/tags/lookups.py
# Used by   : warp2/models/fleet.py, warp2/work/loop.py; isolated tests.
# Uses      : tags/facts.py, util.py; stdlib contextvars and uuid.
# Description: delivered context observations, encoded as existing fact tags
#              in the canonical action journal, outside the retrieval KG.
# User intention (Andrew, 2026-10-19): implement lookup recording; preserve
# outcome tracking and defer automatic weight changes. Self-tests only measure.
from __future__ import annotations

import json
from contextvars import ContextVar
from uuid import uuid4

from warp2.tags import facts
from warp2.util import canonical, now_iso, sha256_hex

_ACTIVE = ContextVar("kg_lookup_delivery", default=None)
ENVELOPE = "kg_lookup_delivery_v1"


def eligible(item: dict) -> bool:
    """Intention: diagnostic/evaluation work never becomes lookup feedback."""
    kind = str(item.get("kind") or "").lower().replace("-", "_")
    return kind not in {"self_test", "selftest", "diagnostic", "diagnostics",
                        "evaluation", "eval"} and not any(
        item.get(flag) for flag in ("self_test", "diagnostic", "evaluation"))


def call_with_lookups(doer, item: dict, sliced: dict) -> object:
    """Intention: collect only successful Fleet returns inside model work.

    The envelope survives supervised transport/resume. Loop unwraps it before
    settling or training, while the canonical do_work entry keeps the evidence.
    ContextVars deliberately do not enroll unrelated threads/background readers.
    """
    scope = {"id": uuid4().hex, "text": str(sliced.get("text") or ""),
             "selected": [{key: row.get(key) for key in
                           ("key", "subject", "why", "via")}
                          for row in sliced.get("items", [])], "calls": []}
    token = _ACTIVE.set(scope if eligible(item) else None)
    try:
        value = doer(item, sliced)
        if not scope["calls"]:
            return value
        delivery = {"id": scope["id"], "calls": scope["calls"]}
        if isinstance(value, dict):
            return dict(value, **{ENVELOPE: delivery})
        delivery["wrapped_result"] = True
        return {ENVELOPE: delivery, "result": value}
    finally:
        _ACTIVE.reset(token)


def model_returned(model: str, prompt: str) -> None:
    """Intention: an answered prompt proves delivery, never truth or usefulness.

    Keep no prompt/answer bytes here. Full slice containment verifies selected
    fact coverage; shortened/transformed prompts retain provenance as unverified.
    """
    scope = _ACTIVE.get()
    if scope is None or not scope["selected"]:
        return
    text = str(prompt)
    complete = bool(scope["text"]) and scope["text"] in text
    scope["calls"].append({
        "model": str(model), "call": len(scope["calls"]), "at": now_iso(),
        "prompt_sha256": sha256_hex(text.encode("utf-8")), "prompt_chars": len(text),
        "coverage": "full_slice" if complete else "unverified",
        "selected": scope["selected"],
        "verified_fact_keys": sorted({str(row["key"]) for row in scope["selected"]
                                      if complete and row.get("key")}),
    })


def unwrap(done: dict) -> tuple[dict, dict | None]:
    """Intention: observation metadata never becomes a worker result or target."""
    value = done.get("value")
    # Intention: Pathway resume returns the stored supervised result, one
    # layer outside its original value. Only unwrap our own marked envelope.
    if (done.get("outcome") == "already_done" and isinstance(value, dict)
            and isinstance(value.get("value"), dict) and ENVELOPE in value["value"]):
        value = value["value"]
    if not isinstance(value, dict) or ENVELOPE not in value:
        return done, None
    delivery = value[ENVELOPE]
    result = (value.get("result") if delivery.get("wrapped_result") else
              {key: part for key, part in value.items() if key != ENVELOPE})
    return dict(done, value=result), delivery


def encode(delivery: dict, item: dict, occurrence: str, source: dict) -> list:
    """Intention: existing three-type fact tags hold observations, not KG grades."""
    batch = []
    for call in delivery["calls"]:
        event_id = sha256_hex(canonical([delivery["id"], call["call"]]).encode("utf-8"))
        observation = dict(call, kind="lookup", delivery=delivery["id"], id=event_id,
                           work_id=str(item["item"]), work_kind=str(item.get("kind") or ""),
                           occurrence=str(occurrence), focus=str(item.get("target") or ""),
                           source={key: source[key] for key in ("seq", "hash", "receipt")
                                   if key in source})
        records, act = facts.stated({"subject": "lookup:" + event_id, "relation": "has",
                                    "attr": "kg_lookup", "value": canonical(observation),
                                    "valid_from": call["at"]})
        batch.append({"records": records, "act": act})
    return batch


def keep(batch: list) -> list:
    """Intention: Pathway alone persists this pure result into receipts/journal."""
    return batch


def record(pathway, done: dict, item: dict, occurrence: str, score: int):
    """Intention: recording obeys the same guard/stop/receipt door as task work.

    A replay already has its original do_work evidence; never credit a new
    delivery for it. A stopped/refused tag action stays visible in the journal.
    """
    clean, delivery = unwrap(done)
    recorded = None
    if delivery and delivery["calls"] and done.get("outcome") == "ok":
        batch = encode(delivery, item, occurrence, done["entry"])
        recorded = pathway.act("record_kg_lookups", keep, target=str(item["item"]),
                               args=(batch,), occurrence=delivery["id"],
                               mutating=True, score=score, isolate=False,
                               consumed=("journal:do_work",), produced=("journal:kg_lookups",))
    return clean, recorded


def _lookup_value(value, evidence):
    """Intention: read the full verified payload, never count a journal preview."""
    if isinstance(value, dict) and value.get("evidence") and value.get("shape") == "json":
        if evidence is None:
            raise ValueError("lookup payload requires its evidence reader")
        return json.loads(evidence.text(value["evidence"]))
    return value


def observations(entries, evidence=None):
    """Intention: unique delivery events, including duplicate journal replay rows."""
    seen = set()
    for entry in entries:
        if entry.get("verb") != "record_kg_lookups" or entry.get("outcome") not in {"ok", "already_done"}:
            continue
        batch = _lookup_value(entry.get("value"), evidence) or []
        if entry.get("outcome") == "already_done" and isinstance(batch, dict):
            batch = _lookup_value(batch.get("value"), evidence) or []
        for tagged in batch:
            row = facts.read(tagged["records"], tagged["act"])["row"]
            event = json.loads(row["value"])
            if event["id"] not in seen:
                seen.add(event["id"])
                yield event


def frequency(entries, evidence=None) -> dict:
    """Intention: count verified fact deliveries separately from unknown coverage."""
    counts, unknown = {}, 0
    for event in observations(entries, evidence=evidence):
        unknown += int(event["coverage"] != "full_slice")
        for key in event["verified_fact_keys"]:
            counts[key] = counts.get(key, 0) + 1
    return {"verified_fact_deliveries": counts, "unverified_calls": unknown}

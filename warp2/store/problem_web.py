# WARP2/warp2/store/problem_web.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/problem_web.py
#  Used by   : warp2/ask/model_learning.py, warp2/models/analysis.py,
#              warp2/run.py, warp2/store/tests/test_problem_web.py,
#              warp2/train/learned_weight.py, warp2/train/mistakes.py,
#              warp2/ui/observer.py, warp2/ui/snapshot.py
#  Uses      : warp2/store/problem_taxonomy.py, warp2/util.py
#  Description:
#    The Problem Web: Knowledge graph lens for error classification,
#    diagnosis, and remediation.
#  User intention:
#    Not written down in this file yet; noted to ask Andrew (2026-09-18).
# ============================================================================
"""The Problem Web: Knowledge graph lens for error classification, diagnosis, and remediation.

Integrates with WebFormer as a first-class named web ('problem').
Classifies faults through a 4-tier taxonomy (General Error -> Pillar -> Class -> Base -> Variant)
and links each flaw to an actionable remediation training batch.
"""
from __future__ import annotations

import ast
import json
import time
import uuid
from pathlib import Path
from typing import Any

from warp2.store.problem_taxonomy import (
    ProblemTaxonomy,
    TaxonomyEntry,
    TAXONOMY_NODES,
)
from warp2.util import now_iso
from warp2.record.swallowed import noted


class ProblemWeb:
    """The Problem Web engine: hierarchical failure diagnosis and remediation tracker."""

    def __init__(self, store: Any = None, state_dir: Path | str | None = None,
                 web_former: Any = None) -> None:
        """Intention: set up the problem taxonomy, the counts ledger file if a state folder is given, and hook
        into webs and store.
        """
        self.store = store
        self.taxonomy = ProblemTaxonomy(TAXONOMY_NODES)
        self.web_former = web_former

        if state_dir:
            self.state_dir = Path(state_dir)
            self.ledger_path = self.state_dir / "knowledge" / "problem_web.json"
            self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        else:
            self.state_dir = None
            self.ledger_path = None

        self._counts: dict[str, int] = {}
        self._load_ledger()
        if self.web_former is not None:
            self._register_with_web_former()
        if self.store is not None:
            self._seed_store_hierarchy()

    def _load_ledger(self) -> None:
        """Intention: read the saved problem counts from the ledger file; start from none if it is missing or
        unreadable.
        """
        if self.ledger_path and self.ledger_path.is_file():
            try:
                data = json.loads(self.ledger_path.read_text(encoding="utf-8"))
                self._counts = {str(k): int(v) for k, v in data.get("counts", {}).items()}
            except Exception:
                self._counts = {}

    def _save_ledger(self) -> None:
        """Intention: write the problem counts to the ledger file through a temp file, so a half write never
        replaces it.
        """
        if self.ledger_path:
            try:
                temp = self.ledger_path.with_suffix(".tmp")
                temp.write_text(
                    json.dumps({"counts": self._counts, "updated_at": now_iso()}, indent=2),
                    encoding="utf-8",
                )
                temp.replace(self.ledger_path)
            except Exception as exc:
                noted("warp2/store/problem_web.py:ProblemWeb._save_ledger", exc)

    def _register_with_web_former(self) -> None:
        """Register into WebFormer as a named web."""
        self.web_former.form_web(
            name="problem",
            allowed_types={"problem", "diagnoses", "remediates", "flaw_signature", "incident", "contains"},
            description="The Problem Web: hierarchical error classification, fine-grained diagnosis, and remediation links",
            traversal_rule="hierarchical",
        )

    def _seed_store_hierarchy(self) -> None:
        """Assert taxonomy nodes and parent-child edges into the store.

        Intention: ONCE PER TAXONOMY, NOT ONCE PER USE. This ran every time a
        ProblemWeb was made with a store — every refusal, and every two
        seconds in the cockpit — and each run asked the store about ~80 nodes
        several times over: 3.9 s of every cockpit reading (measured
        2026-09-18). The taxonomy's own digest is kept on `problem:taxonomy`;
        when it matches, the facts are already there.
        """
        if self.store is None:
            return
        import hashlib
        digest = hashlib.sha256(json.dumps(
            sorted((e.id, e.name, e.tier, e.parent_id or "", e.remediation_batch or "")
                   for e in self.taxonomy.entries.values())).encode("utf-8")).hexdigest()[:16]
        seeded = self.store.current(subject="problem:taxonomy", attr="seeded_digest")
        if seeded and seeded[0].get("value") == digest:
            return
        try:
            for entry in self.taxonomy.entries.values():
                self.store.assert_fact(
                    subject=entry.id,
                    relation="has",
                    attr="name",
                    value=entry.name,
                )
                self.store.assert_fact(
                    subject=entry.id,
                    relation="has",
                    attr="tier",
                    value=entry.tier,
                )
                if entry.parent_id:
                    self.store.assert_fact(
                        subject=entry.parent_id,
                        relation="contains",
                        obj=entry.id,
                    )
                if entry.remediation_batch:
                    self.store.assert_fact(
                        subject=entry.id,
                        relation="has",
                        attr="remediation",
                        value=entry.remediation_batch,
                    )
            self.store.assert_fact("problem:taxonomy", "has", attr="seeded_digest", value=digest)
        except Exception as exc:
            noted("warp2/store/problem_web.py:ProblemWeb._seed_store_hierarchy", exc)

    def classify(self, error_text: str) -> dict[str, Any]:
        """Classify error text into the finest matching taxonomy node."""
        entry = self.taxonomy.classify_text(error_text)
        if entry is None:
            entry = self.taxonomy.get("problem:general:unclassified") or self.taxonomy.root()

        ancestors = self.taxonomy.ancestors(entry.id)
        path_str = " > ".join(a.name for a in ancestors)

        return {
            "node_id": entry.id,
            "name": entry.name,
            "tier": entry.tier,
            "path": path_str,
            "parent_id": entry.parent_id,
            "description": entry.description,
            "remediation_batch": entry.remediation_batch,
            "severity": entry.severity,
        }

    def record_incident(self, source: str, error_text: str,
                        context: dict[str, Any] | None = None) -> dict[str, Any]:
        """Record an error occurrence in the Problem Web and assert store fact."""
        classification = self.classify(error_text)
        node_id = classification["node_id"]

        # Increment local counts for leaf and all ancestors
        entry = self.taxonomy.get(node_id)
        if entry:
            for ancestor in self.taxonomy.ancestors(entry.id):
                self._counts[ancestor.id] = self._counts.get(ancestor.id, 0) + 1
        else:
            self._counts[node_id] = self._counts.get(node_id, 0) + 1

        self._save_ledger()

        # Assert incident fact in store if available
        if self.store is not None:
            try:
                incident_id = f"inc_{now_iso().replace(':', '_')}_{uuid.uuid4().hex[:6]}"
                payload = {
                    "source": source,
                    "error_text": error_text[:300],
                    "problem_id": node_id,
                    "tier": classification["tier"],
                    "remediation": classification["remediation_batch"],
                    "context": context or {},
                    "ts": now_iso(),
                }
                self.store.assert_fact(
                    subject=f"incident:{incident_id}",
                    relation="supports",
                    obj=node_id,
                    value=json.dumps(payload),
                )
                self.store.assert_fact(
                    subject=node_id,
                    relation="has",
                    attr="occurrences",
                    value=str(self._counts.get(node_id, 1)),
                )
            except Exception as exc:
                noted("warp2/store/problem_web.py:ProblemWeb.record_incident", exc)

        return {
            **classification,
            "occurrences": self._counts.get(node_id, 1),
            "source": source,
        }

    def record_bad_stamp(self, stamper: str, target: str, complaint: str,
                         digest: str = "") -> dict[str, Any]:
        """Intention: when a negative stamp fails re-test on appeal, mint a bad_stamp variant error type for that stamp signature and record the incident against the stamper."""
        import hashlib
        clean_complaint = str(complaint or "refusal").strip()
        sig = str(digest or hashlib.sha256(clean_complaint.encode("utf-8")).hexdigest()[:12])
        entry = self.taxonomy.mint_stamp_variant(sig, stamper, clean_complaint)
        if self.store is not None:
            try:
                self.store.assert_fact(entry.id, "has", attr="name", value=entry.name)
                self.store.assert_fact(entry.id, "has", attr="tier", value=entry.tier)
                if entry.parent_id:
                    self.store.assert_fact(entry.parent_id, "contains", obj=entry.id)
                if entry.remediation_batch:
                    self.store.assert_fact(entry.id, "has", attr="remediation", value=entry.remediation_batch)
            except Exception as exc:
                noted("warp2/store/problem_web.py:ProblemWeb.record_bad_stamp", exc)
        return self.record_incident(
            source=str(stamper or "gate"),
            error_text=f"bad_stamp:{sig} on {target}: {clean_complaint}",
            context={"target": str(target), "stamp_digest": sig, "overturned_complaint": clean_complaint[:300]},
        )

    def get_hotspots(self, limit: int = 10) -> list[dict[str, Any]]:
        """Return the most frequent problem categories, highest counts first."""
        rows = []
        sorted_nodes = sorted(
            self._counts.items(),
            key=lambda x: (
                -x[1],
                0 if self.taxonomy.get(x[0]) and self.taxonomy.get(x[0]).tier == "variant" else
                1 if self.taxonomy.get(x[0]) and self.taxonomy.get(x[0]).tier == "base" else 2,
            ),
        )
        for node_id, count in sorted_nodes:
            entry = self.taxonomy.get(node_id)
            if entry is None or entry.tier in ("root", "pillar"):
                # Skip broad root and pillars in hotspots to emphasize actionable bases/variants
                continue
            ancestors = self.taxonomy.ancestors(entry.id)
            path_str = " > ".join(a.name for a in ancestors)
            rows.append({
                "node_id": entry.id,
                "name": entry.name,
                "tier": entry.tier,
                "path": path_str,
                "occurrences": count,
                "remediation_batch": entry.remediation_batch,
                "severity": entry.severity,
            })
            if len(rows) >= limit:
                break
        return rows

    def get_tree(self) -> dict[str, Any]:
        """Return full recursive tree of the Problem Web with occurrence counts."""
        def _build_subtree(entry: TaxonomyEntry) -> dict[str, Any]:
            """Intention: one taxonomy entry with its count and all its children, built the same way all the way
            down.
            """
            children_entries = self.taxonomy.children(entry.id)
            return {
                "id": entry.id,
                "name": entry.name,
                "tier": entry.tier,
                "description": entry.description,
                "remediation": entry.remediation_batch,
                "occurrences": self._counts.get(entry.id, 0),
                "children": [_build_subtree(c) for c in children_entries],
            }

        root_entry = self.taxonomy.root()
        root_tree = _build_subtree(root_entry) if root_entry else None

        return {
            "web": "problem",
            "root": root_tree,
            "pillars": [_build_subtree(p) for p in self.taxonomy.pillars()],
            "total_incidents": self._counts.get("problem:general", 0),
        }

    def diagnose_code(self, code: str) -> list[dict[str, Any]]:
        """Run diagnostic checks on Python code to identify latent problem web nodes."""
        findings = []
        if not code.strip():
            c = self.classify("empty_response")
            findings.append(c)
            return findings

        # 1. Check AST parsing (Syntax errors)
        try:
            tree = ast.parse(code)
        except SyntaxError as err:
            err_str = f"SyntaxError line {err.lineno}: {err.msg}"
            findings.append(self.classify(err_str))
            return findings

        # 2. Check for stub markers (Contract violations)
        code_lower = code.lower()
        if "your code here" in code_lower or "pass  # stub" in code_lower:
            findings.append(self.classify("placeholder marker present: your code here"))
        if "notimplementederror" in code_lower:
            findings.append(self.classify("raises notimplementederror instead of implementing"))

        # 3. Check for wildcard imports (Syntax / Namespace violations)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and any(a.name == "*" for a in node.names):
                findings.append(self.classify("wildcard imports are not accepted"))
                break

        # 4. Check for unhandled division by zero literals (Runtime arithmetic)
        for node in ast.walk(tree):
            if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)):
                if isinstance(node.right, ast.Constant) and node.right.value == 0:
                    findings.append(self.classify("ZeroDivisionError: division by zero"))
                    break

        # 5. Check for infinite loops (Logic flaws: while True without exit)
        for node in ast.walk(tree):
            if isinstance(node, ast.While):
                if isinstance(node.test, ast.Constant) and bool(node.test.value) is True:
                    has_exit = False
                    for child in ast.walk(node):
                        if child is node:
                            continue
                        if isinstance(child, (ast.Break, ast.Return, ast.Raise)):
                            has_exit = True
                            break
                    if not has_exit:
                        findings.append(self.classify("infinite loop: while True condition without break or return"))
                        break

        # 6. Check for unreachable code / dead statements (Logic flaws: statements after return/raise)
        for node in ast.walk(tree):
            if hasattr(node, "body") and isinstance(node.body, list) and len(node.body) > 1:
                terminator_hit = False
                for stmt in node.body:
                    if terminator_hit:
                        findings.append(self.classify("unreachable code: statement exists after return or raise"))
                        break
                    if isinstance(stmt, (ast.Return, ast.Raise)):
                        terminator_hit = True

        # 7. Check for constant/tautological conditionals (Logic flaws: if True / if False)
        for node in ast.walk(tree):
            if isinstance(node, ast.If) and isinstance(node.test, ast.Constant):
                findings.append(self.classify(f"tautological condition: always evaluates to {node.test.value}"))
                break

        if not findings:
            findings.append({
                "node_id": "clean",
                "name": "No Flaws Detected",
                "tier": "clean",
                "path": "Clean Code",
                "remediation_batch": "none",
                "description": "Code passed all static problem web diagnostic checks",
                "severity": "none",
            })

        return findings

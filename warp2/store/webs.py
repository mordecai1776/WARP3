# WARP2/warp2/store/webs.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/webs.py
#  Used by   : the loop, search, and models wanting a specific lens over the KG.
#  Uses      : warp2/store/store.py, warp2/store/logic.py.
#  Description:
#    The Web Formation System. Defines named webs as lenses over relations
#    and tags in the store, and enables the dynamic creation of new webs.
#  User intention (Andrew, 2026-09-15):
#    "and we need to have a way to have these work on webs of things that share
#    logic but that might take a new web system... There is the overgraph that
#    is more of a semantic web now we have a logic web. We should add more and
#    have the ability to form more."
# ============================================================================
from __future__ import annotations

from typing import Any
from warp2.record.swallowed import noted


class Web:
    """A named logical or structural lens over the knowledge graph.

    Intention: a Web is not a heavy separate storage table. It is a defined
    lens with allowed relation/tag types and traversal rules that let models
    and queries focus on a specific flow without noise.
    """

    def __init__(self, name: str, allowed_types: set[str] | list[str],
                 description: str = "", traversal_rule: str = "forward"):
        """Intention: one named web: the link types it lets through, a description and how it is walked."""
        self.name = str(name).strip().lower()
        self.description = str(description).strip()
        self.allowed_types = {str(t).strip().lower() for t in allowed_types}
        self.traversal_rule = str(traversal_rule).strip()

    def matches(self, tag_type: str) -> bool:
        """Check if a tag or relation type is admitted into this web.

        Intention: fast membership check for filtering and traversal.
        """
        return str(tag_type).strip().lower() in self.allowed_types

    def as_dict(self) -> dict[str, Any]:
        """Dictionary serialisation of the web definition.

        Intention: clean representation for inspection and facts.
        """
        return {
            "name": self.name,
            "description": self.description,
            "allowed_types": sorted(self.allowed_types),
            "traversal_rule": self.traversal_rule,
        }

    def __repr__(self) -> str:
        """Intention: show the web's name and how many types it allows, for reading in logs and tests."""
        return f"<Web {self.name} types={len(self.allowed_types)}>"


class WebFormer:
    """Registry, former, and query engine for Knowledge Graph webs.

    Intention: holds the known webs, allows dynamic formation of new webs,
    and guides traversals through a chosen web lens.
    """

    def __init__(self, store: Any = None):
        """Intention: keep the store and start with the default webs registered."""
        self.store = store
        self._webs: dict[str, Web] = {}
        self._register_default_webs()

    def _register_default_webs(self) -> None:
        """Register the foundational web systems."""
        # 1. Semantic Web (The Overgraph)
        self.form_web(
            name="semantic",
            allowed_types={"point", "phrase", "tag"},
            description="The Overgraph semantic web: distilled words, phrases, and categories",
            traversal_rule="bidirectional",
        )
        # 2. Action Web (Procedural Memory)
        self.form_web(
            name="action",
            allowed_types={"action", "recipe", "procedural"},
            description="Procedural action web: action sequences, recipes, degrees of separation",
            traversal_rule="forward",
        )
        # 3. Structural Web (Code Tree)
        self.form_web(
            name="structural",
            allowed_types={"contains", "defines"},
            description="The structural code web: files, modules, symbols, definitions",
            traversal_rule="forward",
        )
        # 4. Provenance Web (Truth & Evidence)
        self.form_web(
            name="provenance",
            allowed_types={
                "supports", "derives", "depends_on", "contradicts",
                "invalidates", "triggers", "updates",
            },
            description="Provenance web: derivation history, lifecycle, and causal evidence",
            traversal_rule="forward",
        )
        # 5. Logic Web (Directional Logic Flow)
        self.form_web(
            name="logic",
            allowed_types={
                "supports", "disagrees", "disconnected", "equivalent",
                "requires", "part_of", "causes", "inverts",
            },
            description="The Logic Web: directional logic, signed temperatures, prerequisites, inverses",
            traversal_rule="forward",
        )
        # 6. Lens Web. Folded into the tag network on 2026-09-18: the context
        # reading is learned per model and kind as `performance:context:*`
        # facts on the reading configurations (warp2/store/context_reading.py).
        self.form_web(
            name="lens",
            allowed_types={"configuration", "performance", "trials"},
            description="The Lens Web: the context reading each model does best with, learned by use",
            traversal_rule="forward",
        )
        # 7. Karma Web (Universal Connection & Mutual Pull)
        self.form_web(
            name="karma",
            allowed_types={"karma_tension", "tension", "strain", "balanced", "equilibrium"},
            description="The Karma Web: universal connection and mutual pull — every action strains connected anchors until balance is restored",
            traversal_rule="bidirectional",
        )
        # 8. Problem Web (Hierarchical Error Diagnosis & Common Problem System)
        self.form_web(
            name="problem",
            allowed_types={"problem", "diagnoses", "remediates", "flaw_signature", "incident", "contains"},
            description="The Problem Web: hierarchical error classification, fine-grained diagnosis, and remediation links",
            traversal_rule="hierarchical",
        )
        # 9. Training Web (Contrastive Training Blocks & Potential Space Boundaries across all modalities)
        self.form_web(
            name="training",
            allowed_types={
                "trains", "anchored_to", "has_positive", "has_negative",
                "contrasts_with", "synthesizes_from", "inflates", "near_miss",
                "exemplar", "boundary_of", "potential_space",
                "expresses_modality", "fuses_with", "translates_to",
                "cross_modal_with", "modal_boundary",
            },
            description="The Training Web: contrastive training blocks, positive footprints, negative boundaries, all-modality topologies, and synthetic inflation",
            traversal_rule="bidirectional",
        )
        # 10. Practice Web (Best practice per code part, from the record).
        # Intention (Andrew, 2026-11-02: "the best practice for a code part in the warp to be obvious to models ...
        # a system or web in the kg"; BUILD_LOG 1076): one web per code file in warp2/webs/practice.py; here it is
        # registered beside the other web systems so the KG lists it with them.
        self.form_web(
            name="practice",
            allowed_types={"practice", "says", "example", "evidence", "practice_kind", "contains", "closed_at"},
            description="The Practice Web: each code file's practices — Andrew's design words, builds undone or "
                        "proven by a failing-then-passing test, the tree rule — and its neighbours' practices",
            traversal_rule="bidirectional",
        )

    def form_web(self, name: str, allowed_types: set[str] | list[str],
                 description: str = "", traversal_rule: str = "forward") -> Web:
        """Form and register a new web system.

        Intention: dynamic web formation so models or users can define
        specialised reasoning lenses as needed.
        """
        w = Web(name=name, allowed_types=allowed_types,
                description=description, traversal_rule=traversal_rule)
        self._webs[w.name] = w
        if self.store is not None:
            try:
                self.store.assert_fact(
                    subject=f"web:{w.name}",
                    relation="has",
                    attr="definition",
                    value=w.as_dict(),
                )
            except Exception as exc:
                noted("warp2/store/webs.py:WebFormer.form_web", exc)
        return w

    def get_web(self, name: str) -> Web | None:
        """Retrieve a registered web by name.

        Intention: lookup for search and models.
        """
        return self._webs.get(str(name).strip().lower())

    def list_webs(self) -> list[dict[str, Any]]:
        """List all available web systems with their specifications.

        Intention: transparent discovery of all reasoning webs.
        """
        return [w.as_dict() for w in self._webs.values()]



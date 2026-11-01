# WARP2/warp2/store/logic.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/logic.py
#  Used by   : warp2/store/webs.py (the Logic Web), warp2/work/side/logic.py
#              (writes the tags); models, search, and gate
#              asking how concepts connect logically and how truth/energy flows.
#  Uses      : warp2/store/store.py (ordinary facts in the store), warp2/util.py.
#  Description:
#    Directional logic tags and higher inverse logic for the knowledge graph.
#    Maps out simple and higher-order logic between concepts using a signed
#    temperature scale (-1.0 to +1.0) and strictly checked prerequisite data.
#  User intention (Andrew, 2026-09-15):
#    "we need to add more to the tag system... a set of tags to determine
#    connection of smaller concepts that better lets the logic flow. A simple
#    4 way system, disconnected, supports with a temp, disagrees with temp,
#    other for minor stuff... with the pos or neg being which one it is...
#    and we will have the first other as a tag to other thing to say it is
#    equivalent... and look for more logic to put there. We should have them
#    all under the same kind of thing as logic tags and have the type be in the
#    data and have that be a prerequisite of the needed data for the tag...
#    we should also create a system for their creation and of the creation of
#    new types... not just inverts inverse higher logic."
# ============================================================================
from __future__ import annotations

import json
from typing import Any, Callable


class LogicError(ValueError):
    """Refused logic tag creation or validation.

    Intention: a logic tag missing prerequisite data or violating its schema
    must fail at the door, rather than silently polluting the store with
    uncheckable edges.
    """


class LogicTag:
    """A directional logic link between two concepts.

    Intention: represents a single one-way logical relation with strictly
    typed payload data and an optional signed temperature (-1.0 to +1.0).
    """

    def __init__(self, source: str, target: str, type_name: str,
                 data: dict[str, Any] | None = None, temp: float | None = None):
        """Intention: one typed link from source to target, with its data and a temperature taken from the
        argument or the data.
        """
        self.source = str(source).strip()
        self.target = str(target).strip()
        self.type_name = str(type_name).strip()
        self.data = dict(data or {})
        if temp is not None:
            self.temp = float(temp)
        elif "temp" in self.data:
            self.temp = float(self.data["temp"])
        else:
            self.temp = None

    def as_dict(self) -> dict[str, Any]:
        """Dictionary serialisation of the logic tag.

        Intention: clean serialisation for facts and receipts.
        """
        out: dict[str, Any] = {
            "source": self.source,
            "target": self.target,
            "type": self.type_name,
            "data": dict(self.data),
        }
        if self.temp is not None:
            out["temp"] = self.temp
        return out

    def __repr__(self) -> str:
        """Intention: show the link as source -> type -> target (and temperature), for reading in logs and tests.
        """
        temp_str = f" temp={self.temp}" if self.temp is not None else ""
        return f"<LogicTag {self.source} -> {self.type_name} -> {self.target}{temp_str}>"


class LogicRegistry:
    """Registry and validator for logic tag types and higher inverse logic.

    Intention: holds the prerequisite data schemas for every logic tag type,
    validates creation, allows dynamic registration of new types, and computes
    higher inverse logic operations (contrapositive, duals, opposites).
    """

    def __init__(self):
        """Intention: start the table of link types with the default ones already registered."""
        self._types: dict[str, dict[str, Any]] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        """Register the built-in logic tag types."""
        # 1. supports (+0.1 to +1.0)
        self.register_type(
            "supports",
            required_fields=("temp",),
            validator=self._validate_supports,
            description="Concept A positively reinforces Concept B with signed temp > 0",
        )
        # 2. disagrees (-1.0 to -0.1)
        self.register_type(
            "disagrees",
            required_fields=("temp",),
            validator=self._validate_disagrees,
            description="Concept A conflicts with or resists Concept B with signed temp < 0",
        )
        # 3. disconnected (0.0)
        self.register_type(
            "disconnected",
            required_fields=(),
            validator=self._validate_disconnected,
            description="Concepts are logically independent; no energy or truth flows",
        )
        # 4. equivalent (first 'other')
        self.register_type(
            "equivalent",
            required_fields=(),
            description="Concept A is equivalent/synonymous to Concept B",
        )
        # 5. requires (prerequisite dependency)
        self.register_type(
            "requires",
            required_fields=(),
            description="Concept B cannot function or exist without Concept A",
        )
        # 6. part_of (sub-concept / scope)
        self.register_type(
            "part_of",
            required_fields=(),
            description="Concept A is a constituent piece or sub-concept of Concept B",
        )
        # 7. causes (trigger / causal flow)
        self.register_type(
            "causes",
            required_fields=(),
            description="Concept A causes or triggers Concept B",
        )
        # 8. inverts (higher inverse logic / duality / negation)
        self.register_type(
            "inverts",
            required_fields=(),
            description="Concept A is the inverse, dual, or direct opposite of Concept B",
        )

    def register_type(self, name: str, required_fields: tuple[str, ...],
                      validator: Callable[[dict[str, Any]], None] | None = None,
                      description: str = "") -> None:
        """Register a new logic tag type.

        Intention: dynamic extensibility so new logic types can be formed
        with their prerequisite data requirements enforced automatically.
        """
        name = str(name).strip().lower()
        if not name:
            raise LogicError("Logic tag type name cannot be empty")
        self._types[name] = {
            "name": name,
            "required_fields": tuple(required_fields),
            "validator": validator,
            "description": description,
        }

    def known_types(self) -> list[str]:
        """List all currently registered logic tag types.

        Intention: inspection for UI, observer, and models.
        """
        return sorted(self._types.keys())


    # -- validators for default types --

    def _validate_supports(self, data: dict[str, Any]) -> None:
        """Intention: refuse a 'supports' link unless its temperature is a number above 0 and at most 1."""
        raw_temp = data.get("temp")
        if raw_temp is None:
            raise LogicError("'supports' requires 'temp' in prerequisite data")
        try:
            temp = float(raw_temp)
        except (ValueError, TypeError):
            raise LogicError(f"'supports' temp must be a number, got {raw_temp!r}")
        if not (0.0 < temp <= 1.0):
            raise LogicError(f"'supports' temp must be in range (0.0, 1.0], got {temp}")

    def _validate_disagrees(self, data: dict[str, Any]) -> None:
        """Intention: refuse a 'disagrees' link unless its temperature is a number from -1 up to (not including)
        0.
        """
        raw_temp = data.get("temp")
        if raw_temp is None:
            raise LogicError("'disagrees' requires 'temp' in prerequisite data")
        try:
            temp = float(raw_temp)
        except (ValueError, TypeError):
            raise LogicError(f"'disagrees' temp must be a number, got {raw_temp!r}")
        if not (-1.0 <= temp < 0.0):
            raise LogicError(f"'disagrees' temp must be in range [-1.0, 0.0), got {temp}")

    def _validate_disconnected(self, data: dict[str, Any]) -> None:
        """Intention: refuse a 'disconnected' link whose temperature is given and is not 0."""
        if "temp" in data:
            try:
                temp = float(data["temp"])
                if temp != 0.0:
                    raise LogicError(f"'disconnected' temp must be 0.0, got {temp}")
            except (ValueError, TypeError):
                raise LogicError(f"'disconnected' temp must be 0.0, got {data['temp']!r}")

    # -- tag creation --

    def create_tag(self, source: str, target: str, type_name: str,
                   temp: float | None = None, **extra_data: Any) -> LogicTag:
        """Create and validate a LogicTag against prerequisite requirements.

        Intention: the single creation door that refuses invalid logic tags.
        """
        src = str(source).strip()
        tgt = str(target).strip()
        tname = str(type_name).strip().lower()

        if not src:
            raise LogicError("Logic tag requires a non-empty source concept")
        if not tgt:
            raise LogicError("Logic tag requires a non-empty target concept")
        if tname not in self._types:
            raise LogicError(
                f"Unknown logic tag type {tname!r}; known types are: {', '.join(self.known_types())}"
            )

        payload = dict(extra_data)
        if temp is not None:
            payload["temp"] = float(temp)

        # Check required fields
        schema_info = self._types[tname]
        for field in schema_info["required_fields"]:
            if field not in payload:
                raise LogicError(
                    f"Logic tag type {tname!r} requires field {field!r} in prerequisite data"
                )

        # Run custom validator if defined
        validator = schema_info.get("validator")
        if validator:
            validator(payload)

        return LogicTag(source=src, target=tgt, type_name=tname, data=payload, temp=temp)

    # -- higher inverse logic --

    def contrapositive(self, tag: LogicTag) -> LogicTag:
        """Compute the higher contrapositive logic tag.

        Intention: In higher logic, if A causes B, then (not B) causes (not A).
        If A supports B with temp +T, then (not B) disagrees with A with temp -T.
        """
        not_target = f"not({tag.target})"
        not_source = f"not({tag.source})"

        if tag.type_name == "causes":
            return self.create_tag(not_target, not_source, "causes", **tag.data)
        elif tag.type_name == "requires":
            # B requires A => (not A) causes (not B)
            return self.create_tag(not_source, not_target, "causes", **tag.data)
        elif tag.type_name == "supports":
            # A supports B (+T) => (not B) disagrees with A (-T)
            t = -(tag.temp if tag.temp is not None else 0.5)
            return self.create_tag(not_target, tag.source, "disagrees", temp=t)
        elif tag.type_name == "disagrees":
            # A disagrees with B (-T) => (not B) supports A (+|T|)
            t = abs(tag.temp if tag.temp is not None else 0.5)
            return self.create_tag(not_target, tag.source, "supports", temp=t)
        elif tag.type_name == "inverts":
            # Inversion is symmetric: A inverts B => B inverts A
            return self.create_tag(tag.target, tag.source, "inverts", **tag.data)
        else:
            return self.create_tag(not_target, not_source, tag.type_name, **tag.data)

    def dual(self, tag: LogicTag) -> LogicTag:
        """Compute the dual / complementary logic tag.

        Intention: maps a logic relation into its dual space (e.g., support
        flips to disagreement under negated premises).
        """
        if tag.type_name == "supports":
            inv_temp = -(tag.temp if tag.temp is not None else 0.5)
            return self.create_tag(tag.source, tag.target, "disagrees", temp=inv_temp)
        elif tag.type_name == "disagrees":
            pos_temp = abs(tag.temp if tag.temp is not None else 0.5)
            return self.create_tag(tag.source, tag.target, "supports", temp=pos_temp)
        elif tag.type_name == "inverts":
            return self.create_tag(tag.target, tag.source, "inverts", **tag.data)
        return self.create_tag(tag.source, tag.target, tag.type_name, **tag.data)


class LogicStore:
    """Store interface for persisting and querying logic tags.

    Intention: connects LogicTags to the underlying Store without bypassing
    the guarded store door.
    """

    def __init__(self, store: Any, registry: LogicRegistry | None = None):
        """Intention: keep the store the links are written through and the type table (the default one if none
        given).
        """
        self.store = store
        self.registry = registry or LogicRegistry()

    def attach(self, source: str, target: str, type_name: str,
               temp: float | None = None, **extra_data: Any) -> str:
        """Validate and state a logic tag in the store.

        Intention: validates prerequisite data and records the tag as an
        immutable fact in the store.
        """
        tag = self.registry.create_tag(source, target, type_name, temp=temp, **extra_data)
        attr = f"logic:{tag.type_name}:{tag.target}"
        return self.store.assert_fact(
            subject=tag.source,
            relation="has",
            attr=attr,
            value=json.dumps(tag.as_dict()),
        )


    def all_tags(self) -> list[LogicTag]:
        """Retrieve all active logic tags across the entire store.

        Intention: snapshot reader and knowledge graph view need the complete
        logic tag network.
        """
        out: list[LogicTag] = []
        if getattr(self.store, "view", None) is not None:
            rows = self.store.view.query(
                "SELECT subject, attr, value, evidence FROM fact "
                "WHERE valid_to IS NULL AND attr LIKE 'logic:%'"
            )
            for r in rows:
                source = str(r.get("subject") or "")
                val_raw = r.get("value")
                if not val_raw and r.get("evidence"):
                    val_raw = self.store.payload(r["evidence"])
                if isinstance(val_raw, str):
                    try:
                        val = json.loads(val_raw)
                    except Exception:
                        val = {}
                elif isinstance(val_raw, dict):
                    val = val_raw
                else:
                    val = {}
                if "type" in val and "target" in val:
                    out.append(
                        LogicTag(
                            source=source,
                            target=val["target"],
                            type_name=val["type"],
                            data=val.get("data", {}),
                            temp=val.get("temp"),
                        )
                    )
        return out


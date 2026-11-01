# WARP2/warp2/projects/capabilities.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/projects/capabilities.py
#  Used by   : warp2/ask/talk.py, warp2/ask/window.py.
#  Uses      : warp2/store/projects.py, warp2/store/store.py; stdlib re.
#  Description:
#    Dynamic registry of what this machine can and cannot do, derived from its
#    registered projects and verified areas.
#  User intention (Andrew, 2026-09-07):
#    "We need to have a evolveing system of what it can and cant do. Through
#    that project system... and if it cant do something that needs to become a
#    project."
#  Principles: Clean — grounded in verifiable facts about projects and areas.
#    Adaptive — as new projects are adopted and areas pass verification, the
#    capability map expands automatically.
# ============================================================================
from __future__ import annotations

import re


# Base capability profiles for known projects. When areas are built and verified,
# capabilities advance to verified status.
PROJECT_CAPABILITY_PROFILES: dict[str, list[dict]] = {
    "centering_image": [
        {
            "name": "image_generation",
            "keywords": ("image", "picture", "draw", "photo", "drawing", "render", "illustration", "visual"),
            "description": "Generate visual images and drawings of subjects using native Eye pixel pairs and tag conditioning",
            "takes_requests": True,
        },
        {
            "name": "image_reference_search",
            "keywords": ("reference image", "search commons", "wikimedia photo"),
            "description": "Search and retrieve real-world visual reference images from Wikimedia Commons",
            "takes_requests": False,
        },
        {
            "name": "video_generation",
            "keywords": ("video", "clip", "animation", "animated gif", "motion sequence", "animate"),
            "description": "Generate multi-frame animated video sequences and motion clips using Eye pixel pairs",
            "takes_requests": True,
        },
    ],
    "behemoth_eye": [
        {
            "name": "neural_network_pairs",
            "keywords": ("network pair", "dual network", "opposing pairs", "deep lane"),
            "description": "Process data through paired neural units with gating and deep recurrence lanes",
            "takes_requests": False,
        },
        {
            "name": "concept_recurrence",
            "keywords": ("concept recurrence", "settling population", "firing rule"),
            "description": "Iteratively cycle activations through concept populations until settled",
            "takes_requests": False,
        },
    ],
    "master": [
        {
            "name": "multi_teacher_routing",
            "keywords": ("route teacher", "master routing", "curriculum"),
            "description": "Route tasks across local teacher models and calibrate student learning",
            "takes_requests": False,
        },
    ],
}


class Capabilities:
    """What this machine can and cannot do across its project ecosystem."""

    def __init__(self, store, projects) -> None:
        """Intention: keep the store and the project register this reads from."""
        self.store = store
        self.projects = projects

    def known_capabilities(self) -> list[dict]:
        """All active capabilities derived from currently registered projects."""
        caps: list[dict] = []
        for name in self.projects.names():
            slug = self.projects.home(name).name
            standing = self.projects.state(name)
            built = standing.get("built", 0)
            total = standing.get("areas", 0)
            status = "verified" if total > 0 and built == total else "in_progress" if built > 0 else "prototype"
            profiles = PROJECT_CAPABILITY_PROFILES.get(slug, [])
            if profiles:
                for profile in profiles:
                    caps.append({
                        "capability": profile["name"],
                        "project": slug,
                        "project_title": name,
                        "description": profile["description"],
                        "keywords": profile["keywords"],
                        "status": status,
                        "takes_requests": profile.get("takes_requests", False),
                    })
            else:
                # Derived generic capability from the project's stated intention
                intention = standing.get("intention") or ""
                caps.append({
                    "capability": f"{slug}_specialty",
                    "project": slug,
                    "project_title": name,
                    "description": intention or f"Work in {name}",
                    "keywords": (slug.replace("_", " "),),
                    "status": status,
                    "takes_requests": False,
                })
        return caps

    ACTION_CUES = ("can you", "please", "make", "create", "build", "generate",
                   "draw", "train", "synthesize", "simulate", "run", "we need",
                   "i want", "add capability", "support")

    def match(self, text: str) -> dict:
        """Check if a requested action matches an existing capability, or identify a gap."""
        wanted = str(text or "").strip().lower()
        if not wanted:
            return {"supported": False, "is_action": False, "reason": "no request specified"}

        caps = self.known_capabilities()
        for cap in caps:
            for keyword in cap["keywords"]:
                if re.search(rf"\b{re.escape(keyword)}\b", wanted):
                    return {
                        "supported": True,
                        "is_action": True,
                        "capability": cap["capability"],
                        "project": cap["project"],
                        "project_title": cap["project_title"],
                        "description": cap["description"],
                        "takes_requests": cap["takes_requests"],
                    }

        # Check if the text is asking for an action rather than inquiring about a topic
        is_action = any(re.search(rf"\b{re.escape(cue)}\b", wanted) for cue in self.ACTION_CUES)
        if not is_action:
            return {"supported": False, "is_action": False, "reason": "inquiry, not an action request"}

        # Gap detection: derive a proposed project name and intention from the request
        slug, intention = self._suggest_project(wanted)
        return {
            "supported": False,
            "is_action": True,
            "suggested_project": slug,
            "suggested_intention": intention,
            "reason": f"No current project provides that capability. It should become project:{slug}.",
        }

    def summary(self) -> str:
        """Concise overview of what the machine can currently do."""
        lines = []
        for cap in self.known_capabilities():
            lines.append(f"  - {cap['capability']} (via {cap['project_title']}): {cap['description']} [{cap['status']}]")
        return "\n".join(lines)

    @staticmethod
    def _suggest_project(wanted: str) -> tuple[str, str]:
        """Formulate a clean project slug and intention from an unsupported request."""
        cleaned = re.sub(r"^(?:can you|please|i want to|make a|create a|build a|help me)\s+", "", wanted)
        cleaned = re.sub(r"[^\w\s]", "", cleaned).strip()
        words = [w for w in cleaned.split() if w not in ("a", "an", "the", "to", "for", "in", "of", "and")]
        slug = "_".join(words[:4]).lower() or "new_capability"
        intention = f"Develop and support {cleaned}" if cleaned else "New capability"
        return slug, intention

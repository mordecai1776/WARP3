# WARP3/bench/set_aside_array_parts.py
#
# ============================================================================
#  Pathway   : WARP3/bench/set_aside_array_parts.py
#  Used by   : run by hand: python -B bench/set_aside_array_parts.py (from WARP3). BUILD_LOG 2587.
#  Uses      : projects/behemoth_eye/eye/set_aside.py (SetAside); state/diagnostics/eye_parts_by_form.json (what each
#              part's kept examples are, counted from the Eye's own kept examples on 2026-12-03); (stdlib) json.
#  Description:
#    The Eye's parts whose kept examples are arrays and never a tag are set aside: named in
#    state/models/eye/set_aside_parts.json with why, when, and the count of their kept examples by form. Nothing
#    is moved or deleted. A part with tag examples, or with none kept, is left alone.
#  User intention (Andrew, 2026-12-03 17:16): "GET RID OF EVERYTHING THAT HAS NOT BEEN TRAINED IN THAT FORM IN THE
#    EYE ... SO GO ON AND DO THAT." Standing rule: nothing is thrown away.
# ============================================================================
"""Set aside the Eye's parts taught only on arrays; nothing is moved or deleted."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from behemoth_eye.eye.set_aside import SetAside  # noqa: E402

COUNTED = ROOT / "state" / "diagnostics" / "eye_parts_by_form.json"
WHY = "taught on arrays, never on the dehydrated form (Andrew, 2026-12-03 17:16)"


def never_tags(counted: dict) -> dict:
    """Intention: the parts with kept examples of which not one is a tag - and what those examples are."""
    return {name: {"kept_examples": said["kept_examples"], "kind": said.get("kind")}
            for name, said in counted.items() if said.get("kept_examples") and "web" not in said["kept_examples"]}


def run() -> dict:
    """Intention: those parts set aside beside the live Eye, and the list as it now stands, said."""
    found = never_tags(json.loads(COUNTED.read_text(encoding="utf-8")))
    parts = SetAside(ROOT / "state" / "models" / "eye").put(sorted(found), WHY, found)
    print(json.dumps({"set_aside_now": len(found), "in_the_list": len(parts), "names": sorted(parts)}, indent=1))
    return parts


if __name__ == "__main__":
    run()

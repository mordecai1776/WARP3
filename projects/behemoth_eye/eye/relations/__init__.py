# WARP3/projects/behemoth_eye/eye/relations/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/relations/__init__.py
#  Used by   : eye/eye.py, eye/keeping.py, eye/hierarchy/, eye/tests.
#  Uses      : eye/relations/{book,gram,four_way,order,mixes}.py.
#  Description:
#    How every two of the Eye's names go together, read from the cascades:
#    synonym, opposite, broader, load order — each a weight, never a label —
#    and a name as a proven weighted mix of others, with plus and minus
#    weights. What is there now is compared with what the Eye has.
#  User intention (Andrew, 2026-09-25): "we need to be able to do combined
#    opposites and weighted opposites as well along with synonyms and other
#    differentiations in all sorts of combinations."
# ============================================================================
"""Relations between the Eye's names."""
from __future__ import annotations

from .book import HOLD_EVERY, RelationBook
from .four_way import readings
from .gram import Gram
from .mixes import between, combined_corr, mix, opposite_of, signed_corr
from .order import Order

__all__ = ["HOLD_EVERY", "Gram", "Order", "RelationBook", "between", "combined_corr", "mix", "opposite_of", "readings", "signed_corr"]

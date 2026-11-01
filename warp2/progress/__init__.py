# WARP2/warp2/progress/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/progress/__init__.py
#  Used by   : warp2/ui/snapshot.py, warp2/app/pages/improving.py,
#              warp2/app/parts/health_card.py.
#  Uses      : nothing.
#  Description:
#    The readings that answer "is it improving?" and "is it healthy?" — each
#    read from a file the warp already writes, never from a default. Plain
#    Python, no window code, so every reading is tested on its own.
#  User intention (Andrew, 2026-10-16): "I want to know if the entire
#    system's improving as a whole"; "is the gui fit for the program";
#    "lets do that now so I can give feedback".
# ============================================================================

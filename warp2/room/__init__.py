# WARP3/warp2/room/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/__init__.py
#  Used by   : warp2/record/supervisor.py (each step's child is fitted to the
#              room), anything that asks how much memory the WARP may use.
#  Uses      : warp2/room/{held,budget,peaks,fence,wait}.py.
#  Description:
#    THE WARP'S ROOM: how much memory the WARP may hold on this machine, now.
#    Never set: the machine's free memory, less the room still owed to the
#    largest other program seen on it (warp2/work/background_room.py). A
#    bigger machine gives a bigger room, a smaller one a smaller room, by the
#    same rule. Each step's child waits until its own measured peak fits,
#    runs fenced to the room it was given, and its peak is kept for next time.
#  User intention (Andrew, 2026-11-09 17:45): "close down the program until we
#    get the ram use down to reasonable levels and get it to be adaptive to what
#    it has access to. That way when it is on a bigger or smaller machine it can
#    still run." (BUILD_LOG 1481.)
# ============================================================================
"""How much memory the WARP may hold on this machine now, and each step fitted to it."""

# WARP2/warp2/wise_men/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/wise_men/__init__.py
#  Used by   : warp2/work/side/wise_men.py (WiseMenStep), the package's tests.
#  Uses      : nothing — marks the package.
#  Description:
#    3 wise men training: several models train off each other's chat. Each
#    model asks a question; all vote on the questions in as many categories
#    as they can tell apart; all vote on which known question to try; all
#    answer it; all vote on the answers the same way; every question and
#    answer, with its votes, goes into the weighted training blocks; repeat.
#    A few legacy models that are never trained vote too, as a known point.
#    This is for chat only — the older chat learning (warp2/chat_learning)
#    stays for the warp's own work.
#  User intention (Andrew, 2026-10-08):
#    "It is a way to get several models to train off of each others chat."
#    "There should be a legacy model that is never trained or changed and
#    that will act like a known point." "Lets have the old system in there
#    as well it is for self work and the 3 wise men is just for chat."
# ============================================================================

# WARP2/warp2/sweep/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/sweep/__init__.py
#  Used by   : warp2/work/side/doctor.py, warp2/run.py (`sweep`).
#  Uses      : nothing itself — each file here is one small part.
#  Description:
#    The doctor's sweep: slop taken out of the work and the knowledge graph.
#    Code that cannot work is archived (never deleted) and its build reopened
#    so the make cycle makes it again; KG facts that are echoes, orphans, or
#    judged wrong by every model are marked untrue with the reason, so the
#    record still holds them and they can be put back.
#  User intention (Andrew, 2026-09-24): "we might need to have a doctor sweep of
#    the work and the kg to get rid of slop." Chose: archive and remake; mark
#    untrue and keep the history.
# ============================================================================

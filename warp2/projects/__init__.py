# WARP2/warp2/projects/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/projects/__init__.py
#  Used by   : warp2/work/loop.py, warp2/run.py.
#  Uses      : nothing. A package marker holds no logic on purpose.
#  Description:
#    The half of a project that faces the machine. warp2/store/projects.py says
#    what a project IS — a name, a home, and areas with intentions. This package
#    says what happens to one: which folders the store has never heard of, what
#    its runs did, and where the things those runs made are kept.
#  User intention (Andrew, 2026-09-07):
#    "All projects should be wired into the warp to where all actions made with
#    them or on them are placed into the kg it should also have there versions
#    and history and all of that needs to be connected to the rest of the kg
#    with the tag system and should be able to worked on by the warp."
#    And: "all projects should be wired in like this" — the mechanism is
#    general, never a bridge written for one project.
#    Measured reason it exists: on 2026-09-07 CENTERING_IMAGE had been in the
#    tree for two days with FOUR runs on disk and ZERO facts in the store. Its
#    card claimed it was written from the store; the store had never heard the
#    name. One run had read `running` for thirteen hours after its last update
#    and another had died on WinError 5, and nothing in the machine could see
#    either.
#  Principles: Clean — a project's facts go through the one store door, its
#    actions through the one pathway, and this package owns neither. Adaptive —
#    a folder is adopted because it is there, so "somebody remembered to
#    register it" stops being a thing that can be forgotten. Smooth — the write
#    rate is set by the loop's own cadence rather than by a cap on how much of
#    a project's activity may be recorded.
# ============================================================================

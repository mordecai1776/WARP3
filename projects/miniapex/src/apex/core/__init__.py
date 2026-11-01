# Path: APEX/prototype_systems/MiniAPEX/src/apex/core/__init__.py
#
# Used by: discovery_growth.py, any future consumer of apex.core
# Uses:    apex/core/probe_commit.py
#
# Description:
#   apex.core — architectural primitives shared across all APEX prototypes.
#
#   Current exports:
#     ProbeCommit      — context-manager / governance wrapper for structural mutations
#     probe_and_commit — convenience function (primary API for DiscoveryGrowth)
#     CommitResult     — result dataclass (committed, delta, mutation_tag, note)
#
# User intention:
#   apex.core provides the "Probe-Measure-Commit" governance layer (Intent 7).
#   It is intentionally small and dependency-free (no torch imports at package
#   level) so it can be imported safely before any model is constructed.

from apex.core.probe_commit import ProbeCommit, CommitResult, probe_and_commit

__all__ = ["ProbeCommit", "CommitResult", "probe_and_commit"]

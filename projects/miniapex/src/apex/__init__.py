# Path: APEX/prototype_systems/MiniAPEX/src/apex/__init__.py
#
# Used by: apex/core/__init__.py, apex/core/probe_commit.py consumers
# Uses:    apex/core/
#
# Description:
#   apex — root package for APEX cross-system utilities that are consumed by
#   prototype subsystems (MiniAPEX, UHE, etc.).
#
#   Intentionally minimal: apex.core is the only sub-package for now.
#   Future sub-packages (apex.io, apex.schedule) go here when needed.
#
# User intention:
#   apex.core houses components that are architectural (not prototype-specific)
#   and must be accessible from any prototype without circular imports.

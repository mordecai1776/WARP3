# WARP3/projects/adaptive_layers_by_attention/src/adaptive_layers/__main__.py
#
# ============================================================================
#  Pathway   : WARP3/projects/adaptive_layers_by_attention/src/adaptive_layers/__main__.py
#  Used by   : `python -m adaptive_layers` (the package's command-line start).
#  Uses      : adaptive_layers/cli.py (app — the command-line application).
#  Description:
#    Starts the adaptive layers engine's command-line application when the
#    package is run as a program.
#  User intention:
#    The project's own start, kept as it was built. Restored 2026-10-09: the
#    warp's header fix had added `from . import __main__`, a file importing
#    itself, which stopped the program starting (check R2); that version is
#    kept in archive/2026-10-09_self_import_main/.
# ============================================================================
from adaptive_layers.cli import app


# Intention: the one thing this file does — hand control to the CLI app.
def main() -> None:
    """Run the adaptive layers command-line application."""
    app()


if __name__ == "__main__":
    main()

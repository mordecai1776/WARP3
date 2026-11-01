# Path: APEX/Holographic Input/src/holographic_input/__main__.py
#
# Used by: (Python's -m flag: `python -m holographic_input`)
# Uses:    holographic_input.cli
#
# Description:
#   Entry point for `python -m holographic_input`. Delegates immediately to the
#   Typer CLI app so all commands are available via the module invocation form.
#
# User intention:
#   Lets Andrew run `python -m holographic_input train --config ...` without
#   installing the console script, useful during development before pip install.

from __future__ import annotations

from holographic_input.cli import app

if __name__ == "__main__":
    app()

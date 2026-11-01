"""Atomic replacement resilient to brief Windows reader or sync locks."""
import os
import time


def replace(source, destination):
    for attempt in range(9):
        try:
            return os.replace(source, destination)
        except PermissionError:
            if attempt == 8:
                raise
            time.sleep(min(0.02 * 2**attempt, 0.5))

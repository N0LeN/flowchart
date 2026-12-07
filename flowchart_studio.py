#!/usr/bin/env python3
"""Compatibility entry point for the original Tk application and command line."""
import sys
from flowchart_studio2 import legacy

if __name__ == "__main__":
    sys.exit(legacy.main())
else:
    # Preserve the complete import API, including private helpers and mutable
    # globals, while keeping one owner for parsing, layout and the Tk GUI.
    sys.modules[__name__] = legacy

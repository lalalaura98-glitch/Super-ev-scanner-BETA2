#!/usr/bin/env python3
"""Convenience entry point: `python main.py ev --mock` etc."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))
from super_ev.cli import main

if __name__ == "__main__":
    sys.exit(main())

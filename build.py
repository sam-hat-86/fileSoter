#!/usr/bin/env python3
"""
DataSorter Commercial Build & Release Manager Entrypoint
Publisher: sam-hat-86

Usage:
  - Interactive Menu : python build.py
  - Show Version     : python build.py --show-version
  - Quality Check    : python build.py --check-only
  - Release Build    : python build.py --profile release
  - Bump & Release   : python build.py --bump patch --profile release
"""
import sys
from builder.build import main

if __name__ == "__main__":
    sys.exit(main())

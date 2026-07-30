# -*- coding: utf-8 -*-
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(ROOT, "Scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from external_merge_tools import main


if __name__ == "__main__":
    main()

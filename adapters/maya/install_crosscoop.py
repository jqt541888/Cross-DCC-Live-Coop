"""Run this file from Maya's Script Editor or drag it into Maya."""

import os
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
os.environ["CROSSCOOP_ROOT"] = str(root)
adapter = str(Path(__file__).resolve().parent)
if adapter not in sys.path:
    sys.path.insert(0, adapter)

import crosscoop_maya

crosscoop_maya.install()

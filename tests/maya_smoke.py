import os
import sys
from pathlib import Path

import maya.standalone

maya.standalone.initialize(name="python")

root = Path(__file__).resolve().parents[1]
os.environ["CROSSCOOP_ROOT"] = str(root)
sys.path.insert(0, str(root / "adapters/maya"))

import maya.cmds as cmds
import crosscoop_maya

node = cmds.polyCube(name="CrossCoopCube")[0]
cmds.xform(node, worldSpace=True, translation=(100.0, 200.0, 300.0))
entity = crosscoop_maya._serialize(node)
assert entity["entity_id"]
assert entity["transform"]["translation"] == [1.0, 2.0, 3.0]
assert len(entity["mesh"]["triangles"]) == 36
crosscoop_maya._apply_entity(entity)

print("MAYA_ADAPTER_SMOKE_OK version=%s entity=%s" % (
    cmds.about(version=True),
    entity["entity_id"],
))
maya.standalone.uninitialize()

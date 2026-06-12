import os
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
os.environ["CROSSCOOP_ROOT"] = str(root)
sys.path.insert(0, str(root / "adapters/3dsmax"))

import pymxs
import crosscoop_3dsmax

rt = pymxs.runtime
node = rt.Box(name="CrossCoopBox")
node.position = rt.Point3(100.0, 200.0, 300.0)
entity = crosscoop_3dsmax._serialize(node)
assert entity["entity_id"]
assert entity["transform"]["translation"] == [1.0, 3.0, -2.0]
crosscoop_3dsmax._apply_entity(entity)
print("MAX_ADAPTER_SMOKE_OK entity=%s" % entity["entity_id"])

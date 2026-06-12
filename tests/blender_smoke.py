import importlib.util
import sys
from pathlib import Path

import bpy


root = Path(__file__).resolve().parents[1]
path = root / "adapters/blender/crosscoop_blender/__init__.py"
spec = importlib.util.spec_from_file_location("crosscoop_blender_smoke", path)
addon = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = addon
spec.loader.exec_module(addon)
addon.register()

bpy.ops.mesh.primitive_cube_add(location=(1.0, 2.0, 3.0))
cube = bpy.context.object
entity = addon._serialize_object(cube, include_mesh=True)
assert entity["entity_id"]
assert entity["mesh"]["triangles"]
native = addon._native_matrix(entity["transform"])
assert (native.translation - cube.matrix_world.translation).length < 1e-6

addon.unregister()
print("BLENDER_ADAPTER_SMOKE_OK version=%s mesh_triangles=%d" % (
    bpy.app.version_string,
    len(entity["mesh"]["triangles"]) // 3,
))

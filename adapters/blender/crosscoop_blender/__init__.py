bl_info = {
    "name": "Cross-DCC Live Coop",
    "author": "Cross-DCC Live Coop Contributors",
    "version": (0, 1, 0),
    "blender": (3, 6, 0),
    "location": "3D View > Sidebar > Cross Coop",
    "category": "System",
}

import hashlib
import json
import os
import sys
import time
import uuid
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector


def _load_shared_runtime():
    candidates = []
    configured = os.environ.get("CROSSCOOP_ROOT")
    if configured:
        candidates.append(Path(configured))
    here = Path(__file__).resolve()
    candidates.extend(here.parents)
    for candidate in candidates:
        if (candidate / "crosscoop" / "client.py").is_file():
            value = str(candidate)
            if value not in sys.path:
                sys.path.insert(0, value)
            from crosscoop.client import CoopClient
            return CoopClient
    raise ImportError(
        "Cross-DCC shared runtime was not found. Set CROSSCOOP_ROOT or install "
        "the packaged Blender adapter."
    )


CoopClient = _load_shared_runtime()
_client = None
_applying_remote = False
_known_hashes = {}
_known_entity_ids = set()
_last_scan = 0.0
_BASIS = Matrix(((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)))


def _entity_id(obj):
    value = obj.get("crosscoop_id")
    if not value:
        value = str(uuid.uuid4())
        obj["crosscoop_id"] = value
    return str(value)


def _canonical_transform(obj):
    location, rotation, scale = obj.matrix_world.decompose()
    canonical_location = _BASIS @ location
    canonical_rotation = (
        _BASIS @ rotation.to_matrix() @ _BASIS.inverted()
    ).to_quaternion()
    return {
        "translation": list(canonical_location),
        "rotation": [
            canonical_rotation.x,
            canonical_rotation.y,
            canonical_rotation.z,
            canonical_rotation.w,
        ],
        "scale": list(scale),
    }


def _native_matrix(transform):
    location = _BASIS.inverted() @ Vector(transform["translation"])
    value = transform["rotation"]
    canonical_rotation = Quaternion((value[3], value[0], value[1], value[2]))
    native_rotation = (
        _BASIS.inverted() @ canonical_rotation.to_matrix() @ _BASIS
    ).to_quaternion()
    scale = Vector(transform["scale"])
    return (
        Matrix.Translation(location)
        @ native_rotation.to_matrix().to_4x4()
        @ Matrix.Diagonal((*scale, 1.0))
    )


def _mesh_snapshot(obj):
    if obj.type != "MESH" or len(obj.data.vertices) > 250000:
        return None
    vertices = []
    for vertex in obj.data.vertices:
        point = _BASIS @ vertex.co
        vertices.extend((point.x, point.y, point.z))
    triangles = []
    obj.data.calc_loop_triangles()
    for triangle in obj.data.loop_triangles:
        triangles.extend(triangle.vertices)
    return {"vertices": vertices, "triangles": triangles}


def _serialize_object(obj, include_mesh=False):
    parent_id = _entity_id(obj.parent) if obj.parent else None
    entity = {
        "entity_id": _entity_id(obj),
        "name": obj.name,
        "entity_type": obj.type.lower(),
        "parent_id": parent_id,
        "transform": _canonical_transform(obj),
        "visible": not obj.hide_viewport,
        "properties": {"source_host": "blender"},
    }
    if include_mesh:
        entity["mesh"] = _mesh_snapshot(obj)
    return entity


def _object_hash(obj):
    value = {
        "name": obj.name,
        "parent": _entity_id(obj.parent) if obj.parent else "",
        "transform": _canonical_transform(obj),
        "visible": not obj.hide_viewport,
        "mesh_revision": (
            (len(obj.data.vertices), len(obj.data.edges), len(obj.data.polygons))
            if obj.type == "MESH"
            else None
        ),
    }
    return hashlib.sha1(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _find_object(entity_id):
    for obj in bpy.data.objects:
        if str(obj.get("crosscoop_id") or "") == entity_id:
            return obj
    return None


def _apply_mesh(obj, mesh):
    vertices = mesh.get("vertices") or []
    triangles = mesh.get("triangles") or []
    if len(vertices) % 3 or len(triangles) % 3:
        return
    native_vertices = []
    for index in range(0, len(vertices), 3):
        native_vertices.append(
            tuple(_BASIS.inverted() @ Vector(vertices[index:index + 3]))
        )
    faces = [
        tuple(triangles[index:index + 3])
        for index in range(0, len(triangles), 3)
    ]
    mesh_data = obj.data if obj.type == "MESH" else bpy.data.meshes.new(obj.name)
    mesh_data.clear_geometry()
    mesh_data.from_pydata(native_vertices, [], faces)
    mesh_data.update()
    if obj.type != "MESH":
        obj.data = mesh_data


def _apply_entity(entity):
    global _applying_remote
    entity_id = str(entity["entity_id"])
    obj = _find_object(entity_id)
    _applying_remote = True
    try:
        if obj is None:
            mesh = entity.get("mesh")
            if mesh:
                data = bpy.data.meshes.new(entity.get("name") or "Remote Mesh")
                obj = bpy.data.objects.new(entity.get("name") or "Remote Mesh", data)
                bpy.context.scene.collection.objects.link(obj)
                _apply_mesh(obj, mesh)
            else:
                obj = bpy.data.objects.new(entity.get("name") or "Remote Object", None)
                bpy.context.scene.collection.objects.link(obj)
                obj.empty_display_type = "CUBE"
            obj["crosscoop_id"] = entity_id
        obj.name = entity.get("name") or obj.name
        obj.matrix_world = _native_matrix(entity["transform"])
        obj.hide_viewport = not bool(entity.get("visible", True))
        mesh = entity.get("mesh")
        if mesh and obj.type == "MESH":
            _apply_mesh(obj, mesh)
        parent_id = entity.get("parent_id")
        obj.parent = _find_object(str(parent_id)) if parent_id else None
        _known_hashes[entity_id] = _object_hash(obj)
    finally:
        _applying_remote = False


def _process_incoming():
    global _applying_remote
    if not _client:
        return
    while not _client.incoming.empty():
        message = _client.incoming.get_nowait()
        kind = message.get("kind")
        data = message.get("data") or {}
        if kind == "welcome":
            settings = bpy.context.scene.crosscoop_settings
            settings.room_id = str(data.get("room_id") or "")
            settings.room_token = str(data.get("token") or "")
        elif kind == "snapshot":
            for entity in data.get("entities") or []:
                _apply_entity(entity)
        elif kind == "entity_upsert":
            entity = data.get("entity") or data
            if entity.get("owner_id") != _client.peer_id:
                _apply_entity(entity)
        elif kind == "entity_delete":
            obj = _find_object(str(data.get("entity_id") or ""))
            if obj:
                _applying_remote = True
                try:
                    bpy.data.objects.remove(obj, do_unlink=True)
                finally:
                    _applying_remote = False


def _scan_scene():
    global _known_entity_ids
    if not _client or not _client.running or _applying_remote:
        return
    current = set()
    for obj in bpy.context.scene.objects:
        entity_id = _entity_id(obj)
        current.add(entity_id)
        digest = _object_hash(obj)
        if _known_hashes.get(entity_id) != digest:
            include_mesh = entity_id not in _known_hashes or obj.is_updated_data
            _client.upsert_entity(_serialize_object(obj, include_mesh))
            _known_hashes[entity_id] = digest
    for deleted in _known_entity_ids - current:
        _client.delete_entity(deleted)
        _known_hashes.pop(deleted, None)
    _known_entity_ids = current


def _timer():
    global _last_scan
    _process_incoming()
    now = time.monotonic()
    if now - _last_scan >= 0.15:
        _scan_scene()
        _last_scan = now
    return 0.05


class CrossCoopSettings(bpy.types.PropertyGroup):
    server_host: bpy.props.StringProperty(name="Server", default="127.0.0.1")
    server_port: bpy.props.IntProperty(name="Port", default=8765, min=1, max=65535)
    player_name: bpy.props.StringProperty(name="Name", default="Blender User")
    room_id: bpy.props.StringProperty(name="Room")
    room_token: bpy.props.StringProperty(name="Token", subtype="PASSWORD")


class CROSSCOOP_OT_connect(bpy.types.Operator):
    bl_idname = "crosscoop.connect"
    bl_label = "Create / Join"

    create_room: bpy.props.BoolProperty(default=False)

    def execute(self, context):
        global _client
        settings = context.scene.crosscoop_settings
        try:
            if _client:
                _client.close()
            _client = CoopClient()
            _client.connect(
                settings.server_host,
                settings.server_port,
                settings.player_name,
                "blender-%d.%d" % bpy.app.version[:2],
                settings.room_id,
                settings.room_token,
                self.create_room,
            )
        except Exception as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        return {"FINISHED"}


class CROSSCOOP_OT_disconnect(bpy.types.Operator):
    bl_idname = "crosscoop.disconnect"
    bl_label = "Disconnect"

    def execute(self, context):
        global _client
        if _client:
            _client.close()
            _client = None
        return {"FINISHED"}


class CROSSCOOP_PT_panel(bpy.types.Panel):
    bl_label = "Cross-DCC Live Coop"
    bl_idname = "CROSSCOOP_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Cross Coop"

    def draw(self, context):
        settings = context.scene.crosscoop_settings
        layout = self.layout
        layout.prop(settings, "server_host")
        layout.prop(settings, "server_port")
        layout.prop(settings, "player_name")
        layout.prop(settings, "room_id")
        layout.prop(settings, "room_token")
        row = layout.row(align=True)
        operator = row.operator("crosscoop.connect", text="Create Room")
        operator.create_room = True
        operator = row.operator("crosscoop.connect", text="Join")
        operator.create_room = False
        layout.operator("crosscoop.disconnect")
        if _client and _client.running:
            layout.label(text="Connected: " + (_client.room_id or "joining..."))
            if _client.invite:
                layout.prop(settings, "room_id", text="Share Room")
                layout.prop(settings, "room_token", text="Share Token")


CLASSES = (
    CrossCoopSettings,
    CROSSCOOP_OT_connect,
    CROSSCOOP_OT_disconnect,
    CROSSCOOP_PT_panel,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.crosscoop_settings = bpy.props.PointerProperty(
        type=CrossCoopSettings
    )
    if not bpy.app.timers.is_registered(_timer):
        bpy.app.timers.register(_timer, persistent=True)


def unregister():
    global _client
    if _client:
        _client.close()
        _client = None
    if bpy.app.timers.is_registered(_timer):
        bpy.app.timers.unregister(_timer)
    if hasattr(bpy.types.Scene, "crosscoop_settings"):
        del bpy.types.Scene.crosscoop_settings
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)

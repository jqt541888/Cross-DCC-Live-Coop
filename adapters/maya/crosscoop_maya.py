"""Maya 2023-2026 adapter. Execute install() from Maya's Script Editor."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid
from pathlib import Path

import maya.cmds as cmds
import maya.api.OpenMaya as om


def _load_runtime():
    configured = os.environ.get("CROSSCOOP_ROOT")
    candidates = [Path(configured)] if configured else []
    candidates.extend(Path(__file__).resolve().parents)
    for candidate in candidates:
        if (candidate / "crosscoop" / "client.py").is_file():
            sys.path.insert(0, str(candidate))
            from crosscoop.client import CoopClient
            return CoopClient
    raise ImportError("Set CROSSCOOP_ROOT to the Cross-DCC Live Coop project")


CoopClient = _load_runtime()
_client = None
_timer = None
_known = {}
_applying = False
_controls = {}


def _linear_to_meters():
    return {
        "mm": 0.001,
        "cm": 0.01,
        "m": 1.0,
        "km": 1000.0,
        "in": 0.0254,
        "ft": 0.3048,
        "yd": 0.9144,
        "mi": 1609.344,
    }.get(cmds.currentUnit(query=True, linear=True), 0.01)


def _entity_id(node):
    if not cmds.attributeQuery("crosscoopId", node=node, exists=True):
        cmds.addAttr(node, longName="crosscoopId", dataType="string")
    value = cmds.getAttr(node + ".crosscoopId")
    if not value:
        value = str(uuid.uuid4())
        cmds.setAttr(node + ".crosscoopId", value, type="string")
    return value


def _find_node(entity_id):
    for node in cmds.ls(type="transform", long=True) or []:
        if cmds.attributeQuery("crosscoopId", node=node, exists=True):
            if cmds.getAttr(node + ".crosscoopId") == entity_id:
                return node
    return None


def _mesh_snapshot(node):
    shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
    mesh_shape = next((shape for shape in shapes if cmds.nodeType(shape) == "mesh"), None)
    if not mesh_shape:
        return None
    selection = om.MSelectionList()
    selection.add(mesh_shape)
    mesh = om.MFnMesh(selection.getDagPath(0))
    factor = _linear_to_meters()
    vertices = []
    for point in mesh.getPoints(om.MSpace.kObject):
        vertices.extend((point.x * factor, point.y * factor, point.z * factor))
    _counts, triangle_vertices = mesh.getTriangles()
    return {
        "vertices": vertices,
        "triangles": [int(value) for value in triangle_vertices],
    }


def _serialize(node):
    factor = _linear_to_meters()
    matrix = om.MMatrix(cmds.xform(node, query=True, worldSpace=True, matrix=True))
    transform = om.MTransformationMatrix(matrix)
    translation = transform.translation(om.MSpace.kWorld)
    rotation = transform.rotation(asQuaternion=True)
    scale = transform.scale(om.MSpace.kWorld)
    parent = (cmds.listRelatives(node, parent=True, fullPath=True) or [None])[0]
    shape = (cmds.listRelatives(node, shapes=True, fullPath=True) or [None])[0]
    entity_type = cmds.nodeType(shape) if shape else "empty"
    result = {
        "entity_id": _entity_id(node),
        "name": node.rsplit("|", 1)[-1],
        "entity_type": entity_type,
        "parent_id": _entity_id(parent) if parent else None,
        "transform": {
            "translation": [
                translation.x * factor,
                translation.y * factor,
                translation.z * factor,
            ],
            "rotation": [rotation.x, rotation.y, rotation.z, rotation.w],
            "scale": list(scale),
        },
        "visible": bool(cmds.getAttr(node + ".visibility")),
        "properties": {"source_host": "maya"},
    }
    mesh = _mesh_snapshot(node)
    if mesh:
        result["mesh"] = mesh
    return result


def _digest(entity):
    return hashlib.sha1(
        json.dumps(entity, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _apply_entity(entity):
    global _applying
    node = _find_node(str(entity["entity_id"]))
    _applying = True
    try:
        if not node:
            node = cmds.createNode("transform", name=entity.get("name") or "Remote")
            cmds.addAttr(node, longName="crosscoopId", dataType="string")
            cmds.setAttr(
                node + ".crosscoopId",
                str(entity["entity_id"]),
                type="string",
            )
        incoming_mesh = entity.get("mesh")
        shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
        if incoming_mesh and not any(cmds.nodeType(shape) == "mesh" for shape in shapes):
            values = incoming_mesh.get("vertices") or []
            triangles = incoming_mesh.get("triangles") or []
            if len(values) % 3 == 0 and len(triangles) % 3 == 0:
                factor = _linear_to_meters()
                points = [
                    om.MPoint(
                        values[index] / factor,
                        values[index + 1] / factor,
                        values[index + 2] / factor,
                    )
                    for index in range(0, len(values), 3)
                ]
                selection = om.MSelectionList()
                selection.add(node)
                parent_object = selection.getDependNode(0)
                om.MFnMesh().create(
                    points,
                    [3] * (len(triangles) // 3),
                    [int(value) for value in triangles],
                    parent=parent_object,
                )
        transform = entity["transform"]
        factor = _linear_to_meters()
        translation = [value / factor for value in transform["translation"]]
        quaternion = transform["rotation"]
        rotation = om.MQuaternion(
            quaternion[0],
            quaternion[1],
            quaternion[2],
            quaternion[3],
        )
        matrix = om.MTransformationMatrix()
        matrix.setTranslation(om.MVector(translation), om.MSpace.kWorld)
        matrix.setRotation(rotation)
        matrix.setScale(transform["scale"], om.MSpace.kWorld)
        cmds.xform(node, worldSpace=True, matrix=list(matrix.asMatrix()))
        cmds.setAttr(node + ".visibility", bool(entity.get("visible", True)))
        parent_id = entity.get("parent_id")
        parent = _find_node(str(parent_id)) if parent_id else None
        if parent:
            cmds.parent(node, parent)
        _known[str(entity["entity_id"])] = _digest(_serialize(node))
    finally:
        _applying = False


def _tick():
    if not _client:
        return
    while not _client.incoming.empty():
        message = _client.incoming.get_nowait()
        kind = message.get("kind")
        data = message.get("data") or {}
        if kind == "welcome":
            if _controls:
                cmds.textFieldGrp(
                    _controls["room"],
                    edit=True,
                    text=str(data.get("room_id") or ""),
                )
                cmds.textFieldGrp(
                    _controls["token"],
                    edit=True,
                    text=str(data.get("token") or ""),
                )
        elif kind == "snapshot":
            for entity in data.get("entities") or []:
                _apply_entity(entity)
        elif kind == "entity_upsert":
            entity = data.get("entity") or data
            if entity.get("owner_id") != _client.peer_id:
                _apply_entity(entity)
        elif kind == "entity_delete":
            node = _find_node(str(data.get("entity_id") or ""))
            if node:
                cmds.delete(node)
    if _client.running and not _applying:
        current = set()
        for node in cmds.ls(type="transform", long=True) or []:
            if node.startswith("|UI") or node.startswith("|shared"):
                continue
            entity = _serialize(node)
            entity_id = entity["entity_id"]
            current.add(entity_id)
            digest = _digest(entity)
            if _known.get(entity_id) != digest:
                _client.upsert_entity(entity)
                _known[entity_id] = digest
        for deleted in set(_known) - current:
            _client.delete_entity(deleted)
            _known.pop(deleted, None)


def connect(host, port, name, room_id="", token="", create_room=False):
    global _client
    disconnect()
    _client = CoopClient()
    _client.connect(
        host,
        int(port),
        name,
        "maya-" + cmds.about(version=True),
        room_id,
        token,
        create_room,
    )


def disconnect():
    global _client
    if _client:
        _client.close()
        _client = None


def show_window():
    global _controls
    window = "crossCoopWindow"
    if cmds.window(window, exists=True):
        cmds.deleteUI(window)
    cmds.window(window, title="Cross-DCC Live Coop", widthHeight=(360, 250))
    cmds.columnLayout(adjustableColumn=True, rowSpacing=5)
    host = cmds.textFieldGrp(label="Server", text="127.0.0.1")
    port = cmds.intFieldGrp(label="Port", value1=8765)
    name = cmds.textFieldGrp(label="Name", text="Maya User")
    room = cmds.textFieldGrp(label="Room", text="")
    token = cmds.textFieldGrp(label="Token", text="")
    _controls = {"room": room, "token": token}

    def values():
        return (
            cmds.textFieldGrp(host, query=True, text=True),
            cmds.intFieldGrp(port, query=True, value1=True),
            cmds.textFieldGrp(name, query=True, text=True),
            cmds.textFieldGrp(room, query=True, text=True),
            cmds.textFieldGrp(token, query=True, text=True),
        )

    cmds.button(
        label="Create Room",
        command=lambda *_: connect(*values(), create_room=True),
    )
    cmds.button(label="Join Room", command=lambda *_: connect(*values()))
    cmds.button(label="Disconnect", command=lambda *_: disconnect())
    cmds.showWindow(window)


def install():
    global _timer
    try:
        from PySide6.QtCore import QTimer
    except ImportError:
        from PySide2.QtCore import QTimer
    if _timer is None:
        _timer = QTimer()
        _timer.timeout.connect(_tick)
        _timer.start(150)
    show_window()


def uninstall():
    global _timer
    disconnect()
    if _timer:
        _timer.stop()
        _timer = None

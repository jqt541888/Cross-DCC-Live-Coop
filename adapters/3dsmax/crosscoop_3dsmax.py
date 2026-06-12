"""3ds Max 2023-2026 adapter using pymxs and a Qt polling timer."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid
from pathlib import Path

import pymxs

rt = pymxs.runtime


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
_window = None
_fields = {}


def _entity_id(node):
    value = rt.getUserProp(node, "crosscoop_id")
    if not value:
        value = str(uuid.uuid4())
        rt.setUserProp(node, "crosscoop_id", value)
    return str(value)


def _find_node(entity_id):
    for node in list(rt.objects):
        if str(rt.getUserProp(node, "crosscoop_id") or "") == entity_id:
            return node
    return None


def _serialize(node):
    position = node.position
    rotation = node.rotation
    scale = node.scale
    parent = node.parent
    return {
        "entity_id": _entity_id(node),
        "name": str(node.name),
        "entity_type": str(rt.classOf(node)),
        "parent_id": _entity_id(parent) if parent else None,
        "transform": {
            "translation": [
                float(position.x) / 100.0,
                float(position.z) / 100.0,
                -float(position.y) / 100.0,
            ],
            "rotation": [
                float(rotation.x),
                float(rotation.z),
                -float(rotation.y),
                float(rotation.w),
            ],
            "scale": [float(scale.x), float(scale.z), float(scale.y)],
        },
        "visible": not bool(node.isHidden),
        "properties": {"source_host": "3dsmax"},
    }


def _digest(entity):
    return hashlib.sha1(
        json.dumps(entity, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _apply_entity(entity):
    global _applying
    entity_id = str(entity["entity_id"])
    node = _find_node(entity_id)
    _applying = True
    try:
        if node is None:
            node = rt.Point(name=entity.get("name") or "Remote")
            rt.setUserProp(node, "crosscoop_id", entity_id)
        transform = entity["transform"]
        position = transform["translation"]
        rotation = transform["rotation"]
        scale = transform["scale"]
        node.position = rt.Point3(
            position[0] * 100.0,
            -position[2] * 100.0,
            position[1] * 100.0,
        )
        node.rotation = rt.Quat(
            rotation[0],
            -rotation[2],
            rotation[1],
            rotation[3],
        )
        node.scale = rt.Point3(scale[0], scale[2], scale[1])
        node.isHidden = not bool(entity.get("visible", True))
        parent_id = entity.get("parent_id")
        node.parent = _find_node(str(parent_id)) if parent_id else None
        _known[entity_id] = _digest(_serialize(node))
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
            if _fields:
                _fields["room"].setText(str(data.get("room_id") or ""))
                _fields["token"].setText(str(data.get("token") or ""))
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
                rt.delete(node)
    if _client.running and not _applying:
        current = set()
        for node in list(rt.objects):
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
        "3dsmax-" + str(rt.maxVersion()[7]),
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
    global _window, _fields
    try:
        from PySide6 import QtWidgets
    except ImportError:
        from PySide2 import QtWidgets

    if _window:
        _window.close()
    _window = QtWidgets.QWidget()
    _window.setWindowTitle("Cross-DCC Live Coop")
    layout = QtWidgets.QFormLayout(_window)
    host = QtWidgets.QLineEdit("127.0.0.1")
    port = QtWidgets.QSpinBox()
    port.setRange(1, 65535)
    port.setValue(8765)
    name = QtWidgets.QLineEdit("3ds Max User")
    room = QtWidgets.QLineEdit()
    token = QtWidgets.QLineEdit()
    _fields = {"room": room, "token": token}
    layout.addRow("Server", host)
    layout.addRow("Port", port)
    layout.addRow("Name", name)
    layout.addRow("Room", room)
    layout.addRow("Token", token)

    def values():
        return host.text(), port.value(), name.text(), room.text(), token.text()

    create = QtWidgets.QPushButton("Create Room")
    create.clicked.connect(lambda: connect(*values(), create_room=True))
    join = QtWidgets.QPushButton("Join Room")
    join.clicked.connect(lambda: connect(*values()))
    leave = QtWidgets.QPushButton("Disconnect")
    leave.clicked.connect(disconnect)
    layout.addRow(create, join)
    layout.addRow(leave)
    _window.resize(380, 260)
    _window.show()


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

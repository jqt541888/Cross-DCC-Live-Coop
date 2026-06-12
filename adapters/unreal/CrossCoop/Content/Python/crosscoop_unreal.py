"""Unreal Engine 5 editor adapter using the Python Editor Script Plugin."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import uuid
from pathlib import Path

import unreal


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
_tick_handle = None
_last_scan = 0.0
_known = {}
_applying = False
_TAG_PREFIX = "CrossCoopId:"


def _actor_subsystem():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def _entity_id(actor):
    tags = [str(tag) for tag in actor.tags]
    for tag in tags:
        if tag.startswith(_TAG_PREFIX):
            return tag[len(_TAG_PREFIX):]
    value = str(uuid.uuid4())
    actor.tags = list(actor.tags) + [unreal.Name(_TAG_PREFIX + value)]
    return value


def _find_actor(entity_id):
    for actor in _actor_subsystem().get_all_level_actors():
        if _entity_id(actor) == entity_id:
            return actor
    return None


def _serialize(actor):
    transform = actor.get_actor_transform()
    location = transform.translation
    rotation = transform.rotation
    scale = transform.scale3d
    parent = actor.get_attach_parent_actor()
    return {
        "entity_id": _entity_id(actor),
        "name": actor.get_actor_label(),
        "entity_type": actor.get_class().get_name(),
        "parent_id": _entity_id(parent) if parent else None,
        "transform": {
            "translation": [
                float(location.x) / 100.0,
                float(location.z) / 100.0,
                -float(location.y) / 100.0,
            ],
            "rotation": [
                float(rotation.x),
                float(rotation.z),
                -float(rotation.y),
                float(rotation.w),
            ],
            "scale": [float(scale.x), float(scale.z), float(scale.y)],
        },
        "visible": not actor.is_hidden_ed(),
        "properties": {"source_host": "unreal"},
    }


def _digest(entity):
    return hashlib.sha1(
        json.dumps(entity, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _apply_entity(entity):
    global _applying
    entity_id = str(entity["entity_id"])
    actor = _find_actor(entity_id)
    _applying = True
    try:
        transform = entity["transform"]
        point = transform["translation"]
        value = transform["rotation"]
        scale = transform["scale"]
        location = unreal.Vector(point[0] * 100.0, -point[2] * 100.0, point[1] * 100.0)
        rotation = unreal.Quat(value[0], -value[2], value[1], value[3])
        native = unreal.Transform(
            location=location,
            rotation=rotation,
            scale=[scale[0], scale[2], scale[1]],
        )
        if actor is None:
            actor = _actor_subsystem().spawn_actor_from_class(
                unreal.StaticMeshActor,
                location,
                rotation.rotator(),
            )
            actor.tags = list(actor.tags) + [unreal.Name(_TAG_PREFIX + entity_id)]
        actor.set_actor_label(entity.get("name") or "Remote")
        actor.set_actor_transform(native, False, True)
        actor.set_is_temporarily_hidden_in_editor(not bool(entity.get("visible", True)))
        parent_id = entity.get("parent_id")
        parent = _find_actor(str(parent_id)) if parent_id else None
        if parent:
            actor.attach_to_actor(
                parent,
                "",
                unreal.AttachmentRule.KEEP_WORLD,
                unreal.AttachmentRule.KEEP_WORLD,
                unreal.AttachmentRule.KEEP_WORLD,
                False,
            )
        _known[entity_id] = _digest(_serialize(actor))
    finally:
        _applying = False


def _process_incoming():
    if not _client:
        return
    while not _client.incoming.empty():
        message = _client.incoming.get_nowait()
        kind = message.get("kind")
        data = message.get("data") or {}
        if kind == "snapshot":
            for entity in data.get("entities") or []:
                _apply_entity(entity)
        elif kind == "entity_upsert":
            entity = data.get("entity") or data
            if entity.get("owner_id") != _client.peer_id:
                _apply_entity(entity)
        elif kind == "entity_delete":
            actor = _find_actor(str(data.get("entity_id") or ""))
            if actor:
                _actor_subsystem().destroy_actor(actor)


def _scan():
    if not _client or not _client.running or _applying:
        return
    current = set()
    for actor in _actor_subsystem().get_all_level_actors():
        entity = _serialize(actor)
        entity_id = entity["entity_id"]
        current.add(entity_id)
        digest = _digest(entity)
        if _known.get(entity_id) != digest:
            _client.upsert_entity(entity)
            _known[entity_id] = digest
    for deleted in set(_known) - current:
        _client.delete_entity(deleted)
        _known.pop(deleted, None)


def _tick(_delta_seconds):
    global _last_scan
    _process_incoming()
    now = time.monotonic()
    if now - _last_scan >= 0.15:
        _scan()
        _last_scan = now


def connect(
    host="127.0.0.1",
    port=8765,
    name="Unreal User",
    room_id="",
    token="",
    create_room=False,
):
    global _client
    disconnect()
    _client = CoopClient()
    _client.connect(
        host,
        int(port),
        name,
        "unreal-" + unreal.SystemLibrary.get_engine_version(),
        room_id,
        token,
        create_room,
    )
    unreal.log("Cross Coop connecting to %s:%s" % (host, port))


def disconnect():
    global _client
    if _client:
        _client.close()
        _client = None


def invite():
    return _client.invite if _client else ""


def install():
    global _tick_handle
    if _tick_handle is None:
        _tick_handle = unreal.register_slate_post_tick_callback(_tick)
    unreal.log(
        "Cross-DCC Live Coop loaded. Use crosscoop_unreal.connect(...) "
        "from the Python console."
    )


def uninstall():
    global _tick_handle
    disconnect()
    if _tick_handle is not None:
        unreal.unregister_slate_post_tick_callback(_tick_handle)
        _tick_handle = None

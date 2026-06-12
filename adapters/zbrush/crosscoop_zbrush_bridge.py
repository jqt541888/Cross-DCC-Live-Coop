"""ZBrush bridge: convert exported OBJ files to and from Cross Coop entities."""

from __future__ import annotations

import argparse
import json
import os
import queue
import sys
import time
import uuid
from pathlib import Path


def load_runtime(root):
    root = Path(root).resolve()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from crosscoop.client import CoopClient
    return CoopClient


def read_obj(path):
    vertices = []
    triangles = []
    for raw in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = raw.strip().split()
        if not parts:
            continue
        if parts[0] == "v" and len(parts) >= 4:
            x, y, z = map(float, parts[1:4])
            vertices.extend((x / 100.0, z / 100.0, -y / 100.0))
        elif parts[0] == "f" and len(parts) >= 4:
            indices = [int(value.split("/")[0]) - 1 for value in parts[1:]]
            for index in range(1, len(indices) - 1):
                triangles.extend((indices[0], indices[index], indices[index + 1]))
    return {"vertices": vertices, "triangles": triangles}


def write_obj(path, mesh):
    vertices = mesh.get("vertices") or []
    triangles = mesh.get("triangles") or []
    lines = ["# Cross-DCC Live Coop"]
    for index in range(0, len(vertices), 3):
        x, y, z = vertices[index:index + 3]
        lines.append("v %.9g %.9g %.9g" % (x * 100.0, -z * 100.0, y * 100.0))
    for index in range(0, len(triangles), 3):
        a, b, c = triangles[index:index + 3]
        lines.append("f %d %d %d" % (a + 1, b + 1, c + 1))
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def wait_for(client, kinds, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            message = client.incoming.get(timeout=0.1)
        except queue.Empty:
            continue
        if message.get("kind") in kinds:
            return message
        if message.get("kind") == "error":
            raise RuntimeError(message.get("data", {}).get("message", "server error"))
    raise TimeoutError("Cross Coop server did not respond")


def connect(args, CoopClient):
    client = CoopClient(peer_id=args.peer_id)
    client.connect(
        args.host,
        args.port,
        args.name,
        "zbrush-bridge",
        args.room,
        args.token,
        args.create_room,
    )
    welcome = wait_for(client, {"welcome"})
    return client, welcome


def push(args, CoopClient):
    client, welcome = connect(args, CoopClient)
    wait_for(client, {"snapshot"})
    entity_id = args.entity_id or str(uuid.uuid5(uuid.NAMESPACE_URL, str(Path(args.obj).resolve())))
    client.upsert_entity({
        "entity_id": entity_id,
        "name": Path(args.obj).stem,
        "entity_type": "mesh",
        "transform": {
            "translation": [0, 0, 0],
            "rotation": [0, 0, 0, 1],
            "scale": [1, 1, 1],
        },
        "mesh": read_obj(args.obj),
        "properties": {"source_host": "zbrush"},
    })
    wait_for(client, {"entity_upsert"})
    print(json.dumps(welcome["data"], ensure_ascii=False))
    client.close()


def pull(args, CoopClient):
    client, _welcome = connect(args, CoopClient)
    snapshot = wait_for(client, {"snapshot"})
    entities = snapshot.get("data", {}).get("entities") or []
    entity = next(
        (
            item for item in entities
            if item.get("entity_id") == args.entity_id and item.get("mesh")
        ),
        None,
    )
    if entity is None:
        entity = next((item for item in reversed(entities) if item.get("mesh")), None)
    if not entity:
        raise RuntimeError("room contains no portable mesh")
    write_obj(args.obj, entity["mesh"])
    print(entity["entity_id"])
    client.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("push", "pull"))
    parser.add_argument("--root", required=True)
    parser.add_argument("--obj", required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--name", default="ZBrush User")
    parser.add_argument("--room", default="")
    parser.add_argument("--token", default="")
    parser.add_argument("--entity-id", default="")
    parser.add_argument("--peer-id", default=str(uuid.uuid4()))
    parser.add_argument("--create-room", action="store_true")
    args = parser.parse_args()
    CoopClient = load_runtime(args.root)
    if args.action == "push":
        push(args, CoopClient)
    else:
        pull(args, CoopClient)


if __name__ == "__main__":
    main()

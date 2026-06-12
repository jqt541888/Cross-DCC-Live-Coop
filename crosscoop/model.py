"""Canonical scene entities and room state."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


def _vec(values: List[float], length: int, name: str) -> List[float]:
    if not isinstance(values, list) or len(values) != length:
        raise ValueError("%s must contain %d numbers" % (name, length))
    return [float(value) for value in values]


@dataclass
class Transform:
    translation: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    rotation: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0, 1.0])
    scale: List[float] = field(default_factory=lambda: [1.0, 1.0, 1.0])

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Transform":
        return cls(
            translation=_vec(data.get("translation", [0, 0, 0]), 3, "translation"),
            rotation=_vec(data.get("rotation", [0, 0, 0, 1]), 4, "rotation"),
            scale=_vec(data.get("scale", [1, 1, 1]), 3, "scale"),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "translation": self.translation,
            "rotation": self.rotation,
            "scale": self.scale,
        }


@dataclass
class Entity:
    entity_id: str
    name: str
    entity_type: str = "empty"
    parent_id: Optional[str] = None
    transform: Transform = field(default_factory=Transform)
    revision: int = 0
    owner_id: str = ""
    visible: bool = True
    mesh: Optional[Dict[str, Any]] = None
    properties: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Entity":
        entity_id = str(data.get("entity_id") or "")
        if not entity_id:
            raise ValueError("entity_id is required")
        return cls(
            entity_id=entity_id,
            name=str(data.get("name") or entity_id),
            entity_type=str(data.get("entity_type") or "empty"),
            parent_id=str(data["parent_id"]) if data.get("parent_id") else None,
            transform=Transform.from_dict(data.get("transform") or {}),
            revision=max(0, int(data.get("revision", 0))),
            owner_id=str(data.get("owner_id") or ""),
            visible=bool(data.get("visible", True)),
            mesh=data.get("mesh") if isinstance(data.get("mesh"), dict) else None,
            properties=(
                dict(data.get("properties"))
                if isinstance(data.get("properties"), dict)
                else {}
            ),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "name": self.name,
            "entity_type": self.entity_type,
            "parent_id": self.parent_id,
            "transform": self.transform.to_dict(),
            "revision": self.revision,
            "owner_id": self.owner_id,
            "visible": self.visible,
            "mesh": self.mesh,
            "properties": self.properties,
        }


@dataclass
class RoomState:
    room_id: str
    token: str
    sequence: int = 0
    entities: Dict[str, Entity] = field(default_factory=dict)
    locks: Dict[str, str] = field(default_factory=dict)

    def next_sequence(self) -> int:
        self.sequence += 1
        return self.sequence

    def upsert(self, raw: Dict[str, Any], sender_id: str) -> Entity:
        incoming = Entity.from_dict(raw)
        current = self.entities.get(incoming.entity_id)
        if current and incoming.revision > 0 and incoming.revision < current.revision:
            return current
        incoming.owner_id = sender_id
        incoming.revision = max(
            incoming.revision,
            (current.revision + 1) if current else 1,
        )
        self.entities[incoming.entity_id] = incoming
        return incoming

    def snapshot(self) -> Dict[str, Any]:
        return {
            "sequence": self.sequence,
            "entities": [item.to_dict() for item in self.entities.values()],
            "locks": dict(self.locks),
        }

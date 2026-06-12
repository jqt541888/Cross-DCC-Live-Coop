"""Wire protocol helpers shared by the server and Python host adapters."""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Iterable

from . import PROTOCOL_VERSION

MAX_PACKET_BYTES = 32 * 1024 * 1024
SUPPORTED_KINDS = {
    "hello",
    "welcome",
    "snapshot",
    "entity_upsert",
    "entity_delete",
    "presence",
    "chat",
    "lock",
    "unlock",
    "peer_joined",
    "peer_left",
    "error",
    "ping",
    "pong",
}


class ProtocolError(ValueError):
    pass


def now_ms() -> int:
    return int(time.time() * 1000)


def new_id() -> str:
    return str(uuid.uuid4())


@dataclass(frozen=True)
class Envelope:
    kind: str
    data: Dict[str, Any]
    message_id: str = ""
    sender_id: str = ""
    room_id: str = ""
    sequence: int = 0
    timestamp_ms: int = 0
    protocol_version: int = PROTOCOL_VERSION

    def to_dict(self) -> Dict[str, Any]:
        return {
            "protocol": "crosscoop",
            "protocol_version": self.protocol_version,
            "kind": self.kind,
            "message_id": self.message_id or new_id(),
            "sender_id": self.sender_id,
            "room_id": self.room_id,
            "sequence": self.sequence,
            "timestamp_ms": self.timestamp_ms or now_ms(),
            "data": self.data,
        }


def encode_packet(packet: Envelope | Dict[str, Any]) -> bytes:
    value = packet.to_dict() if isinstance(packet, Envelope) else packet
    validate_packet(value)
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(encoded) > MAX_PACKET_BYTES:
        raise ProtocolError("packet exceeds size limit")
    return encoded + b"\n"


def decode_packet(raw: bytes | str) -> Dict[str, Any]:
    if isinstance(raw, bytes):
        if len(raw) > MAX_PACKET_BYTES:
            raise ProtocolError("packet exceeds size limit")
        raw = raw.decode("utf-8")
    try:
        packet = json.loads(raw)
    except (TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("invalid JSON packet") from exc
    validate_packet(packet)
    return packet


def validate_packet(packet: Dict[str, Any]) -> None:
    if not isinstance(packet, dict):
        raise ProtocolError("packet must be an object")
    if packet.get("protocol") != "crosscoop":
        raise ProtocolError("unsupported protocol")
    if packet.get("protocol_version") != PROTOCOL_VERSION:
        raise ProtocolError("unsupported protocol version")
    if packet.get("kind") not in SUPPORTED_KINDS:
        raise ProtocolError("unsupported message kind")
    if not isinstance(packet.get("data"), dict):
        raise ProtocolError("packet data must be an object")


def packet(
    kind: str,
    data: Dict[str, Any] | None = None,
    **metadata: Any,
) -> Dict[str, Any]:
    return Envelope(kind=kind, data=data or {}, **metadata).to_dict()


def encode_many(packets: Iterable[Dict[str, Any]]) -> bytes:
    return b"".join(encode_packet(item) for item in packets)

"""Async room server for Cross-DCC Live Coop."""

from __future__ import annotations

import argparse
import asyncio
import logging
import secrets
from dataclasses import dataclass
from typing import Dict, Optional, Set

from .model import RoomState
from .protocol import ProtocolError, decode_packet, encode_packet, new_id, packet

LOGGER = logging.getLogger("crosscoop.server")


@dataclass(eq=False)
class Peer:
    reader: asyncio.StreamReader
    writer: asyncio.StreamWriter
    peer_id: str = ""
    name: str = ""
    host_app: str = ""
    room_id: str = ""

    def __hash__(self) -> int:
        return id(self)


class CoopServer:
    def __init__(self) -> None:
        self.rooms: Dict[str, RoomState] = {}
        self.room_peers: Dict[str, Set[Peer]] = {}

    async def handle_client(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        peer = Peer(reader, writer)
        try:
            hello = await self._read(peer)
            if hello["kind"] != "hello":
                raise ProtocolError("first packet must be hello")
            await self._join(peer, hello["data"])
            while not reader.at_eof():
                incoming = await self._read(peer)
                try:
                    await self._handle(peer, incoming)
                except ProtocolError as exc:
                    await self._send_error(peer, str(exc))
        except (EOFError, ConnectionError, asyncio.IncompleteReadError):
            pass
        except Exception as exc:
            LOGGER.warning("peer error: %s", exc)
            await self._send_error(peer, str(exc))
        finally:
            await self._disconnect(peer)

    async def _read(self, peer: Peer) -> Dict:
        raw = await peer.reader.readline()
        if not raw:
            raise EOFError
        return decode_packet(raw.rstrip(b"\r\n"))

    async def _join(self, peer: Peer, data: Dict) -> None:
        peer.peer_id = str(data.get("peer_id") or new_id())
        peer.name = str(data.get("name") or "Player")[:64]
        peer.host_app = str(data.get("host_app") or "unknown")[:64]
        requested_room = str(data.get("room_id") or "")
        requested_token = str(data.get("token") or "")
        create = bool(data.get("create_room"))

        if create:
            room_id = requested_room or secrets.token_hex(4)
            if room_id in self.rooms:
                raise ProtocolError("room already exists")
            room = RoomState(
                room_id=room_id,
                token=requested_token or secrets.token_urlsafe(18),
            )
            self.rooms[room_id] = room
        else:
            room = self.rooms.get(requested_room)
            if not room:
                raise ProtocolError("room not found")
            if not secrets.compare_digest(room.token, requested_token):
                raise ProtocolError("invalid room token")

        peer.room_id = room.room_id
        self.room_peers.setdefault(room.room_id, set()).add(peer)
        await self._send(
            peer,
            packet(
                "welcome",
                {
                    "peer_id": peer.peer_id,
                    "room_id": room.room_id,
                    "token": room.token,
                    "server_sequence": room.sequence,
                },
                room_id=room.room_id,
            ),
        )
        await self._send(
            peer,
            packet(
                "snapshot",
                room.snapshot(),
                room_id=room.room_id,
                sequence=room.sequence,
            ),
        )
        await self._broadcast(
            room.room_id,
            packet(
                "peer_joined",
                {
                    "peer_id": peer.peer_id,
                    "name": peer.name,
                    "host_app": peer.host_app,
                },
                sender_id=peer.peer_id,
                room_id=room.room_id,
            ),
            exclude=peer,
        )

    async def _handle(self, peer: Peer, incoming: Dict) -> None:
        room = self.rooms[peer.room_id]
        kind = incoming["kind"]
        data = incoming["data"]
        if kind == "ping":
            await self._send(peer, packet("pong", {}, room_id=room.room_id))
            return
        if kind == "entity_upsert":
            raw_entity = data.get("entity") or data
            entity_id = str(raw_entity.get("entity_id") or "")
            if room.locks.get(entity_id) not in (None, peer.peer_id):
                raise ProtocolError("entity is locked by another peer")
            entity = room.upsert(raw_entity, peer.peer_id)
            data = {"entity": entity.to_dict()}
        elif kind == "entity_delete":
            entity_id = str(data.get("entity_id") or "")
            if room.locks.get(entity_id) not in (None, peer.peer_id):
                raise ProtocolError("entity is locked by another peer")
            room.entities.pop(entity_id, None)
            room.locks.pop(entity_id, None)
        elif kind == "lock":
            entity_id = str(data.get("entity_id") or "")
            owner = room.locks.get(entity_id)
            if owner and owner != peer.peer_id:
                raise ProtocolError("entity is locked by another peer")
            room.locks[entity_id] = peer.peer_id
            data = {"entity_id": entity_id, "owner_id": peer.peer_id}
        elif kind == "unlock":
            entity_id = str(data.get("entity_id") or "")
            if room.locks.get(entity_id) == peer.peer_id:
                room.locks.pop(entity_id, None)
        elif kind not in {"presence", "chat"}:
            raise ProtocolError("client cannot send %s" % kind)

        sequence = room.next_sequence()
        outgoing = packet(
            kind,
            data,
            sender_id=peer.peer_id,
            room_id=room.room_id,
            sequence=sequence,
        )
        await self._broadcast(room.room_id, outgoing)

    async def _send(self, peer: Peer, outgoing: Dict) -> None:
        peer.writer.write(encode_packet(outgoing))
        await peer.writer.drain()

    async def _broadcast(
        self,
        room_id: str,
        outgoing: Dict,
        exclude: Optional[Peer] = None,
    ) -> None:
        peers = list(self.room_peers.get(room_id, ()))
        for target in peers:
            if target is exclude:
                continue
            try:
                await self._send(target, outgoing)
            except (ConnectionError, asyncio.CancelledError):
                pass

    async def _send_error(self, peer: Peer, message: str) -> None:
        try:
            await self._send(peer, packet("error", {"message": message}))
        except Exception:
            pass

    async def _disconnect(self, peer: Peer) -> None:
        if peer.room_id:
            room = self.rooms.get(peer.room_id)
            if room:
                for entity_id, owner in list(room.locks.items()):
                    if owner == peer.peer_id:
                        room.locks.pop(entity_id, None)
                await self._broadcast(
                    peer.room_id,
                    packet(
                        "peer_left",
                        {"peer_id": peer.peer_id},
                        sender_id=peer.peer_id,
                        room_id=peer.room_id,
                    ),
                    exclude=peer,
                )
            self.room_peers.get(peer.room_id, set()).discard(peer)
        peer.writer.close()
        try:
            await peer.writer.wait_closed()
        except Exception:
            pass


async def serve(host: str, port: int) -> asyncio.AbstractServer:
    implementation = CoopServer()
    return await asyncio.start_server(implementation.handle_client, host, port)


async def run_server(host: str, port: int) -> None:
    server = await serve(host, port)
    addresses = ", ".join(str(sock.getsockname()) for sock in server.sockets or [])
    LOGGER.info("Cross-DCC Live Coop listening on %s", addresses)
    async with server:
        await server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.INFO))
    asyncio.run(run_server(args.host, args.port))


if __name__ == "__main__":
    main()

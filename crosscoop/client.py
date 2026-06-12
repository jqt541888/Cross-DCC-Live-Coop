"""Threaded client suitable for editor hosts with a main-thread callback loop."""

from __future__ import annotations

import queue
import socket
import threading
from typing import Any, Dict, Optional

from .protocol import decode_packet, encode_packet, new_id, packet


class CoopClient:
    def __init__(self, peer_id: Optional[str] = None) -> None:
        self.peer_id = peer_id or new_id()
        self.incoming: "queue.Queue[Dict[str, Any]]" = queue.Queue()
        self.outgoing: "queue.Queue[Dict[str, Any]]" = queue.Queue()
        self.socket: Optional[socket.socket] = None
        self.running = False
        self.room_id = ""
        self.token = ""
        self._thread: Optional[threading.Thread] = None

    @property
    def invite(self) -> str:
        if not self.room_id or not self.token:
            return ""
        return "crosscoop://%s?token=%s" % (self.room_id, self.token)

    def connect(
        self,
        host: str,
        port: int,
        name: str,
        host_app: str,
        room_id: str = "",
        token: str = "",
        create_room: bool = False,
    ) -> None:
        if self.running:
            raise RuntimeError("client is already connected")
        self.socket = socket.create_connection((host, int(port)), timeout=5.0)
        self.socket.settimeout(0.1)
        self.running = True
        self.send(
            "hello",
            {
                "peer_id": self.peer_id,
                "name": name,
                "host_app": host_app,
                "room_id": room_id,
                "token": token,
                "create_room": create_room,
            },
        )
        self._thread = threading.Thread(target=self._network_loop, daemon=True)
        self._thread.start()

    def send(self, kind: str, data: Dict[str, Any]) -> None:
        self.outgoing.put(
            packet(
                kind,
                data,
                sender_id=self.peer_id,
                room_id=self.room_id,
            )
        )

    def upsert_entity(self, entity: Dict[str, Any]) -> None:
        self.send("entity_upsert", {"entity": entity})

    def delete_entity(self, entity_id: str) -> None:
        self.send("entity_delete", {"entity_id": entity_id})

    def close(self) -> None:
        self.running = False
        sock = self.socket
        self.socket = None
        if sock:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=1.0)

    def _network_loop(self) -> None:
        assert self.socket is not None
        buffer = b""
        try:
            while self.running:
                while True:
                    try:
                        outgoing = self.outgoing.get_nowait()
                    except queue.Empty:
                        break
                    self.socket.sendall(encode_packet(outgoing))
                try:
                    chunk = self.socket.recv(65536)
                except socket.timeout:
                    continue
                if not chunk:
                    break
                buffer += chunk
                while b"\n" in buffer:
                    raw, buffer = buffer.split(b"\n", 1)
                    if not raw:
                        continue
                    incoming = decode_packet(raw)
                    if incoming["kind"] == "welcome":
                        self.room_id = incoming["data"]["room_id"]
                        self.token = incoming["data"]["token"]
                    self.incoming.put(incoming)
        except OSError as exc:
            if self.running:
                self.incoming.put(
                    packet("error", {"message": str(exc)}, sender_id="client")
                )
        finally:
            self.running = False

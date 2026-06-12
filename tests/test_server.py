import asyncio
import unittest

from crosscoop.protocol import decode_packet, encode_packet, packet
from crosscoop.server import serve


async def read_packet(reader):
    return decode_packet((await reader.readline()).strip())


class ServerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.server = await serve("127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]

    async def asyncTearDown(self):
        self.server.close()
        await self.server.wait_closed()

    async def connect(self, **hello):
        reader, writer = await asyncio.open_connection("127.0.0.1", self.port)
        writer.write(encode_packet(packet("hello", hello)))
        await writer.drain()
        welcome = await read_packet(reader)
        snapshot = await read_packet(reader)
        self.assertEqual(welcome["kind"], "welcome")
        self.assertEqual(snapshot["kind"], "snapshot")
        return reader, writer, welcome

    async def test_room_relay_snapshot_and_lock(self):
        reader_a, writer_a, welcome = await self.connect(
            peer_id="a",
            name="A",
            host_app="blender",
            create_room=True,
        )
        room_id = welcome["data"]["room_id"]
        token = welcome["data"]["token"]
        reader_b, writer_b, _ = await self.connect(
            peer_id="b",
            name="B",
            host_app="maya",
            room_id=room_id,
            token=token,
        )
        joined = await read_packet(reader_a)
        self.assertEqual(joined["kind"], "peer_joined")

        entity = {
            "entity_id": "cube",
            "name": "Cube",
            "entity_type": "mesh",
            "transform": {
                "translation": [1, 2, 3],
                "rotation": [0, 0, 0, 1],
                "scale": [1, 1, 1],
            },
        }
        writer_a.write(encode_packet(packet("entity_upsert", {"entity": entity})))
        await writer_a.drain()
        own_update = await read_packet(reader_a)
        remote_update = await read_packet(reader_b)
        self.assertEqual(own_update["sequence"], remote_update["sequence"])
        self.assertEqual(remote_update["data"]["entity"]["owner_id"], "a")

        writer_b.write(encode_packet(packet("lock", {"entity_id": "cube"})))
        await writer_b.drain()
        await read_packet(reader_a)
        locked = await read_packet(reader_b)
        self.assertEqual(locked["data"]["owner_id"], "b")

        writer_a.write(encode_packet(packet("entity_upsert", {"entity": entity})))
        await writer_a.drain()
        denied = await read_packet(reader_a)
        self.assertEqual(denied["kind"], "error")
        self.assertIn("locked", denied["data"]["message"])

        writer_a.close()
        writer_b.close()
        await writer_a.wait_closed()
        await writer_b.wait_closed()


if __name__ == "__main__":
    unittest.main()

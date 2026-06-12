import unittest

from crosscoop.model import Entity, RoomState
from crosscoop.protocol import ProtocolError, decode_packet, encode_packet, packet
from crosscoop.transforms import (
    blender_to_canonical_position,
    canonical_to_blender_position,
    canonical_to_unity_position,
    canonical_to_unreal_position,
    unity_to_canonical_position,
    unreal_to_canonical_position,
)


class ProtocolTests(unittest.TestCase):
    def test_packet_round_trip(self):
        original = packet("chat", {"text": "你好"})
        decoded = decode_packet(encode_packet(original).strip())
        self.assertEqual(decoded["data"]["text"], "你好")

    def test_invalid_protocol_is_rejected(self):
        with self.assertRaises(ProtocolError):
            decode_packet('{"protocol":"wrong","protocol_version":1,"kind":"chat","data":{}}')

    def test_room_revisions_are_monotonic(self):
        room = RoomState("room", "token")
        first = room.upsert(
            Entity(entity_id="cube", name="Cube").to_dict(),
            "peer-a",
        )
        second_data = first.to_dict()
        second_data["transform"]["translation"] = [1, 2, 3]
        second = room.upsert(second_data, "peer-b")
        self.assertGreater(second.revision, first.revision)
        self.assertEqual(second.owner_id, "peer-b")
        third_data = second.to_dict()
        third_data.pop("revision")
        third_data["transform"]["translation"] = [4, 5, 6]
        third = room.upsert(third_data, "peer-a")
        self.assertGreater(third.revision, second.revision)
        self.assertEqual(third.transform.translation, [4.0, 5.0, 6.0])

    def test_coordinate_round_trips(self):
        point = [1.25, -2.5, 3.75]
        self.assertEqual(
            canonical_to_blender_position(blender_to_canonical_position(point)),
            point,
        )
        self.assertEqual(
            canonical_to_unity_position(unity_to_canonical_position(point)),
            point,
        )
        unreal = [125.0, -250.0, 375.0]
        restored = canonical_to_unreal_position(unreal_to_canonical_position(unreal))
        self.assertEqual(restored, unreal)


if __name__ == "__main__":
    unittest.main()

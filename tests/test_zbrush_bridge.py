import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "adapters/zbrush/crosscoop_zbrush_bridge.py"
SPEC = importlib.util.spec_from_file_location("crosscoop_zbrush_bridge", PATH)
BRIDGE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BRIDGE)


class ZBrushBridgeTests(unittest.TestCase):
    def test_obj_round_trip(self):
        source = "\n".join([
            "v 0 0 0",
            "v 100 0 0",
            "v 0 100 0",
            "f 1 2 3",
            "",
        ])
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first.obj"
            second = Path(directory) / "second.obj"
            first.write_text(source, encoding="utf-8")
            mesh = BRIDGE.read_obj(first)
            self.assertEqual(mesh["vertices"][3], 1.0)
            self.assertEqual(mesh["triangles"], [0, 1, 2])
            BRIDGE.write_obj(second, mesh)
            restored = BRIDGE.read_obj(second)
            self.assertEqual(restored, mesh)


if __name__ == "__main__":
    unittest.main()

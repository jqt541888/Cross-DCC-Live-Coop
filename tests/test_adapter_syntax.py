import py_compile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class AdapterSyntaxTests(unittest.TestCase):
    def test_python_adapters_compile(self):
        paths = [
            ROOT / "adapters/blender/crosscoop_blender/__init__.py",
            ROOT / "adapters/maya/crosscoop_maya.py",
            ROOT / "adapters/maya/install_crosscoop.py",
            ROOT / "adapters/3dsmax/crosscoop_3dsmax.py",
            ROOT / "adapters/3dsmax/install_crosscoop.py",
            ROOT / "adapters/unreal/CrossCoop/Content/Python/crosscoop_unreal.py",
            ROOT / "adapters/unreal/CrossCoop/Content/Python/init_unreal.py",
            ROOT / "adapters/zbrush/crosscoop_zbrush_bridge.py",
            ROOT / "adapters/zbrush/generate_zscript.py",
        ]
        for path in paths:
            py_compile.compile(str(path), doraise=True)


if __name__ == "__main__":
    unittest.main()

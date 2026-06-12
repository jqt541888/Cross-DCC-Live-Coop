# Installation

## Shared Server

Use Python 3.9 or newer:

```powershell
python -m crosscoop.server --host 0.0.0.0 --port 8765
```

The room creator receives a room ID and token after connecting. Do not publish
the token in logs or screenshots.

## Blender

Install the ZIP generated in `dist/blender/`. Blender 3.6 uses the classic
add-on installer. Blender 4.2+ may install the same folder as an Extension.
Open `3D View > N > Cross Coop`.

## Maya

Extract the Maya package and run `install_crosscoop.py` in Maya's Python Script
Editor. Maya 2025 is covered by the automated smoke test.

## 3ds Max

Extract the 3ds Max package and run:

```python
exec(open(r"C:\path\to\install_crosscoop.py", encoding="utf-8").read())
```

The adapter uses `pymxs` and the Qt version bundled by the selected Max build.

## Unreal Engine 5

Copy `CrossCoop` into the project's `Plugins` directory. Enable the
`Python Editor Script Plugin` and `Cross-DCC Live Coop`, then restart the
editor. From the Python console:

```python
import crosscoop_unreal
crosscoop_unreal.connect(
    host="127.0.0.1",
    port=8765,
    name="UE User",
    room_id="ROOM",
    token="TOKEN",
)
```

## Unity

Copy `Packages/com.crosscoop.editor` into the Unity project's `Packages`
directory. Open `Window > Cross-DCC Live Coop`.

## ZBrush

Generate a machine-specific ZScript:

```powershell
python adapters/zbrush/generate_zscript.py `
  --python C:\Path\To\python.exe `
  --root C:\Path\To\Cross-DCC-Live-Coop `
  --room ROOM `
  --token TOKEN `
  --output CrossCoop.txt
```

Load the generated script from ZBrush. Use `Push Current Tool` and
`Pull Latest Mesh`. ZBrush synchronization is explicit because ZScript does
not provide the persistent background scene callbacks used by the other
editors.

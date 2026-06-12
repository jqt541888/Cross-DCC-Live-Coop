# Testing

## Shared Runtime

```powershell
python -m unittest discover -s tests -v
dotnet run --project tests/csharp/CrossCoop.Tests.csproj
```

## Host Smoke Tests

```powershell
blender --background --factory-startup --python-exit-code 1 `
  --python tests/blender_smoke.py

mayapy tests/maya_smoke.py

3dsmaxbatch.exe tests/3dsmax_smoke.py -listenerlog max_listener.log
```

Verified results on June 12, 2026:

- 7 Python tests passed.
- Unity canonical C# test passed.
- Blender adapter passed in 3.6.23 LTS, 4.2.21 LTS, and 5.0.0.
- Maya 2025 adapter passed with transform and mesh serialization.
- 3ds Max 2025 adapter printed `MAX_ADAPTER_SMOKE_OK`.
- Blender 5 Extension build and validation passed.

Unity and Unreal host smoke tests require those editors to be installed. Their
source packages, manifests, Python syntax, and shared coordinate layer are
covered in this repository, but editor-runtime validation remains separate.

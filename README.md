# Cross-DCC Live Coop

Cross-DCC Live Coop is a host-neutral collaboration system for Blender, Maya,
3ds Max, Unreal Engine 5, Unity, and ZBrush.

The project does not try to serialize every application's private modifier or
node format. It synchronizes a portable scene layer:

- object identity and hierarchy
- transforms
- mesh snapshots
- cameras and lights
- selection/presence
- chat
- advisory editing locks

Native features that have no equivalent in another host remain local until
they are baked into portable geometry.

## Version 0.1.0

Implemented:

- authenticated room creation and joining
- ordered entity operations and room snapshots
- transforms, hierarchy, visibility, deletion, chat messages, presence, and
  advisory editing locks
- portable triangle meshes in Blender, Maya, Unity, and the ZBrush bridge
- Blender adapter verified on 3.6.23 LTS, 4.2.21 LTS, and 5.0.0
- Maya 2025 and 3ds Max 2025 host smoke tests
- source adapters for Unreal Engine 5.2-5.7 and Unity 2022.3/Unity 6
- self-contained release packages for every host

ZBrush uses explicit Push/Pull because ZScript does not expose the persistent,
fine-grained scene callbacks available in the other editors. Unreal currently
synchronizes Actor identity, hierarchy, transforms, visibility, and deletion;
portable runtime mesh construction is intentionally deferred until a stable
Geometry Script compatibility layer can cover the supported UE5 range.

## Quick Start

```powershell
python -m crosscoop.server --host 0.0.0.0 --port 8765
```

Run the test suite:

```powershell
python -m unittest discover -s tests -v
```

See `docs/ARCHITECTURE.md` and `docs/COMPATIBILITY.md`.

## Packages

Run `scripts/build.ps1` to create:

- `crosscoop_server.zip`
- `crosscoop_blender.zip`
- `crosscoop_blender_extension.zip`
- `crosscoop_maya.zip`
- `crosscoop_3dsmax.zip`
- `crosscoop_unreal.zip`
- `crosscoop_unity.zip`
- `crosscoop_zbrush.zip`

Installation details are in `docs/INSTALLATION.md`.

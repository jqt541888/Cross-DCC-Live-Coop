# Compatibility

| Host | Target versions | Adapter mode |
| --- | --- | --- |
| Blender | 3.6 LTS, 4.2 LTS, 4.3+, 5.x | Python add-on |
| Maya | 2023-2026 | Python API 2.0 / commands |
| 3ds Max | 2023-2026 | Python `pymxs` |
| Unreal Engine | 5.2-5.7 | Editor Python plugin |
| Unity | 2022.3 LTS, Unity 6 | Editor package in C# |
| ZBrush | 2024-2026 | ZScript UI plus local Python bridge |

Exact host builds must be tested with the vendor installation. The repository
contains host-independent tests; host smoke tests are skipped when an
application is not installed.

## Blender Version Strategy

The Blender adapter avoids APIs removed between 3.6 and 5.x. Compatibility
helpers isolate:

- timer registration
- dependency graph object access
- selection and active-object assignment
- add-on versus Extension packaging
- GPU overlay differences

The classic add-on package supports Blender 3.6+. A Blender Extension manifest
is also included for Blender versions that support Extensions.

Verified on June 12, 2026:

- Blender 3.6.23 LTS
- Blender 4.2.21 LTS
- Blender 5.0.0
- Maya 2025
- 3ds Max 2025

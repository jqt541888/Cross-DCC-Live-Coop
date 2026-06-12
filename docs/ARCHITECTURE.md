# Architecture

## Portable Collaboration Layer

The server stores a host-neutral scene graph. The canonical coordinate system
is right-handed, Y-up, and measured in meters. Rotation is quaternion XYZW.

Every host adapter performs these steps:

1. Observe supported local scene changes.
2. Convert native identifiers, coordinates, and units to canonical entities.
3. Send versioned operations to the room server.
4. Queue incoming operations.
5. Apply them on the application's main thread while suppressing echo.

## Protocol

Transport is newline-delimited UTF-8 JSON over TCP. Every packet includes:

- `protocol` and `protocol_version`
- `kind`
- `message_id`
- `sender_id`
- `room_id`
- server `sequence`
- `timestamp_ms`
- object `data`

Rooms use random bearer tokens. The server assigns a total order to accepted
operations. Entity revisions use last accepted writer semantics. Advisory
locks allow adapters to claim an entity during an interactive drag.

## Portability Boundary

Transforms, hierarchy, baked mesh data, cameras, lights, visibility, custom
portable properties, presence, and chat can cross applications.

Application-specific modifier stacks, construction history, Blueprint graphs,
Unity components, ZBrush brushes, and proprietary simulation state are not
implicitly converted. Adapters can expose explicit bake or asset exchange
actions for those features.

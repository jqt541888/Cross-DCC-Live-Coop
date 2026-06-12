"""Coordinate conversions into the canonical right-handed Y-up meter space."""

from __future__ import annotations

from typing import Iterable, List


def blender_to_canonical_position(value: Iterable[float]) -> List[float]:
    x, y, z = map(float, value)
    return [x, z, -y]


def canonical_to_blender_position(value: Iterable[float]) -> List[float]:
    x, y, z = map(float, value)
    return [x, -z, y]


def unity_to_canonical_position(value: Iterable[float]) -> List[float]:
    x, y, z = map(float, value)
    return [x, y, -z]


def canonical_to_unity_position(value: Iterable[float]) -> List[float]:
    x, y, z = map(float, value)
    return [x, y, -z]


def unreal_to_canonical_position(value: Iterable[float]) -> List[float]:
    x, y, z = map(float, value)
    return [x / 100.0, z / 100.0, -y / 100.0]


def canonical_to_unreal_position(value: Iterable[float]) -> List[float]:
    x, y, z = map(float, value)
    return [x * 100.0, -z * 100.0, y * 100.0]


def centimeters_z_up_to_canonical(value: Iterable[float]) -> List[float]:
    x, y, z = map(float, value)
    return [x / 100.0, z / 100.0, -y / 100.0]


def canonical_to_centimeters_z_up(value: Iterable[float]) -> List[float]:
    x, y, z = map(float, value)
    return [x * 100.0, -z * 100.0, y * 100.0]

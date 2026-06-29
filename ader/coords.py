"""Coordinate transforms between world pixels, voxel cells, and frame space."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

Point = Tuple[float, float]
BBox = Tuple[int, int, int, int]  # x, y, w, h


@dataclass(frozen=True)
class MapScale:
    """Maps world pixels (terrain map) to a voxel grid of known size."""

    world_w: int
    world_h: int
    voxel_w: int
    voxel_h: int

    @property
    def sx(self) -> float:
        return self.voxel_w / float(self.world_w)

    @property
    def sy(self) -> float:
        return self.voxel_h / float(self.world_h)

    def world_to_voxel(self, x: float, y: float) -> Tuple[int, int]:
        return (int(x * self.sx), int(y * self.sy))

    def voxel_to_world(self, vx: int, vy: int) -> Point:
        return (vx / self.sx, vy / self.sy)


def bbox_centroid(bbox: BBox) -> Point:
    x, y, w, h = bbox
    return (x + w / 2.0, y + h / 2.0)


def frame_to_world(frame_xy: Point, camera_tl: Point) -> Point:
    """Map a point inside a flight crop to global map coordinates."""
    return (camera_tl[0] + frame_xy[0], camera_tl[1] + frame_xy[1])


def world_in_fov(world_xy: Point, camera_tl: Point, fov: int) -> bool:
    x, y = world_xy
    cx, cy = camera_tl
    return cx <= x < cx + fov and cy <= y < cy + fov

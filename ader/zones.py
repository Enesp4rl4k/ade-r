"""Named rectangular zones on the tactical map (rooms / corridors)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

Point = Tuple[float, float]
Rect = Tuple[int, int, int, int]  # x, y, w, h


@dataclass(frozen=True)
class Zone:
    zone_id: str
    name: str
    rect: Rect

    def contains(self, x: float, y: float) -> bool:
        rx, ry, rw, rh = self.rect
        return rx <= x < rx + rw and ry <= y < ry + rh

    @property
    def center(self) -> Point:
        rx, ry, rw, rh = self.rect
        return (rx + rw / 2.0, ry + rh / 2.0)


def default_building_layout(map_size: int = 900) -> List[Zone]:
    """Koridor + two-room layout for the clearance demo scenario."""
    s = map_size
    return [
        Zone("koridor", "Koridor", (int(s * 0.38), int(s * 0.15), int(s * 0.12), int(s * 0.70))),
        Zone("oda_A", "Oda A (görüş var)", (int(s * 0.52), int(s * 0.15), int(s * 0.28), int(s * 0.32))),
        Zone("oda_B", "Oda B (görüş yok)", (int(s * 0.52), int(s * 0.52), int(s * 0.28), int(s * 0.33))),
    ]


def zone_at(zones: List[Zone], x: float, y: float) -> Optional[Zone]:
    for z in zones:
        if z.contains(x, y):
            return z
    return None

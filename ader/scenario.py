"""Demo senaryo: bina temizligi (Oda A gorsel, Oda B RF)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

import cv2
import numpy as np

from .detection import ObjDet
from .coords import world_in_fov
from .zones import Zone, default_building_layout

Point = Tuple[float, float]

_CAMO_BGR = [
    (50, 100, 70),
    (95, 150, 165),
    (40, 70, 110),
    (40, 70, 55),
]


def paint_turkish_camo(rgb: np.ndarray, cx: int, cy: int, r: int = 12, seed: int = 0) -> None:
    rng = np.random.default_rng((seed + 1) * 131 + cx * 7 + cy)
    cv2.rectangle(rgb, (cx - r, cy - r), (cx + r, cy + r), _CAMO_BGR[0], -1)
    for _ in range(14):
        bx = int(cx + rng.integers(-r, r))
        by = int(cy + rng.integers(-r, r))
        col = _CAMO_BGR[int(rng.integers(0, len(_CAMO_BGR)))]
        cv2.circle(rgb, (bx, by), int(rng.integers(2, 5)), col, -1)


@dataclass
class PersonnelMarker:
    xy: Point
    affiliation: str = "HOSTILE"


def build_map(size: int = 900, seed: int = 0) -> Tuple[np.ndarray, List[Zone], List[PersonnelMarker]]:
    """Sentetik bina haritasi (BGR) + zone + personel isaretleri."""
    rng = np.random.default_rng(seed)
    rgb = np.full((size, size, 3), 48, dtype=np.uint8)
    for _ in range(400):
        x, y = int(rng.integers(0, size)), int(rng.integers(0, size))
        cv2.circle(rgb, (x, y), 2, (int(rng.integers(40, 70)),) * 3, -1)

    zones = default_building_layout(size)
    zb = next(z for z in zones if z.zone_id == "oda_B")
    x, y, w, h = zb.rect
    cv2.rectangle(rgb, (x, y), (x + w, y + h), (40, 40, 45), -1)
    cv2.putText(rgb, "ODA B (RF)", (x + 8, y + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (140, 140, 150), 2)

    za = next(z for z in zones if z.zone_id == "oda_A")
    ax, ay, aw, ah = za.rect
    cv2.rectangle(rgb, (int(ax), int(ay)), (int(ax + aw), int(ay + ah)), (55, 55, 60), 1)
    personnel: List[PersonnelMarker] = [
        PersonnelMarker((ax + aw * 0.30, ay + ah * 0.40), "FRIEND"),
        PersonnelMarker((ax + aw * 0.65, ay + ah * 0.55), "HOSTILE"),
    ]
    for pm in personnel:
        px, py = int(pm.xy[0]), int(pm.xy[1])
        if pm.affiliation == "FRIEND":
            paint_turkish_camo(rgb, px, py, seed=seed)
        else:
            cv2.rectangle(rgb, (px - 11, py - 11), (px + 11, py + 11), (55, 45, 40), -1)
            cv2.circle(rgb, (px, py - 3), 5, (0, 0, 235), -1)

    return rgb, zones, personnel


def survey_path_over_oda_a(map_size: int, fov: int) -> List[Point]:
    zones = default_building_layout(map_size)
    za = next(z for z in zones if z.zone_id == "oda_A")
    ax, ay, aw, ah = za.rect
    y_fly = max(0, int(ay + ah * 0.5 - fov // 2))
    x0 = max(0, int(ax - fov // 4))
    x1 = min(map_size - fov, int(ax + aw - fov // 2))
    step = max(1, fov // 2)
    xs = list(range(x0, x1 + 1, step)) or [x0]
    return [(x, y_fly) for x in xs]


def detect_visible_personnel(
    personnel: List[PersonnelMarker],
    camera_tl: Point,
    fov: int,
    score: float = 0.85,
) -> List[ObjDet]:
    cx, cy = camera_tl
    dets: List[ObjDet] = []
    for pm in personnel:
        px, py = pm.xy
        if not world_in_fov((px, py), camera_tl, fov):
            continue
        lx, ly = int(px - cx - 8), int(py - cy - 8)
        dets.append(ObjDet(
            (lx, ly, 16, 16), "PERSONNEL", "person", score,
            affiliation=pm.affiliation))
    return dets

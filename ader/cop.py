"""Common Operating Picture — zone + tespit + postur haritasi."""
from __future__ import annotations

from typing import List, Optional, Sequence

import cv2
import numpy as np

from .detection import ObjDet
from .engagement import ZoneEngagement
from .occupancy import ZoneOccupancy
from .zones import Zone

_POSTURE_COLORS = {
    "SALDIRI": (0, 0, 255),
    "SAVUNMA": (255, 120, 0),
    "TEMIZ": (0, 200, 80),
    "BEKLE": (140, 140, 140),
}

_AFF_COLORS = {
    "FRIEND": (0, 200, 0),
    "HOSTILE": (0, 0, 255),
    "CIVILIAN": (0, 255, 255),
    "UNKNOWN": (0, 220, 255),
}


def render_cop(
    base: np.ndarray,
    zones: Sequence[Zone],
    zone_occupancy: Sequence[ZoneOccupancy],
    detections: Optional[Sequence[ObjDet]] = None,
    engagements: Optional[Sequence[ZoneEngagement]] = None,
) -> np.ndarray:
    out = base.copy()
    eng_by_id = {e.zone_id: e for e in (engagements or [])}
    occ_by_id = {o.zone_id: o for o in zone_occupancy}

    for z in zones:
        x, y, w, h = z.rect
        eng = eng_by_id.get(z.zone_id)
        if eng and eng.discovered:
            color = _POSTURE_COLORS.get(eng.posture.value, (0, 255, 255))
            tag = eng.posture.value
        else:
            color = (0, 255, 255)
            tag = "?"
        cv2.rectangle(out, (x, y), (x + w, y + h), color, 3)
        occ = occ_by_id.get(z.zone_id)
        line = occ.summary if occ else z.name
        cv2.putText(out, f"{z.name} [{tag}]", (x + 4, y + 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.48, color, 1, cv2.LINE_AA)
        cv2.putText(out, line, (x + 4, y + 36),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.40, (220, 220, 220), 1, cv2.LINE_AA)

    for d in detections or []:
        x, y, w, h = d.bbox
        gx, gy = x, y
        if hasattr(d, "_global_xy"):
            gx, gy = d._global_xy  # type: ignore[attr-defined]
        color = _AFF_COLORS.get(d.affiliation, (200, 200, 200))
        cv2.rectangle(out, (int(gx), int(gy)), (int(gx + w), int(gy + h)), color, 2)
        cv2.putText(out, f"{d.affiliation[:4]} {d.score:.2f}",
                    (int(gx), max(10, int(gy - 4))),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1, cv2.LINE_AA)

    _draw_panel(out, zone_occupancy, engagements)
    cv2.putText(out, "ADE-R COP", (10, out.shape[0] - 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1, cv2.LINE_AA)
    return out


def _draw_panel(
    img: np.ndarray,
    zone_occupancy: Sequence[ZoneOccupancy],
    engagements: Optional[Sequence[ZoneEngagement]],
) -> None:
    eng_by_id = {e.zone_id: e for e in (engagements or [])}
    x0 = img.shape[1] - 300
    y0 = 10
    h = 22 + 20 * len(zone_occupancy)
    cv2.rectangle(img, (x0 - 8, y0 - 8), (img.shape[1] - 8, y0 + h), (0, 0, 0), -1)
    cv2.putText(img, "ZONE / POSTURE", (x0, y0 + 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
    for i, occ in enumerate(zone_occupancy):
        y = y0 + 30 + i * 20
        eng = eng_by_id.get(occ.zone_id)
        post = f" [{eng.posture.value}]" if eng and eng.discovered else ""
        cv2.putText(img, f"{occ.name}: {occ.summary}{post}", (x0, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.36, (200, 200, 200), 1, cv2.LINE_AA)

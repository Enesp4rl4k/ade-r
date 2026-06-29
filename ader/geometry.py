"""Shared 2D geometry for bboxes, IoU matching, and map coordinates."""
from __future__ import annotations

from typing import Sequence, Tuple

Point = Tuple[float, float]
BBox = Tuple[int, int, int, int]  # x, y, w, h


def bbox_centroid(bbox: BBox) -> Point:
    x, y, w, h = bbox
    return (x + w / 2.0, y + h / 2.0)


def bbox_xyxy(bbox: BBox) -> Tuple[float, float, float, float]:
    x, y, w, h = bbox
    return (float(x), float(y), float(x + w), float(y + h))


def iou(a: BBox, b: BBox) -> float:
    ax1, ay1, ax2, ay2 = bbox_xyxy(a)
    bx1, by1, bx2, by2 = bbox_xyxy(b)
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = (ax2 - ax1) * (ay2 - ay1)
    area_b = (bx2 - bx1) * (by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def match_by_iou(
    sources: Sequence[BBox],
    targets: Sequence[BBox],
    *,
    threshold: float = 0.15,
) -> list[int | None]:
    """For each target bbox, index of best-matching source or None."""
    mapping: list[int | None] = []
    for tb in targets:
        best_i, best_score = None, threshold
        for i, sb in enumerate(sources):
            score = iou(sb, tb)
            if score > best_score:
                best_i, best_score = i, score
        mapping.append(best_i)
    return mapping


def dedupe_by_distance(
    centroids: Sequence[Point],
    *,
    radius: float,
) -> list[bool]:
    """Mark items to keep (True) — first occurrence wins within radius."""
    keep = [True] * len(centroids)
    for i in range(len(centroids)):
        if not keep[i]:
            continue
        xi, yi = centroids[i]
        for j in range(i + 1, len(centroids)):
            if not keep[j]:
                continue
            xj, yj = centroids[j]
            if (xi - xj) ** 2 + (yi - yj) ** 2 < radius ** 2:
                keep[j] = False
    return keep

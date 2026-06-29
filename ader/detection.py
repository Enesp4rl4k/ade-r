"""Object detection layer (CV -> recon objects on the map).

Runs a pretrained Faster R-CNN (COCO) and keeps only recon-relevant classes,
re-labelled into our taxonomy (PERSONNEL / VEHICLE / BOAT / AIRCRAFT). Each
detection carries a bbox + centroid so the fusion layer can mark it on KARGA's
map. `torch` is imported lazily.

Honest note: COCO is a ground-level dataset, so on top-down/aerial frames it both
misses small objects and raises false positives (e.g. a roof read as 'train').
Use a higher score threshold, and for production fine-tune on an AERIAL detection
dataset (VisDrone / DOTA / xView) — the `detect()` signature stays the same.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

import cv2
import numpy as np

# COCO class -> our recon taxonomy
_OBJECT_MAP = {
    "person": "PERSONNEL",
    "car": "VEHICLE", "truck": "VEHICLE", "bus": "VEHICLE",
    "motorcycle": "VEHICLE", "bicycle": "VEHICLE",
    "boat": "BOAT", "airplane": "AIRCRAFT",
}

_MODEL = None
_CATS = None


@dataclass
class ObjDet:
    bbox: Tuple[int, int, int, int]  # x, y, w, h (original image scale)
    cls: str                          # our label
    coco: str                         # raw COCO class
    score: float
    affiliation: str = "UNKNOWN"      # FRIEND | HOSTILE | UNKNOWN
    track_id: int | None = None

    @property
    def centroid(self) -> Tuple[float, float]:
        x, y, w, h = self.bbox
        return (x + w / 2.0, y + h / 2.0)

    @property
    def is_hostile(self) -> bool:
        return self.affiliation == "HOSTILE"

    @property
    def is_friend(self) -> bool:
        return self.affiliation == "FRIEND"


def _model():
    global _MODEL, _CATS
    if _MODEL is None:
        import torch  # noqa: F401
        from torchvision.models.detection import (
            FasterRCNN_ResNet50_FPN_Weights, fasterrcnn_resnet50_fpn)
        w = FasterRCNN_ResNet50_FPN_Weights.DEFAULT
        _MODEL = fasterrcnn_resnet50_fpn(weights=w).eval()
        _CATS = w.meta["categories"]
    return _MODEL, _CATS


def detect(bgr: np.ndarray, score_thresh: float = 0.6,
           max_side: int = 1000) -> List[ObjDet]:
    """Detect recon objects; returns ObjDet list in original-image coordinates."""
    import torch

    model, cats = _model()
    h, w = bgr.shape[:2]
    s = min(1.0, max_side / float(max(h, w)))
    img = cv2.resize(bgr, (int(w * s), int(h * s))) if s < 1.0 else bgr
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    t = torch.from_numpy(rgb.transpose(2, 0, 1))

    with torch.no_grad():
        out = model([t])[0]

    dets: List[ObjDet] = []
    for box, lb, sc in zip(out["boxes"].tolist(), out["labels"].tolist(),
                           out["scores"].tolist()):
        if sc < score_thresh:
            continue
        name = cats[lb]
        if name not in _OBJECT_MAP:
            continue
        x1, y1, x2, y2 = (v / s for v in box)  # back to original scale
        dets.append(ObjDet((int(x1), int(y1), int(x2 - x1), int(y2 - y1)),
                           _OBJECT_MAP[name], name, float(sc)))
    return dets

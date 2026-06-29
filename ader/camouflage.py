"""Kamuflaj-tabanli IFF: Turk askeri deseni = DOST sinyali.

Doktrin: Turk kamuflaji giyen personel DOST; taninmayan = (politikaya gore)
DUSMAN veya UNKNOWN. Renk-bandina gore cok daha saglam pozitif tanima.

Temel (baseline) yontem: govde ust bolgesinde COK-TONLU TOPRAK rengi imzasi
(zeytin / haki / kahve / koyu zeytin) + doku kapisi. Duz yesil bir duvar ya da
tek-renk sivil kiyafet ELENIR (cok-band sarti).

DURUST SINIR: HSV baseline'i "Turk-tarzi topraksi cok-tonlu kamuflaj"i
"kamuflaj-olmayan"dan ayirir; muttefik ormanlik kamuflajindan ince ayrim icin
egitilmis bir siniflandirici (CNN) gerekir. Arayuz buna hazirdir: `detect_camouflage`
imzasi sabit kalir, sadece skorlayici degisir.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence, Tuple

import cv2
import numpy as np

from .geometry import BBox

HSVBand = Tuple[Tuple[int, int, int], Tuple[int, int, int]]


@dataclass(frozen=True)
class CamoSignature:
    """Bir kamuflaj deseninin HSV imzasi (OpenCV H:0-179)."""
    name: str
    bands: Tuple[HSVBand, ...]
    min_coverage: float = 0.30       # bandlarin birlesik kapsama orani
    min_bands_present: int = 2       # cok-tonluluk sarti (duz rengi eler)
    band_present_min: float = 0.05   # bir bandin "var" sayilmasi icin esik


# Turk ormanlik (kurtkapani/desen) — topraksi cok-tonlu imza.
TURKISH_WOODLAND = CamoSignature(
    name="TURKISH_WOODLAND",
    bands=(
        ((25, 40, 35), (50, 220, 190)),   # zeytin / yesil
        ((10, 30, 60), (28, 180, 205)),   # haki / ten
        ((5, 50, 25), (22, 220, 135)),    # kahve
        ((28, 22, 16), (55, 170, 100)),   # koyu zeytin
    ),
    min_coverage=0.30,
    min_bands_present=2,
    band_present_min=0.05,
)

# Turk col (desert) varyanti — daha acik ten/haki agirlikli.
TURKISH_DESERT = CamoSignature(
    name="TURKISH_DESERT",
    bands=(
        ((12, 25, 90), (30, 150, 230)),   # acik haki / kum
        ((8, 30, 60), (24, 170, 190)),    # ten
        ((20, 20, 70), (38, 130, 180)),   # soluk zeytin
    ),
    min_coverage=0.32,
    min_bands_present=2,
    band_present_min=0.05,
)

# Varsayilan DOST imza kayit defteri.
FRIENDLY_SIGNATURES: Tuple[CamoSignature, ...] = (TURKISH_WOODLAND, TURKISH_DESERT)


@dataclass(frozen=True)
class CamoResult:
    label: str          # imza adi veya "NONE"
    score: float        # birlesik kapsama 0..1
    bands_present: int
    matched: bool


def _torso_crop(bgr: np.ndarray, bbox: BBox) -> Optional[np.ndarray]:
    x, y, w, h = bbox
    H, W = bgr.shape[:2]
    x1, y1 = max(0, x), max(0, y)
    x2, y2 = min(W, x + w), min(H, y + max(1, int(h * 0.7)))
    if x2 <= x1 or y2 <= y1:
        return None
    return bgr[y1:y2, x1:x2]


def _score_signature(bgr: np.ndarray, bbox: BBox, sig: CamoSignature) -> CamoResult:
    crop = _torso_crop(bgr, bbox)
    if crop is None or crop.size == 0:
        return CamoResult("NONE", 0.0, 0, False)
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    union = np.zeros(hsv.shape[:2], np.uint8)
    bands_present = 0
    px = float(hsv.shape[0] * hsv.shape[1])
    for lo, hi in sig.bands:
        mask = cv2.inRange(hsv, np.array(lo), np.array(hi))
        ratio = float(np.count_nonzero(mask)) / px
        if ratio >= sig.band_present_min:
            bands_present += 1
        union = cv2.bitwise_or(union, mask)
    coverage = float(np.count_nonzero(union)) / px
    matched = coverage >= sig.min_coverage and bands_present >= sig.min_bands_present
    return CamoResult(sig.name, coverage, bands_present, matched)


def detect_camouflage(
    bgr: np.ndarray,
    bbox: BBox,
    signatures: Sequence[CamoSignature] = FRIENDLY_SIGNATURES,
) -> CamoResult:
    """En iyi eslesen kamuflaj imzasini dondur (eslesme yoksa NONE)."""
    best = CamoResult("NONE", 0.0, 0, False)
    for sig in signatures:
        r = _score_signature(bgr, bbox, sig)
        if r.matched and r.score > best.score:
            best = r
        elif not best.matched and r.score > best.score:
            best = CamoResult(r.label, r.score, r.bands_present, False)
    return best


def is_friendly_camouflage(
    bgr: np.ndarray,
    bbox: BBox,
    friendly_names: Sequence[str],
    signatures: Sequence[CamoSignature] = FRIENDLY_SIGNATURES,
) -> bool:
    """bbox icindeki personel DOST kamuflaji giyiyor mu?"""
    sigs = [s for s in signatures if s.name in friendly_names]
    if not sigs:
        return False
    r = detect_camouflage(bgr, bbox, sigs)
    return r.matched and r.label in friendly_names

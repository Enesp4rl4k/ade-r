"""Identification Friend or Foe (IFF) — team-kill onleme katmani.

Dusman tespiti guclu CV ile yapilir; saldiri karari yalnizca HOSTILE hedeflere
uygulanir. Dost tespiti:
  1. Gorev JSON'daki dost bolgeler (koridor toplanma alani)
  2. Renkli isaret (mavi/yesil yelek, kol bandi) — HSV analizi
  3. Bilinmeyen (UNKNOWN) → saldiri icin ek dogrulama gerekir
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np

from . import camouflage
from .detection import ObjDet
from .zones import Zone, zone_at

AFF_FRIEND = "FRIEND"
AFF_HOSTILE = "HOSTILE"
AFF_CIVILIAN = "CIVILIAN"   # muharip olmayan — korunmali, asla otonom hedef degil
AFF_UNKNOWN = "UNKNOWN"


@dataclass
class IFFRules:
    """mission.json -> iff blogu."""
    friendly_zones: List[str] = field(default_factory=lambda: ["koridor"])
    friend_marker_hsv: Tuple[Tuple[int, int, int], Tuple[int, int, int]] = (
        (90, 80, 80), (130, 255, 255))  # yesil/mavi band (OpenCV HSV)
    friend_marker_min_ratio: float = 0.08
    # Kamuflaj-tabanli DOST tanima (renk-bandindan daha saglam pozitif sinyal)
    use_camouflage_iff: bool = True
    friendly_camouflages: List[str] = field(
        default_factory=lambda: ["TURKISH_WOODLAND", "TURKISH_DESERT"])
    # SIVIL KORUMA DOKTRINI: DUSMAN yalnizca POZITIF kanitla atanir (asla elemeyle).
    # Kanit yoksa personel SIVIL (korunmali) kabul edilir; otonom saldiri yapilmaz.
    require_positive_hostile: bool = True
    protect_noncombatants: bool = True
    hostile_zones: List[str] = field(default_factory=list)
    hostile_marker_hsv: Tuple[Tuple[int, int, int], Tuple[int, int, int]] = (
        (0, 120, 90), (10, 255, 255))  # kirmizi dusman nisani (pozitif kanit yer tutucu)
    hostile_marker_min_ratio: float = 0.06
    # Eski/guvensiz: yalnizca require_positive_hostile=False iken gecerli (onerilmez)
    unknown_as_hostile: bool = False
    block_attack_if_friend_in_zone: bool = True
    require_hostile_for_attack: bool = True

    @classmethod
    def from_dict(cls, data: Optional[dict]) -> IFFRules:
        if not data:
            return cls()
        d = cls()
        hsv = data.get("friend_marker_hsv")
        hsv_t = d.friend_marker_hsv
        if hsv and len(hsv) == 2:
            hsv_t = (tuple(hsv[0]), tuple(hsv[1]))
        h_hsv = data.get("hostile_marker_hsv")
        h_hsv_t = d.hostile_marker_hsv
        if h_hsv and len(h_hsv) == 2:
            h_hsv_t = (tuple(h_hsv[0]), tuple(h_hsv[1]))
        return cls(
            friendly_zones=list(data.get("friendly_zones", ["koridor"])),
            friend_marker_hsv=hsv_t,
            friend_marker_min_ratio=float(data.get("friend_marker_min_ratio", 0.08)),
            use_camouflage_iff=bool(data.get("use_camouflage_iff", True)),
            friendly_camouflages=list(
                data.get("friendly_camouflages", d.friendly_camouflages)),
            require_positive_hostile=bool(
                data.get("require_positive_hostile", True)),
            protect_noncombatants=bool(data.get("protect_noncombatants", True)),
            hostile_zones=list(data.get("hostile_zones", [])),
            hostile_marker_hsv=h_hsv_t,
            hostile_marker_min_ratio=float(data.get("hostile_marker_min_ratio", 0.06)),
            unknown_as_hostile=bool(data.get("unknown_as_hostile", False)),
            block_attack_if_friend_in_zone=bool(
                data.get("block_attack_if_friend_in_zone", True)),
            require_hostile_for_attack=bool(data.get("require_hostile_for_attack", True)),
        )


def _marker_ratio_in_bbox(bgr: np.ndarray, bbox: Tuple[int, int, int, int],
                          hsv_range: Tuple[Tuple[int, int, int], Tuple[int, int, int]],
                          ) -> float:
    """Ust govde bolgesinde dost renk orani (kol bandi / yelek)."""
    x, y, w, h = bbox
    H, W = bgr.shape[:2]
    x1 = max(0, x)
    y1 = max(0, y)
    x2 = min(W, x + w)
    y2 = min(H, y + int(h * 0.55))
    if x2 <= x1 or y2 <= y1:
        return 0.0
    crop = bgr[y1:y2, x1:x2]
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    lo, hi = np.array(hsv_range[0]), np.array(hsv_range[1])
    mask = cv2.inRange(hsv, lo, hi)
    return float(np.count_nonzero(mask)) / float(mask.size)


def classify_detection(
    det: ObjDet,
    bgr: Optional[np.ndarray],
    rules: IFFRules,
    zones: Sequence[Zone],
    world_xy: Optional[Tuple[float, float]] = None,
) -> str:
    """Tek tespit icin IFF sinifi."""
    # --- 1. POZITIF DOST tanima ---
    if world_xy is not None:
        z = zone_at(list(zones), world_xy[0], world_xy[1])
        if z and z.zone_id in rules.friendly_zones and det.cls == "PERSONNEL":
            return AFF_FRIEND
    if (rules.use_camouflage_iff and bgr is not None and det.cls == "PERSONNEL"
            and camouflage.is_friendly_camouflage(
                bgr, det.bbox, rules.friendly_camouflages)):
        return AFF_FRIEND
    if bgr is not None and det.cls == "PERSONNEL":
        if _marker_ratio_in_bbox(
                bgr, det.bbox, rules.friend_marker_hsv) >= rules.friend_marker_min_ratio:
            return AFF_FRIEND

    # --- 2. POZITIF DUSMAN kaniti (asla elemeyle degil) ---
    positive_hostile = False
    if world_xy is not None and det.cls in ("PERSONNEL", "VEHICLE"):
        zh = zone_at(list(zones), world_xy[0], world_xy[1])
        if zh and zh.zone_id in rules.hostile_zones:
            positive_hostile = True
    if (not positive_hostile and bgr is not None and det.cls in ("PERSONNEL", "VEHICLE")
            and _marker_ratio_in_bbox(bgr, det.bbox, rules.hostile_marker_hsv)
            >= rules.hostile_marker_min_ratio):
        positive_hostile = True
    if positive_hostile:
        return AFF_HOSTILE

    # --- 3. Pozitif kanit YOK: SIVIL KORUMA (otonom saldiri yasak) ---
    if rules.require_positive_hostile:
        if det.cls == "PERSONNEL" and rules.protect_noncombatants:
            return AFF_CIVILIAN          # muharip olmayan — korunur
        return AFF_UNKNOWN               # arac/belirsiz — yine korunur
    # Eski/guvensiz doktrin (yalnizca pozitif-kanit kapaliyken):
    if rules.unknown_as_hostile and det.cls in ("PERSONNEL", "VEHICLE"):
        return AFF_HOSTILE
    return AFF_UNKNOWN


def classify_batch(
    detections: List[ObjDet],
    bgr: Optional[np.ndarray],
    rules: IFFRules,
    zones: Sequence[Zone],
    world_positions: Optional[Dict[int, Tuple[float, float]]] = None,
) -> List[ObjDet]:
    """Tum tespitlere affiliation ata (yeni ObjDet kopyalari)."""
    out: List[ObjDet] = []
    for i, d in enumerate(detections):
        wp = (world_positions or {}).get(i)
        aff = classify_detection(d, bgr, rules, zones, wp)
        out.append(ObjDet(
            d.bbox, d.cls, d.coco, d.score,
            affiliation=aff, track_id=d.track_id))
    return out


def resolve_unknown_to_hostile(
    detections: List[ObjDet],
    min_score: float = 0.55,
    min_track_hits: int = 3,
    track_hits: Optional[Dict[int, int]] = None,
    *,
    enabled: bool = True,
) -> List[ObjDet]:
    """UNKNOWN personel → yuksek guven + takip sonrasi HOSTILE.

    SIVIL KORUMA: `enabled=False` ise (pozitif-kanit doktrini) bu otomatik
    tirmanma KAPALIDIR — elemeyle DUSMAN atanmaz, liste degismeden doner.
    """
    if not enabled:
        return list(detections)
    hits = track_hits or {}
    resolved: List[ObjDet] = []
    for d in detections:
        aff = d.affiliation
        if aff == AFF_UNKNOWN and d.cls == "PERSONNEL":
            tid = d.track_id if d.track_id is not None else -1
            h = hits.get(tid, 1)
            if d.score >= min_score and h >= min_track_hits:
                aff = AFF_HOSTILE
        resolved.append(ObjDet(
            d.bbox, d.cls, d.coco, d.score,
            affiliation=aff, track_id=d.track_id))
    return resolved


@dataclass
class IFFSummary:
    personnel_friend: int = 0
    personnel_hostile: int = 0
    personnel_civilian: int = 0
    personnel_unknown: int = 0
    vehicle_friend: int = 0
    vehicle_hostile: int = 0
    vehicle_unknown: int = 0
    team_kill_risk: bool = False
    civilian_present: bool = False
    attack_permitted: bool = True
    warnings: List[str] = field(default_factory=list)

    @property
    def hostile_personnel(self) -> int:
        return self.personnel_hostile

    @property
    def friendly_personnel(self) -> int:
        return self.personnel_friend

    @property
    def protected_present(self) -> bool:
        """DOST veya SIVIL — saldiri kisitlanir."""
        return self.personnel_friend > 0 or self.personnel_civilian > 0


def summarize_iff(detections: Sequence[ObjDet], rules: IFFRules) -> IFFSummary:
    s = IFFSummary()
    for d in detections:
        if d.cls == "PERSONNEL":
            if d.affiliation == AFF_FRIEND:
                s.personnel_friend += 1
            elif d.affiliation == AFF_HOSTILE:
                s.personnel_hostile += 1
            elif d.affiliation == AFF_CIVILIAN:
                s.personnel_civilian += 1
            else:
                s.personnel_unknown += 1
        elif d.cls == "VEHICLE":
            if d.affiliation == AFF_FRIEND:
                s.vehicle_friend += 1
            elif d.affiliation == AFF_HOSTILE:
                s.vehicle_hostile += 1
            else:
                s.vehicle_unknown += 1

    if s.personnel_friend > 0:
        s.team_kill_risk = True
        s.warnings.append(
            f"DOST personel tespit: {s.personnel_friend} — saldiri kisitlandi")
    if s.personnel_civilian > 0:
        s.civilian_present = True
        s.warnings.append(
            f"SIVIL tespit: {s.personnel_civilian} — muharip degil, korunmali")

    # Saldiri yalnizca POZITIF dogrulanmis DUSMAN varken VE korunmali kimse yokken
    if rules.require_hostile_for_attack and s.personnel_hostile == 0:
        s.attack_permitted = False
        if s.personnel_unknown or s.personnel_civilian:
            s.warnings.append(
                "Saldiri bekletildi: pozitif DUSMAN dogrulamasi yok")
    if s.protected_present and rules.block_attack_if_friend_in_zone:
        s.attack_permitted = False

    return s


def engagement_personnel_counts(
    detections: Sequence[ObjDet],
    rules: IFFRules,
    track_hits: Optional[Dict[int, int]] = None,
) -> Tuple[int, int, int]:
    """hostile, friend, unknown personel sayimi (saldiri karari icin)."""
    resolved = resolve_unknown_to_hostile(list(detections), track_hits=track_hits)
    h = f = u = 0
    for d in resolved:
        if d.cls != "PERSONNEL":
            continue
        if d.affiliation == AFF_HOSTILE:
            h += 1
        elif d.affiliation == AFF_FRIEND:
            f += 1
        else:
            u += 1
    return h, f, u

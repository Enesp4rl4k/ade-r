"""Per-zone occupancy fusion from camera detections + RF sensing."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List

from .coords import bbox_centroid
from .detection import ObjDet
from .wifi_sensing import ZoneRF
from .zones import Zone


@dataclass
class ZoneOccupancy:
    zone_id: str
    name: str
    camera_personnel: int = 0
    camera_vehicles: int = 0
    camera_hostile_personnel: int = 0
    camera_friendly_personnel: int = 0
    camera_civilian_personnel: int = 0
    camera_hostile_vehicles: int = 0
    rf_devices: int = 0
    rf_motion: bool = False
    confidence: float = 0.0
    team_kill_risk: bool = False

    @property
    def protected_personnel(self) -> int:
        """DOST + SIVIL — bolgede varsa otonom saldiri yapilmaz."""
        return self.camera_friendly_personnel + self.camera_civilian_personnel

    @property
    def summary(self) -> str:
        parts = []
        if self.camera_hostile_personnel:
            parts.append(f"{self.camera_hostile_personnel} DUSMAN (cam)")
        if self.camera_friendly_personnel:
            parts.append(f"{self.camera_friendly_personnel} DOST (cam)")
        if self.camera_civilian_personnel:
            parts.append(f"{self.camera_civilian_personnel} SIVIL (cam)")
        if (self.camera_personnel and not self.camera_hostile_personnel
                and not self.camera_friendly_personnel
                and not self.camera_civilian_personnel):
            parts.append(f"{self.camera_personnel} PERSONNEL (cam)")
        if self.camera_hostile_vehicles:
            parts.append(f"{self.camera_hostile_vehicles} ARAC-DUSMAN (cam)")
        elif self.camera_vehicles:
            parts.append(f"{self.camera_vehicles} VEHICLE (cam)")
        if self.rf_devices:
            parts.append(f"{self.rf_devices} cihaz (RF)")
        if self.rf_motion:
            parts.append("hareket (RF)")
        if self.team_kill_risk:
            parts.append("! TEAM-KILL RISKI")
        if self.camera_civilian_personnel:
            parts.append("! SIVIL VAR (korunmali)")
        return ", ".join(parts) if parts else "boş"


def aggregate(
    zones: List[Zone],
    detections: Iterable[ObjDet],
    rf: Dict[str, ZoneRF],
) -> List[ZoneOccupancy]:
    """Fuse camera detections and RF data into per-zone occupancy records."""
    counts: Dict[str, ZoneOccupancy] = {
        z.zone_id: ZoneOccupancy(z.zone_id, z.name) for z in zones
    }
    for d in detections:
        cx, cy = bbox_centroid(d.bbox)
        for z in zones:
            if not z.contains(cx, cy):
                continue
            occ = counts[z.zone_id]
            if d.cls == "PERSONNEL":
                occ.camera_personnel += 1
                if d.affiliation == "HOSTILE":
                    occ.camera_hostile_personnel += 1
                elif d.affiliation == "FRIEND":
                    occ.camera_friendly_personnel += 1
                    occ.team_kill_risk = True
                elif d.affiliation == "CIVILIAN":
                    occ.camera_civilian_personnel += 1
            elif d.cls == "VEHICLE":
                occ.camera_vehicles += 1
                if d.affiliation == "HOSTILE":   # yalnizca POZITIF dusman
                    occ.camera_hostile_vehicles += 1

    for z in zones:
        occ = counts[z.zone_id]
        rf_z = rf.get(z.zone_id)
        if rf_z:
            occ.rf_devices = rf_z.device_count
            occ.rf_motion = rf_z.motion
        cam = occ.camera_personnel + occ.camera_vehicles
        if cam and occ.rf_devices:
            occ.confidence = 0.88
        elif cam or occ.rf_devices:
            occ.confidence = 0.75 if cam else 0.70
        elif occ.rf_motion:
            occ.confidence = 0.55
        else:
            occ.confidence = 0.90

    return list(counts.values())

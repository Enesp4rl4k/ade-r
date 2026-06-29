"""Mission integrity and adversary detection (blue team).

- Signed mission JSON (HMAC) blocks tampered task injection.
- Anomaly rules flag RF spoofing, ghost detections, trust conflicts.
"""
from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from .detection import ObjDet
from .occupancy import ZoneOccupancy
from .wifi_sensing import ZoneRF

_DEFAULT_KEY = "karga-dev-mission-key-change-me"


def _key() -> bytes:
    return os.environ.get("KARGA_MISSION_KEY", _DEFAULT_KEY).encode("utf-8")


def sign_mission_file(mission_path: str | Path) -> Path:
    """Write mission.sig (HMAC-SHA256) next to mission JSON."""
    path = Path(mission_path)
    digest = hmac.new(_key(), path.read_bytes(), hashlib.sha256).hexdigest()
    sig_path = path.with_suffix(path.suffix + ".sig")
    sig_path.write_text(digest, encoding="utf-8")
    return sig_path


def verify_mission_file(mission_path: str | Path) -> bool:
    path = Path(mission_path)
    sig_path = path.with_suffix(path.suffix + ".sig")
    if not sig_path.exists():
        return False
    expected = sig_path.read_text(encoding="utf-8").strip()
    actual = hmac.new(_key(), path.read_bytes(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, actual)


@dataclass
class SecurityAlert:
    code: str
    severity: str
    message: str
    zone_id: Optional[str] = None


@dataclass
class SecurityReport:
    mission_verified: bool
    alerts: List[SecurityAlert] = field(default_factory=list)

    @property
    def attack_blocked(self) -> bool:
        return any(a.severity == "HIGH" for a in self.alerts)

    def to_text(self) -> str:
        lines = [
            f"Mission imza: {'OK' if self.mission_verified else 'FAIL'}",
            f"Uyarilar: {len(self.alerts)}",
        ]
        for a in self.alerts:
            lines.append(f"  [{a.severity:6s}] {a.code}: {a.message}")
        return "\n".join(lines)


MAX_RF_DEVICES_PER_ZONE = 12
RF_ONLY_HIGH_COUNT = 8


def analyze_occupancy(
    zones_occ: List[ZoneOccupancy],
    rf: Dict[str, ZoneRF],
    detections: List[ObjDet],
    *,
    mission_verified: bool = True,
) -> SecurityReport:
    alerts: List[SecurityAlert] = []

    if not mission_verified:
        alerts.append(SecurityAlert(
            "MISSION_TAMPER", "HIGH",
            "Gorev dosyasi imzasiz veya bozuk — calistirma reddedilmeli"))

    for occ in zones_occ:
        rf_z = rf.get(occ.zone_id)
        if rf_z and rf_z.device_count > MAX_RF_DEVICES_PER_ZONE:
            alerts.append(SecurityAlert(
                "RF_SPOOF", "HIGH",
                f"Anormal cihaz sayisi ({rf_z.device_count}) — RF sahteciligi suphesi",
                occ.zone_id))

        if (occ.rf_devices >= RF_ONLY_HIGH_COUNT
                and occ.camera_personnel == 0
                and occ.camera_vehicles == 0
                and occ.zone_id != "oda_B"):
            alerts.append(SecurityAlert(
                "RF_ONLY_ANOMALY", "MEDIUM",
                "Yuksek RF doluluk, kamera dogrulamasi yok",
                occ.zone_id))

    koridor = next((o for o in zones_occ if o.zone_id == "koridor"), None)
    if koridor and koridor.camera_personnel >= 3:
        alerts.append(SecurityAlert(
            "GHOST_PERSONNEL", "HIGH",
            "Koridorda yogun personel tespiti — sahte CV suphesi",
            "koridor"))

    return SecurityReport(mission_verified=mission_verified, alerts=alerts)

"""WiFi / RF sensing layer (simulated for now; ESP32 feed later)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import numpy as np

from .zones import Zone


@dataclass
class ZoneRF:
    zone_id: str
    device_count: int
    motion: bool
    rssi_peak_db: float


def simulate_zone_rf(zones: List[Zone], seed: int = 0) -> Dict[str, ZoneRF]:
    """Simulate per-zone device counts and motion for the clearance demo.

    oda_B is configured as camera-occluded but RF-active (phones + movement).
    """
    rng = np.random.default_rng(seed)
    out: Dict[str, ZoneRF] = {}
    for z in zones:
        if z.zone_id == "oda_B":
            out[z.zone_id] = ZoneRF(z.zone_id, 3, True, -42.0)
        elif z.zone_id == "oda_A":
            out[z.zone_id] = ZoneRF(z.zone_id, 1, False, -55.0)
        else:
            n = int(rng.integers(0, 2))
            out[z.zone_id] = ZoneRF(z.zone_id, n, False, -60.0 - float(rng.uniform(0, 8)))
    return out

"""Offline mission plans (JSON) — ROE and IFF policy."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

Point = Tuple[float, float]


@dataclass
class MissionSpec:
    id: str = "bina-demo"
    zones: List[str] = field(default_factory=lambda: ["koridor", "oda_A", "oda_B"])
    map_size: int = 900
    seed: int = 0
    fov: int = 220
    explore_coverage_pct: float = 32.0
    explore_steps: int = 40
    on_link_loss: str = "CONTINUE_THEN_RTL"
    engagement: dict = field(default_factory=dict)
    iff: dict = field(default_factory=dict)
    security: dict = field(default_factory=dict)

    @classmethod
    def load(cls, path: str | Path) -> MissionSpec:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            id=data.get("id", "mission"),
            zones=list(data.get("zones", [])),
            map_size=int(data.get("map_size", 900)),
            seed=int(data.get("seed", 0)),
            fov=int(data.get("fov", 220)),
            explore_coverage_pct=float(data.get("explore_coverage_pct", 32.0)),
            explore_steps=int(data.get("explore_steps", 40)),
            on_link_loss=str(data.get("on_link_loss", "CONTINUE_THEN_RTL")),
            engagement=dict(data.get("engagement", {})),
            iff=dict(data.get("iff", {})),
            security=dict(data.get("security", {})),
        )

    def save(self, path: str | Path) -> None:
        payload = {
            "id": self.id,
            "zones": self.zones,
            "map_size": self.map_size,
            "seed": self.seed,
            "fov": self.fov,
            "explore_coverage_pct": self.explore_coverage_pct,
            "explore_steps": self.explore_steps,
            "on_link_loss": self.on_link_loss,
            "engagement": self.engagement,
            "iff": self.iff,
            "security": self.security,
        }
        Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @classmethod
    def default_clearance(cls) -> MissionSpec:
        return cls()

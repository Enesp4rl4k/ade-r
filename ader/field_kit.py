"""Saha ciktilari — web sunucusu yok, dosya tabanli operator kiti."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import List

import cv2

from .pipeline import DecisionResult

DEFAULT_OUTPUT_DIR = Path("outputs")


@dataclass
class FieldSnapshot:
    timestamp: str
    mission_id: str
    comms_policy: str
    explore_coverage_pct: float
    zones: List[dict]
    mission_phase: str = ""
    alerts: List[str] = field(default_factory=list)
    tactical_timeline: List[str] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)

    def to_text(self) -> str:
        lines = [
            f"ADE-R SAHA DURUMU  {self.timestamp}",
            f"Gorev: {self.mission_id}  |  Kesif: %{self.explore_coverage_pct:.0f}",
            f"Faz: {self.mission_phase or '-'}  |  Comms: {self.comms_policy}",
            "",
            "ODA / BOLGE (postur):",
        ]
        for z in self.zones:
            post = z.get("posture", "")
            post_s = f"  [{post}]" if post else ""
            lines.append(f"  [{z['id']:8s}]  {z['summary']}{post_s}")
            if z.get("actions"):
                lines.append(f"             -> {' | '.join(z['actions'])}")
        if self.tactical_timeline:
            lines.append("")
            lines.append("AKSIYON ZAMAN CIZELGESI:")
            for t in self.tactical_timeline:
                lines.append(f"  {t}")
        if self.alerts:
            lines.append("")
            lines.append("UYARILAR:")
            for a in self.alerts:
                lines.append(f"  ! {a}")
        lines.append("")
        lines.append(f"Harita: {DEFAULT_OUTPUT_DIR / 'map.png'}")
        return "\n".join(lines)


def snapshot_from_result(result: DecisionResult, comms_policy: str = "") -> FieldSnapshot:
    zones_out = []
    alerts: List[str] = []
    for sa in result.security_report.alerts:
        if sa.severity in ("HIGH", "MEDIUM"):
            alerts.append(f"[{sa.code}] {sa.message}")
    for occ in result.zone_occupancy:
        eng = next(
            (e for e in result.engagement_plan.engagements if e.zone_id == occ.zone_id),
            None)
        zrow = {
            "id": occ.zone_id,
            "name": occ.name,
            "summary": occ.summary,
            "confidence": round(occ.confidence, 2),
        }
        if eng and eng.discovered:
            zrow["posture"] = eng.posture.value
            zrow["threat"] = eng.threat.value
            zrow["actions"] = eng.actions
            zrow["rationale"] = eng.rationale
        zones_out.append(zrow)
        if occ.team_kill_risk:
            alerts.append(f"TEAM-KILL RISKI: {occ.zone_id}")
        if occ.zone_id == "oda_B" and occ.rf_devices and not occ.camera_hostile_personnel:
            alerts.append("Oda B: kamera gormuyor, RF doluluk/hareket var")

    timeline = list(result.engagement_plan.timeline)
    return FieldSnapshot(
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        mission_id=result.mission_id,
        comms_policy=comms_policy,
        explore_coverage_pct=float(result.metrics.get("explore_coverage_pct", 0)),
        mission_phase=result.metrics.get("mission_phase", ""),
        zones=zones_out,
        alerts=alerts,
        tactical_timeline=timeline,
        metrics=dict(result.metrics),
    )


def save_artifacts(result: DecisionResult, snapshot: FieldSnapshot,
                   out_dir: Path | str = DEFAULT_OUTPUT_DIR) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "status.txt").write_text(snapshot.to_text(), encoding="utf-8")
    (out / "latest.json").write_text(
        json.dumps(asdict(snapshot), indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "tactical.txt").write_text(
        result.engagement_plan.to_text(), encoding="utf-8")
    (out / "security.txt").write_text(
        result.security_report.to_text(), encoding="utf-8")
    result.blackbox.save(str(out / "blackbox.jsonl"))
    (out / "blackbox_summary.txt").write_text(
        result.blackbox.summary(), encoding="utf-8")
    cv2.imwrite(str(out / "map.png"), result.tactical_map)
    return out


def print_status(snapshot: FieldSnapshot) -> None:
    text = snapshot.to_text()
    try:
        print(text)
    except UnicodeEncodeError:
        print(text.encode("ascii", errors="replace").decode("ascii"))


def open_map(out_dir: Path | str = DEFAULT_OUTPUT_DIR) -> bool:
    path = Path(out_dir) / "map.png"
    if not path.exists():
        return False
    try:
        os.startfile(path)  # type: ignore[attr-defined]
        return True
    except AttributeError:
        import subprocess
        import sys
        if sys.platform == "darwin":
            subprocess.run(["open", str(path)], check=False)
        else:
            subprocess.run(["xdg-open", str(path)], check=False)
        return True

"""Kara kutu: her emniyet-kritik karari yapilandirilmis kayda gecirir.

Sahada/simde IFF, engagement ve ucus kararlarini zaman damgali JSONL olarak
saklar. Olay sonrasi inceleme (after-action review) ve emniyet denetimi icin.
Disa bagimlilik yok.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class BlackBox:
    mission_id: str = "bina-demo"
    events: List[dict] = field(default_factory=list)
    _seq: int = 0
    _t0: float = field(default_factory=time.time)

    def record(self, kind: str, **fields) -> dict:
        self._seq += 1
        evt = {
            "seq": self._seq,
            "t": round(time.time() - self._t0, 3),
            "kind": kind,
            **fields,
        }
        self.events.append(evt)
        return evt

    # --- alan-spesifik yardimcilar ---
    def record_iff(self, summary) -> None:
        self.record(
            "IFF",
            friend=summary.personnel_friend,
            hostile=summary.personnel_hostile,
            civilian=summary.personnel_civilian,
            unknown=summary.personnel_unknown,
            team_kill_risk=summary.team_kill_risk,
            civilian_present=summary.civilian_present,
            attack_permitted=summary.attack_permitted,
            warnings=list(summary.warnings),
        )

    def record_engagement(self, plan) -> None:
        for e in plan.engagements:
            if not e.discovered:
                continue
            self.record(
                "ENGAGEMENT",
                zone=e.zone_id,
                posture=e.posture.value,
                threat=e.threat.value,
                actions=e.actions,
                effector="EFECTOR_MUDAHALE" in e.actions,
                operator_gated="OPERATOR_ONAYI" in e.actions,
            )

    def record_flight(self, flight_log) -> None:
        self.record(
            "FLIGHT",
            completed=flight_log.completed,
            landed=flight_log.landed,
            min_battery_pct=flight_log.min_battery_pct,
            duration_s=flight_log.total_time_s,
            violations=list(flight_log.safety_violations),
        )

    # --- serilestirme ---
    def to_jsonl(self) -> str:
        return "\n".join(json.dumps(e, ensure_ascii=False) for e in self.events)

    def save(self, path: str) -> int:
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.to_jsonl())
        return len(self.events)

    def safety_audit(self) -> List[str]:
        """Otonom efektorun operator onayindan GECMEDEN tetiklendigi kayitlari bul."""
        flagged: List[str] = []
        for e in self.events:
            if e.get("kind") == "ENGAGEMENT" and e.get("effector") and not e.get("operator_gated"):
                flagged.append(
                    f"seq {e['seq']} zone {e.get('zone')}: efektor operator onayisiz!")
        return flagged

    def summary(self) -> str:
        kinds: dict = {}
        for e in self.events:
            kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
        audit = self.safety_audit()
        line = "  ".join(f"{k}={v}" for k, v in sorted(kinds.items()))
        out = [f"KARA KUTU [{self.mission_id}]  {len(self.events)} kayit  {line}"]
        if audit:
            out.append("  ! EMNIYET DENETIMI:")
            out += [f"    {a}" for a in audit]
        else:
            out.append("  emniyet denetimi: temiz (onaysiz efektor yok)")
        return "\n".join(out)

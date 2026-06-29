"""Saha taktik modu: kesif sonrasi bolge basina SALDIRI / SAVUNMA karari.

Supports multi-phase engagements (e.g. blind room: SAVUNMA → SALDIRI).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Sequence, Tuple

from .occupancy import ZoneOccupancy
from .zones import Zone, zone_at

Point = Tuple[float, float]


class MissionPhase(str, Enum):
    KESIF = "KESIF"
    TESPIT = "TESPIT"
    AKSİYON = "AKSIYON"
    TAMAMLANDI = "TAMAMLANDI"


class TacticalPosture(str, Enum):
    SALDIRI = "SALDIRI"
    SAVUNMA = "SAVUNMA"
    TEMIZ = "TEMIZ"
    BEKLE = "BEKLE"


class ThreatLevel(str, Enum):
    YOK = "YOK"
    DUSUK = "DUSUK"
    ORTA = "ORTA"
    YUKSEK = "YUKSEK"


class DiscoveryMethod(str, Enum):
    KESIF = "KESIF"
    KAMERA = "KAMERA"
    RF = "RF"
    FUZYON = "FUZYON"


@dataclass(frozen=True)
class EngagementRules:
    attack_personnel_min: int = 1
    attack_rf_motion_min_devices: int = 2
    defend_on_blind_rf: bool = True
    secure_corridor: bool = True
    explore_coverage_for_rf_discovery: float = 0.25
    two_phase_blind_room: bool = True
    blind_room_phase2_hold_s: float = 30.0

    @classmethod
    def from_dict(cls, data: Optional[dict]) -> EngagementRules:
        if not data:
            return cls()
        return cls(
            attack_personnel_min=int(data.get("attack_personnel_min", 1)),
            attack_rf_motion_min_devices=int(data.get("attack_rf_motion_min_devices", 2)),
            defend_on_blind_rf=bool(data.get("defend_on_blind_rf", True)),
            secure_corridor=bool(data.get("secure_corridor", True)),
            explore_coverage_for_rf_discovery=float(
                data.get("explore_coverage_for_rf_discovery", 0.25)),
            two_phase_blind_room=bool(data.get("two_phase_blind_room", True)),
            blind_room_phase2_hold_s=float(data.get("blind_room_phase2_hold_s", 30.0)),
        )


@dataclass(frozen=True)
class ZoneDiscovery:
    zone_id: str
    step: int
    method: DiscoveryMethod
    note: str


@dataclass(frozen=True)
class EngagementPhaseStep:
    """Single operational phase within a zone (ordered)."""
    index: int
    posture: TacticalPosture
    actions: Tuple[str, ...]
    rationale: str
    duration_s: float = 0.0

    @property
    def action_list(self) -> List[str]:
        return list(self.actions)


@dataclass
class ZoneEngagement:
    zone_id: str
    name: str
    discovered: bool
    discovery: Optional[ZoneDiscovery]
    threat: ThreatLevel
    phases: List[EngagementPhaseStep] = field(default_factory=list)

    @property
    def posture(self) -> TacticalPosture:
        if not self.phases:
            return TacticalPosture.BEKLE
        return self.phases[-1].posture

    @property
    def actions(self) -> List[str]:
        return [a for p in self.phases for a in p.actions]

    @property
    def rationale(self) -> str:
        if not self.phases:
            return ""
        return " | ".join(p.rationale for p in self.phases)


@dataclass
class EngagementPlan:
    phase: MissionPhase
    discoveries: List[ZoneDiscovery] = field(default_factory=list)
    engagements: List[ZoneEngagement] = field(default_factory=list)
    timeline: List[str] = field(default_factory=list)

    def to_text(self) -> str:
        lines = [f"Gorev fazı: {self.phase.value}", "", "KESIF / TESPIT:"]
        for d in self.discoveries:
            lines.append(
                f"  adim {d.step:3d}  [{d.method.value:6s}]  {d.zone_id}: {d.note}")
        lines.append("")
        lines.append("SAHA POSTURU:")
        for e in self.engagements:
            if not e.discovered:
                lines.append(f"  {e.name:20s}  (henuz kesfedilmedi)")
                continue
            for p in e.phases:
                acts = " -> ".join(p.actions)
                dur = f" ({p.duration_s:.0f}s)" if p.duration_s else ""
                lines.append(
                    f"  {e.name:20s}  F{p.index} {p.posture.value:8s}{dur}  "
                    f"tehdit={e.threat.value}")
                lines.append(f"    {p.rationale}")
                lines.append(f"    aksiyon: {acts}")
        if self.timeline:
            lines.extend(["", "ZAMAN CIZELGESI:", *[f"  {t}" for t in self.timeline]])
        return "\n".join(lines)


def assess_threat(occ: ZoneOccupancy) -> ThreatLevel:
    score = 0
    hostile_p = occ.camera_hostile_personnel
    if hostile_p >= 2:
        score += 4
    elif hostile_p == 1:
        score += 2
    elif (occ.camera_personnel and not occ.camera_friendly_personnel
          and not occ.camera_civilian_personnel):
        score += 1
    if occ.camera_hostile_vehicles:
        score += 3
    elif occ.camera_vehicles:
        score += 2
    if occ.rf_motion and occ.rf_devices >= 2:
        score += 2
    if occ.rf_devices >= 3 and occ.camera_hostile_personnel == 0:
        score += 2
    if score >= 5:
        return ThreatLevel.YUKSEK
    if score >= 3:
        return ThreatLevel.ORTA
    if score >= 1:
        return ThreatLevel.DUSUK
    return ThreatLevel.YOK


def _phase(
    index: int,
    posture: TacticalPosture,
    actions: Sequence[str],
    rationale: str,
    duration_s: float = 0.0,
) -> EngagementPhaseStep:
    return EngagementPhaseStep(
        index=index,
        posture=posture,
        actions=tuple(actions),
        rationale=rationale,
        duration_s=duration_s,
    )


def _resolve_phases(
    zone_id: str,
    occ: ZoneOccupancy,
    threat: ThreatLevel,
    rules: EngagementRules,
) -> List[EngagementPhaseStep]:
    empty = (
        not occ.camera_personnel
        and not occ.camera_vehicles
        and not occ.rf_devices
        and not occ.rf_motion
    )
    if empty:
        return [_phase(1, TacticalPosture.TEMIZ,
                         ("TEMIZ_ISARET", "DEVRIYE_BITIR"),
                         "Bolge bos — temiz")]

    if zone_id == "koridor" and rules.secure_corridor:
        actions = (
            ("KORIDOR_KILITLE", "POZISYON_AL", "UYARI_YAYINLA")
            if threat in (ThreatLevel.YUKSEK, ThreatLevel.ORTA)
            else ("KORIDOR_DEVRIYE", "GIRIS_KONTROL")
        )
        return [_phase(1, TacticalPosture.SAVUNMA, actions,
                       "Ana gecis korunuyor")]

    # Korunmali kimse (DOST veya SIVIL) varsa otonom saldiri YASAK.
    if occ.protected_personnel:
        if occ.camera_friendly_personnel and occ.camera_civilian_personnel:
            actions = ("TEAM_KILL_ONLE", "SIVIL_KORU", "GOZLEM", "OPERATOR_ONAYI")
            reason = (f"Dost ({occ.camera_friendly_personnel}) + "
                      f"sivil ({occ.camera_civilian_personnel}) — saldiri yasak")
        elif occ.camera_friendly_personnel:
            actions = ("TEAM_KILL_ONLE", "GOZLEM", "OPERATOR_ONAYI")
            reason = f"Dost personel ({occ.camera_friendly_personnel}) — saldiri yasak"
        else:
            actions = ("SIVIL_KORU", "GOZLEM", "OPERATOR_ONAYI")
            reason = (f"Sivil ({occ.camera_civilian_personnel}) — muharip degil, "
                      "saldiri yasak")
        return [_phase(1, TacticalPosture.SAVUNMA, actions, reason, duration_s=120.0)]

    visible_hostile = occ.camera_hostile_personnel >= rules.attack_personnel_min
    blind_rf = (
        occ.camera_hostile_personnel == 0
        and occ.camera_friendly_personnel == 0
        and occ.rf_motion
        and occ.rf_devices >= rules.attack_rf_motion_min_devices
    )

    if visible_hostile and threat in (ThreatLevel.YUKSEK, ThreatLevel.ORTA):
        return [_phase(
            1, TacticalPosture.SALDIRI,
            ("HEDEF_ISARETLE", "YAKLASMA", "OPERATOR_ONAYI",
             "EFECTOR_MUDAHALE", "SONRASI_TEMIZLE"),
            f"{occ.camera_hostile_personnel} dusman personel — "
            "operator onayi sonrasi mudahale",
        )]

    if blind_rf and rules.defend_on_blind_rf and rules.two_phase_blind_room:
        hold = rules.blind_room_phase2_hold_s
        return [
            _phase(
                1, TacticalPosture.SAVUNMA,
                ("KORIDOR_KILITLE", "RF_IZLE", "KAPIDA_BEKLE"),
                "Kor oda: RF hareket — once savunma",
                duration_s=hold,
            ),
            _phase(
                2, TacticalPosture.SALDIRI,
                ("RF_YONLENDIRME", "KAPIDAN_GIRIS", "OPERATOR_ONAYI",
                 "EFECTOR_MUDAHALE"),
                f"RF dogrulandi ({hold:.0f}s) — operator onayi sonrasi mudahale",
            ),
        ]

    if blind_rf:
        # Iki-fazli dogrulama kapali: gorunmeyen odaya otonom saldiri yok.
        # Savunma postursunde tut, RF izle, operator karari bekle.
        return [_phase(
            1, TacticalPosture.SAVUNMA,
            ("KORIDOR_KILITLE", "RF_IZLE", "KAPIDA_BEKLE", "OPERATOR_ONAYI"),
            "Kor oda: gorsel dogrulama yok — savunma + operator karari",
        )]

    if occ.rf_devices and occ.camera_hostile_personnel == 0:
        return [_phase(
            1, TacticalPosture.SAVUNMA,
            ("CEVRE_EMNIYET", "RF_IZLE", "TAKVIM_BEKLE"),
            "RF doluluk, gorsel dogrulama yok",
        )]

    if threat == ThreatLevel.DUSUK:
        return [_phase(1, TacticalPosture.SAVUNMA, ("POZISYON_AL", "GOZLEM"),
                       "Dusuk tehdit")]

    return [_phase(1, TacticalPosture.BEKLE, ("GOZLEM",),
                   "Belirsiz — operator onayi")]


def discover_zones(
    zones: Sequence[Zone],
    zone_occ: Sequence[ZoneOccupancy],
    survey_centers: Sequence[Point],
    explore_coverage: float,
    explore_steps: int,
    rules: EngagementRules,
) -> List[ZoneDiscovery]:
    occ_by_id = {o.zone_id: o for o in zone_occ}
    found: List[ZoneDiscovery] = []
    seen: set[str] = set()

    if any(z.zone_id == "koridor" for z in zones):
        found.append(ZoneDiscovery("koridor", 0, DiscoveryMethod.KESIF, "Giris / ana gecis"))
        seen.add("koridor")

    for i, (cx, cy) in enumerate(survey_centers):
        z = zone_at(list(zones), cx, cy)
        if z and z.zone_id not in seen:
            found.append(ZoneDiscovery(
                z.zone_id, i + 1, DiscoveryMethod.KAMERA,
                f"Survey FOV ({z.name})"))
            seen.add(z.zone_id)

    oda_a = occ_by_id.get("oda_A")
    if oda_a and oda_a.camera_personnel and "oda_A" not in seen:
        found.append(ZoneDiscovery(
            "oda_A", max(1, len(survey_centers) // 2), DiscoveryMethod.FUZYON,
            f"Kamera: {oda_a.camera_personnel} personel"))
        seen.add("oda_A")

    oda_b = occ_by_id.get("oda_B")
    if (oda_b and oda_b.rf_devices
            and explore_coverage >= rules.explore_coverage_for_rf_discovery
            and "oda_B" not in seen):
        found.append(ZoneDiscovery(
            "oda_B", explore_steps, DiscoveryMethod.RF,
            f"Kesif %{explore_coverage * 100:.0f} — RF {oda_b.rf_devices} cihaz"))
        seen.add("oda_B")

    for z in zones:
        if z.zone_id not in seen:
            found.append(ZoneDiscovery(
                z.zone_id, explore_steps, DiscoveryMethod.FUZYON,
                "Dolayli füzyon"))
    return found


def build_engagement_plan(
    zones: Sequence[Zone],
    zone_occ: Sequence[ZoneOccupancy],
    survey_centers: Sequence[Point],
    explore_coverage: float,
    explore_steps: int,
    rules: Optional[EngagementRules] = None,
) -> EngagementPlan:
    rules = rules or EngagementRules()
    occ_by_id = {o.zone_id: o for o in zone_occ}
    discoveries = discover_zones(
        zones, zone_occ, survey_centers, explore_coverage, explore_steps, rules)

    discovered_ids = {d.zone_id for d in discoveries}
    engagements: List[ZoneEngagement] = []
    timeline: List[str] = []
    disc_by_zone = {d.zone_id: d for d in discoveries}

    for z in zones:
        disc = disc_by_zone.get(z.zone_id)
        if z.zone_id not in discovered_ids:
            engagements.append(ZoneEngagement(
                z.zone_id, z.name, False, None, ThreatLevel.YOK))
            continue

        occ = occ_by_id.get(z.zone_id, ZoneOccupancy(z.zone_id, z.name))
        threat = assess_threat(occ)
        phases = _resolve_phases(z.zone_id, occ, threat, rules)
        engagements.append(ZoneEngagement(
            z.zone_id, z.name, True, disc, threat, list(phases)))

        for p in phases:
            timeline.append(
                f"adim {disc.step}: {z.name} F{p.index} "
                f"[{disc.method.value}] -> {p.posture.value}")

    phase = MissionPhase.AKSİYON if any(e.discovered for e in engagements) else MissionPhase.KESIF
    if explore_coverage >= 0.5 and all(e.discovered for e in engagements):
        phase = MissionPhase.TAMAMLANDI

    return EngagementPlan(
        phase=phase, discoveries=discoveries,
        engagements=engagements, timeline=timeline)

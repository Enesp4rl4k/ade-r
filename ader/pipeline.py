"""Decision pipeline: fuse sensors -> ROE engagement -> audit."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

from .blackbox import BlackBox
from .cop import render_cop
from .detection import ObjDet
from .engagement import EngagementPlan, EngagementRules, build_engagement_plan
from .geometry import dedupe_by_distance
from .coords import bbox_centroid
from .iff import IFFRules, classify_detection
from .mission import MissionSpec
from .occupancy import ZoneOccupancy, aggregate
from .scenario import build_map, detect_visible_personnel, survey_path_over_oda_a
from .security import SecurityReport, analyze_occupancy, verify_mission_file
from .wifi_sensing import simulate_zone_rf
from .zones import Zone


@dataclass
class DecisionResult:
    tactical_map: np.ndarray
    zones: List[Zone]
    zone_occupancy: List[ZoneOccupancy]
    all_detections: List[ObjDet]
    engagement_plan: EngagementPlan
    security_report: SecurityReport
    blackbox: BlackBox
    mission_id: str = "bina-demo"
    metrics: Dict = field(default_factory=dict)


def run_decision(
    *,
    spec: Optional[MissionSpec] = None,
    mission_path: Optional[str] = None,
    require_signed_mission: bool = False,
) -> DecisionResult:
    """End-to-end demo: synthetic ISR feeds -> tactical posture + COP."""
    if mission_path:
        spec = MissionSpec.load(mission_path)
    if spec is None:
        spec = MissionSpec.default_clearance()

    mission_verified = True
    if mission_path:
        mission_verified = verify_mission_file(mission_path)
        if require_signed_mission and not mission_verified:
            raise PermissionError(f"Imzasiz gorev reddedildi: {mission_path}")

    map_size = spec.map_size
    seed = spec.seed
    fov = spec.fov
    explore_cov = spec.explore_coverage_pct / 100.0

    rgb, zones, personnel = build_map(map_size, seed=seed)
    path_tl = survey_path_over_oda_a(map_size, fov)

    iff_rules = IFFRules.from_dict(spec.iff)
    all_dets: List[ObjDet] = []
    global_dets: List[ObjDet] = []

    for tl in path_tl:
        for d in detect_visible_personnel(personnel, tl, fov):
            gx = tl[0] + d.bbox[0] + d.bbox[2] / 2
            gy = tl[1] + d.bbox[1] + d.bbox[3] / 2
            crop = rgb[tl[1]:tl[1] + fov, tl[0]:tl[0] + fov]
            aff = classify_detection(d, crop, iff_rules, zones, world_xy=(gx, gy))
            det = ObjDet(
                (int(gx - 8), int(gy - 8), 16, 16),
                d.cls, d.coco, d.score, aff)
            all_dets.append(det)
            global_dets.append(det)

    all_dets = _dedupe_detections(all_dets)
    rf_sim = simulate_zone_rf(zones, seed=seed + 4)
    zone_occ = aggregate(zones, all_dets, rf_sim)
    security = analyze_occupancy(zone_occ, rf_sim, all_dets, mission_verified=mission_verified)

    eng_rules = EngagementRules.from_dict(spec.engagement)
    engagement_plan = build_engagement_plan(
        zones, zone_occ, path_tl, explore_cov, spec.explore_steps, eng_rules)

    tactical = render_cop(rgb, zones, zone_occ, all_dets, engagement_plan.engagements)

    bb = BlackBox(mission_id=spec.id)
    bb.record("MISSION", verified=mission_verified, zones=len(zones))
    bb.record_engagement(engagement_plan)
    if security.alerts:
        for a in security.alerts:
            bb.record("SECURITY", code=a.code, severity=a.severity, message=a.message)

    metrics = {
        "mission_id": spec.id,
        "explore_coverage_pct": round(explore_cov * 100, 1),
        "detections_total": len(all_dets),
        "zones_reported": len(zone_occ),
        "security_alerts": len(security.alerts),
        "mission_signed": mission_verified,
        "mission_phase": engagement_plan.phase.value,
        "zones_attack": sum(
            1 for e in engagement_plan.engagements
            if e.discovered and e.posture.value == "SALDIRI"),
        "zones_defend": sum(
            1 for e in engagement_plan.engagements
            if e.discovered and e.posture.value == "SAVUNMA"),
        "team_kill_zones": sum(1 for o in zone_occ if o.team_kill_risk),
        "blackbox_events": len(bb.events),
        "safety_audit_clean": len(bb.safety_audit()) == 0,
    }

    return DecisionResult(
        tactical_map=tactical,
        zones=zones,
        zone_occupancy=zone_occ,
        all_detections=all_dets,
        engagement_plan=engagement_plan,
        security_report=security,
        blackbox=bb,
        mission_id=spec.id,
        metrics=metrics,
    )


def _dedupe_detections(dets: List[ObjDet], thresh: float = 30.0) -> List[ObjDet]:
    if not dets:
        return []
    cents = [bbox_centroid(d.bbox) for d in dets]
    keep = dedupe_by_distance(cents, radius=thresh)
    return [d for d, k in zip(dets, keep) if k]

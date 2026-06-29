"""ADE-R unit tests."""
from __future__ import annotations

import os
import tempfile
import unittest

from ader.detection import ObjDet
from ader.engagement import EngagementRules, TacticalPosture, build_engagement_plan
from ader.geometry import dedupe_by_distance, iou
from ader.iff import IFFRules, classify_detection, summarize_iff
from ader.occupancy import ZoneOccupancy, aggregate
from ader.scenario import paint_turkish_camo
from ader.zones import default_building_layout


class GeometryTests(unittest.TestCase):
    def test_iou_identical(self) -> None:
        b = (10, 10, 20, 20)
        self.assertAlmostEqual(iou(b, b), 1.0)

    def test_dedupe(self) -> None:
        keep = dedupe_by_distance([(0, 0), (1, 1), (100, 100)], radius=5)
        self.assertEqual(keep, [True, False, True])


class IFFTests(unittest.TestCase):
    def test_friend_blocks_attack(self) -> None:
        dets = [
            ObjDet((0, 0, 10, 10), "PERSONNEL", "person", 0.9, "FRIEND"),
            ObjDet((50, 50, 10, 10), "PERSONNEL", "person", 0.85, "HOSTILE"),
        ]
        s = summarize_iff(dets, IFFRules())
        self.assertTrue(s.team_kill_risk)

    def test_hostile_only_permits_attack(self) -> None:
        dets = [ObjDet((0, 0, 10, 10), "PERSONNEL", "person", 0.9, "HOSTILE")]
        s = summarize_iff(dets, IFFRules())
        self.assertTrue(s.attack_permitted)


class EngagementTests(unittest.TestCase):
    def test_team_kill_forces_defense(self) -> None:
        zones = default_building_layout(900)
        occ = [
            ZoneOccupancy("oda_A", "Oda A", camera_personnel=2,
                          camera_hostile_personnel=1, camera_friendly_personnel=1,
                          team_kill_risk=True),
        ]
        plan = build_engagement_plan(zones, occ, [], 0.3, 40, EngagementRules())
        oda = next(e for e in plan.engagements if e.zone_id == "oda_A")
        self.assertEqual(oda.posture, TacticalPosture.SAVUNMA)
        self.assertIn("TEAM_KILL_ONLE", oda.actions)

    def test_blind_room_two_phase(self) -> None:
        zones = default_building_layout(900)
        occ = [ZoneOccupancy("oda_B", "Oda B", rf_devices=3, rf_motion=True)]
        rules = EngagementRules(two_phase_blind_room=True, defend_on_blind_rf=True)
        plan = build_engagement_plan(zones, occ, [], 0.4, 40, rules)
        oda = next(e for e in plan.engagements if e.zone_id == "oda_B")
        self.assertEqual(len(oda.phases), 2)
        self.assertEqual(oda.phases[1].posture, TacticalPosture.SALDIRI)

    def test_effector_requires_operator(self) -> None:
        zones = default_building_layout(900)
        cases = [
            ZoneOccupancy("oda_A", "A", camera_hostile_personnel=2, camera_personnel=2),
            ZoneOccupancy("oda_B", "B", rf_devices=3, rf_motion=True),
        ]
        for occ in cases:
            plan = build_engagement_plan(zones, [occ], [], 0.4, 40, EngagementRules())
            eng = next(e for e in plan.engagements if e.zone_id == occ.zone_id)
            if "EFECTOR_MUDAHALE" in eng.actions:
                self.assertIn("OPERATOR_ONAYI", eng.actions)
                self.assertLess(eng.actions.index("OPERATOR_ONAYI"),
                                eng.actions.index("EFECTOR_MUDAHALE"))

    def test_civilian_blocks_attack(self) -> None:
        zones = default_building_layout(900)
        occ = [ZoneOccupancy("oda_A", "A", camera_civilian_personnel=1, camera_personnel=1)]
        plan = build_engagement_plan(zones, occ, [], 0.3, 40, EngagementRules())
        oda = next(e for e in plan.engagements if e.zone_id == "oda_A")
        self.assertEqual(oda.posture, TacticalPosture.SAVUNMA)

    def test_blind_room_no_autonomous_attack(self) -> None:
        zones = default_building_layout(900)
        occ = [ZoneOccupancy("oda_B", "B", rf_devices=3, rf_motion=True)]
        rules = EngagementRules(two_phase_blind_room=False, defend_on_blind_rf=False)
        plan = build_engagement_plan(zones, occ, [], 0.4, 40, rules)
        oda = next(e for e in plan.engagements if e.zone_id == "oda_B")
        self.assertNotIn("EFECTOR_MUDAHALE", oda.actions)


class CamouflageTests(unittest.TestCase):
    def test_iff_camo_friend(self) -> None:
        import numpy as np
        img = np.zeros((40, 40, 3), dtype=np.uint8)
        paint_turkish_camo(img, 20, 20, r=15, seed=3)
        det = ObjDet((8, 8, 24, 24), "PERSONNEL", "person", 0.9)
        aff = classify_detection(det, img, IFFRules(), [])
        self.assertEqual(aff, "FRIEND")

    def test_no_evidence_is_civilian(self) -> None:
        import numpy as np
        img = np.zeros((40, 40, 3), dtype=np.uint8)
        img[:] = (40, 45, 55)
        det = ObjDet((8, 8, 24, 24), "PERSONNEL", "person", 0.9)
        aff = classify_detection(det, img, IFFRules(), [])
        self.assertEqual(aff, "CIVILIAN")


class BlackBoxTests(unittest.TestCase):
    def test_audit_flags_ungated_effector(self) -> None:
        from ader.blackbox import BlackBox
        bb = BlackBox("t")
        bb.record("ENGAGEMENT", zone="z", effector=True, operator_gated=False)
        self.assertEqual(len(bb.safety_audit()), 1)

    def test_audit_clean_when_gated(self) -> None:
        from ader.blackbox import BlackBox
        bb = BlackBox("t")
        bb.record("ENGAGEMENT", zone="z", effector=True, operator_gated=True)
        self.assertEqual(bb.safety_audit(), [])


class SecurityTests(unittest.TestCase):
    def test_mission_sign_verify(self) -> None:
        from ader.security import sign_mission_file, verify_mission_file
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "m.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write('{"id": "t"}')
            sign_mission_file(path)
            self.assertTrue(verify_mission_file(path))


class PipelineTests(unittest.TestCase):
    def test_demo_runs(self) -> None:
        from ader.pipeline import run_decision
        result = run_decision()
        self.assertIsNotNone(result.engagement_plan)
        self.assertGreater(result.tactical_map.shape[0], 0)
        self.assertTrue(result.metrics.get("safety_audit_clean", True))


if __name__ == "__main__":
    unittest.main()

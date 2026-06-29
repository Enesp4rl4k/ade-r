#!/usr/bin/env python
"""ADE-R demo — tek komutla taktik karar + saha ciktilari."""
from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ader import field_kit, pipeline  # noqa: E402

DEFAULT_MISSION = os.path.join(ROOT, "missions", "bina_demo.json")
OUTPUT = os.path.join(ROOT, "outputs")


def main() -> int:
    p = argparse.ArgumentParser(description="ADE-R karar destek demosu")
    p.add_argument("--mission", default=DEFAULT_MISSION, help="mission JSON")
    p.add_argument("--require-signed", action="store_true", help="imzali gorev zorunlu")
    p.add_argument("--open", action="store_true", help="bitince map.png ac")
    args = p.parse_args()

    print("[*] ADE-R karar motoru")
    print(f"    mission: {args.mission}")
    print(f"    cikti  : {OUTPUT}")

    result = pipeline.run_decision(
        mission_path=args.mission,
        require_signed_mission=args.require_signed,
    )
    snap = field_kit.snapshot_from_result(result, comms_policy="OFFLINE_DEMO")
    field_kit.save_artifacts(result, snap, OUTPUT)
    field_kit.print_status(snap)
    print()
    print(result.blackbox.summary())

    if args.open:
        if field_kit.open_map(OUTPUT):
            print("[*] Harita acildi.")
        else:
            print("[!] map.png bulunamadi")
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

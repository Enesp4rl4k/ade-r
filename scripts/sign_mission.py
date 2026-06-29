#!/usr/bin/env python
"""Gorev JSON icin HMAC imzasi uret."""
from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ader.security import sign_mission_file  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("mission", nargs="?", default=os.path.join(ROOT, "missions", "bina_demo.json"))
    args = p.parse_args()
    sig = sign_mission_file(args.mission)
    print(f"[OK] Imza yazildi: {sig}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

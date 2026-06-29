#!/usr/bin/env python
"""Emniyet dosyasi (safety case) uret -> docs/safety_case.md"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ader import __version__  # noqa: E402

HAZARDS = [
    ("Dost atesi (team-kill)", "KRITIK",
     "iff.py + engagement.py: DOST/sivil koruma; OPERATOR_ONAYI kapisi",
     "test_friend_blocks_attack, test_team_kill_forces_defense, test_effector_requires_operator",
     "Dusuk"),
    ("Sivil zayiat", "KRITIK",
     "iff.py: require_positive_hostile; engagement SIVIL_KORU",
     "test_no_evidence_is_civilian, test_civilian_blocks_attack",
     "Dusuk"),
    ("Onaysiz otonom efektor", "KRITIK",
     "engagement.py + blackbox.py denetimi",
     "test_effector_requires_operator, test_audit_flags_ungated_effector",
     "Dusuk"),
    ("Kor odada yanlis saldiri", "YUKSEK",
     "engagement.py: iki-fazli dogrulama",
     "test_blind_room_two_phase, test_blind_room_no_autonomous_attack",
     "Orta"),
    ("Gorev dosyasi kurcalama", "YUKSEK",
     "security.py: HMAC imza",
     "test_mission_sign_verify",
     "Dusuk — imzali gorev"),
    ("RF sahteciligi", "ORTA",
     "security.py: anomali kurallari",
     "pipeline demo + security.txt",
     "Orta"),
]

ROE = [
    ("iff.require_positive_hostile", "iff.classify_detection", "test_no_evidence_is_civilian"),
    ("iff.friendly_camouflages", "camouflage.detect_camouflage", "test_turkish_camo_detected"),
    ("engagement.two_phase_blind_room", "engagement._resolve_phases", "test_blind_room_two_phase"),
    ("engagement.block_attack_if_friend", "engagement._resolve_phases", "test_team_kill_forces_defense"),
]


def build_md() -> str:
    lines = [
        "# ADE-R — Emniyet Dosyasi (Safety Case)",
        f"\n> Surum: **v{__version__}**",
        "\nADE-R bir **angajman karar destek** yazilimidir. Kinetik efektor kontrolu kapsam disidir.",
        "\n## 1. Tehlike Kaydi",
        "\n| # | Tehlike | Ciddiyet | Kontrol | Test | Artik risk |",
        "|---|---------|----------|---------|------|------------|",
    ]
    for i, row in enumerate(HAZARDS, 1):
        lines.append(f"| {i} | {row[0]} | {row[1]} | {row[2]} | `{row[3]}` | {row[4]} |")
    lines += [
        "\n## 2. ROE Izlenebilirlik",
        "\n| mission.json | Kod | Test |",
        "|--------------|-----|------|",
    ]
    for field, code, test in ROE:
        lines.append(f"| `{field}` | `{code}` | `{test}` |")
    lines += [
        "\n## 3. Dogrulama",
        "\n```bash",
        "python -m unittest discover -s tests -p \"test_*.py\" -v",
        "```",
    ]
    return "\n".join(lines)


def main() -> int:
    docs = os.path.join(ROOT, "docs")
    os.makedirs(docs, exist_ok=True)
    path = os.path.join(docs, "safety_case.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(build_md())
    print(f"[OK] {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

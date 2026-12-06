#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V18.0)
Professional Cinematography Department — Automated Shot & Visual Grammar Planner
Computes shot framing, depth-of-field parameters, color psychology LUT weights,
and camera motion curves for every scene in project.csf.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

SHOT_GRAMMAR: dict[str, dict[str, Any]] = {
    "WIDE_ESTABLISHING": {"focal_mm": 24, "dof_strength": 0.18, "zoom_range": (1.00, 1.07), "pan_px": (0, -24)},
    "DOLLY_FORWARD_3D": {"focal_mm": 35, "dof_strength": 0.32, "zoom_range": (1.00, 1.14), "pan_px": (0, -8)},
    "MACRO_TRACKING": {"focal_mm": 85, "dof_strength": 0.45, "zoom_range": (1.02, 1.09), "pan_px": (-36, 0)},
    "SPLIT_CHIAROSCURO_PORTRAIT": {"focal_mm": 50, "dof_strength": 0.25, "zoom_range": (1.00, 1.05), "pan_px": (0, 0)},
    "AERIAL_CRANE_WIDE": {"focal_mm": 28, "dof_strength": 0.22, "zoom_range": (1.00, 1.08), "pan_px": (40, -18)},
    "MEDIUM_ENVIRONMENTAL": {"focal_mm": 40, "dof_strength": 0.20, "zoom_range": (1.00, 1.06), "pan_px": (28, 0)},
    "LOW_ANGLE_DRAMATIC": {"focal_mm": 24, "dof_strength": 0.35, "zoom_range": (1.00, 1.11), "pan_px": (0, 14)},
    "WIDE_POETIC_FINALE": {"focal_mm": 35, "dof_strength": 0.20, "zoom_range": (1.08, 1.00), "pan_px": (0, -12)},
}

COLOR_PSYCHOLOGY: dict[str, dict[str, float]] = {
    "golden_hour_twilight": {"r_gain": 1.06, "g_gain": 1.00, "b_gain": 0.94, "contrast": 1.08, "bloom": 0.38},
    "volumetric_sapphire_godrays": {"r_gain": 0.94, "g_gain": 1.02, "b_gain": 1.08, "contrast": 1.12, "bloom": 0.44},
    "museum_chiaroscuro_amber_cyan": {"r_gain": 1.03, "g_gain": 1.01, "b_gain": 1.02, "contrast": 1.14, "bloom": 0.36},
    "warm_candle_amber_vs_cold_cyan": {"r_gain": 1.02, "g_gain": 1.00, "b_gain": 1.02, "contrast": 1.10, "bloom": 0.32},
    "atmospheric_twilight_haze_gold_cyan": {"r_gain": 1.04, "g_gain": 1.02, "b_gain": 1.04, "contrast": 1.08, "bloom": 0.42},
    "bright_daylight_ivory_teal_gold": {"r_gain": 1.03, "g_gain": 1.03, "b_gain": 1.00, "contrast": 1.04, "bloom": 0.28},
    "noir_crimson_volumetric_shadow": {"r_gain": 1.10, "g_gain": 0.92, "b_gain": 0.92, "contrast": 1.18, "bloom": 0.46},
    "golden_blue_sunrise_ocean": {"r_gain": 1.06, "g_gain": 1.02, "b_gain": 0.98, "contrast": 1.06, "bloom": 0.38},
}


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: shot_director.py <project.csf.json> <out_plan.json>")
        return 1

    csf = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    plan: list[dict[str, Any]] = []
    t = 0.0
    for sc in csf["scenes"]:
        dur = float(sc["duration_seconds"])
        st = sc.get("shot_type", "WIDE_ESTABLISHING")
        mood = sc.get("lighting_mood", "golden_hour_twilight")
        plan.append(
            {
                "scene_id": sc["scene_id"],
                "title": sc["title"],
                "start_s": round(t, 3),
                "end_s": round(t + dur, 3),
                "duration_s": dur,
                "shot_type": st,
                "camera_grammar": SHOT_GRAMMAR.get(st, SHOT_GRAMMAR["WIDE_ESTABLISHING"]),
                "color_grade": COLOR_PSYCHOLOGY.get(mood, COLOR_PSYCHOLOGY["golden_hour_twilight"]),
                "transition_out": sc.get("transition_out", "cross_dissolve"),
            }
        )
        t += dur

    out_path = Path(sys.argv[2])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"project_id": csf["project_id"], "shots": plan}, indent=2), encoding="utf-8")
    print(f"[Cinematography] Generated shot plan for {len(plan)} cinematic shots -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V19.0)
Artistic Direction Intelligence — Generates Documentary-Specific:
- Artistic_Style_Bible.md
- Character_Design_Sheets.md
- Shot_by_Shot_Production_Report.md
- Documentary_Script.md & Timeline.otio (OpenTimelineIO)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def generate_otio(csf: dict[str, Any], out_path: Path) -> None:
    fps = float(csf["output"]["fps"])
    total_dur = float(csf["output"]["target_duration_seconds"])

    def rt(sec: float) -> dict[str, Any]:
        return {"OTIO_SCHEMA": "RationalTime.1", "rate": fps, "value": round(sec * fps, 3)}

    def tr(start: float, dur: float) -> dict[str, Any]:
        return {"OTIO_SCHEMA": "TimeRange.1", "start_time": rt(start), "duration": rt(dur)}

    clips = []
    cur = 0.0
    for sh in csf["shots"]:
        d = float(sh["duration_seconds"])
        clips.append(
            {
                "OTIO_SCHEMA": "Clip.2",
                "name": f"{sh['shot_id']} ({sh['shot_type']})",
                "source_range": tr(0.0, d),
                "media_reference": {
                    "OTIO_SCHEMA": "ExternalReference.1",
                    "target_url": f"assets/{sh['asset_key']}",
                    "available_range": tr(0.0, d),
                },
                "metadata": {
                    "san_cios_v19": {
                        "act": sh["act"],
                        "shot_type": sh["shot_type"],
                        "epistemic_label": sh["epistemic_label"],
                        "grade": sh["grade"],
                        "start_s": round(cur, 3),
                        "end_s": round(cur + d, 3),
                    }
                },
            }
        )
        cur += d

    doc = {
        "OTIO_SCHEMA": "Timeline.1",
        "name": f"{csf['title']} (V19.0 18-Shot Cut)",
        "global_start_time": rt(0.0),
        "tracks": {
            "OTIO_SCHEMA": "Stack.1",
            "name": "V19 Master Stack",
            "children": [
                {"OTIO_SCHEMA": "Track.1", "name": "V1 — 18-Shot Hybrid Cinema", "kind": "Video", "children": clips},
                {
                    "OTIO_SCHEMA": "Track.1",
                    "name": "A1 — Expressive Narration Master (48kHz)",
                    "kind": "Audio",
                    "children": [
                        {
                            "OTIO_SCHEMA": "Clip.2",
                            "name": "Narration.wav",
                            "source_range": tr(0.0, total_dur),
                            "media_reference": {"OTIO_SCHEMA": "ExternalReference.1", "target_url": "deliverables_v19/Narration.wav", "available_range": tr(0.0, total_dur)},
                        }
                    ],
                },
                {
                    "OTIO_SCHEMA": "Track.1",
                    "name": "A2 — 4-Act Score + Ambience + Foley (Ducked)",
                    "kind": "Audio",
                    "children": [
                        {
                            "OTIO_SCHEMA": "Clip.2",
                            "name": "Soundtrack_SFX.wav",
                            "source_range": tr(0.0, total_dur),
                            "media_reference": {"OTIO_SCHEMA": "ExternalReference.1", "target_url": "build_v19/audio/soundtrack_sfx_v19.wav", "available_range": tr(0.0, total_dur)},
                        }
                    ],
                },
            ],
        },
    }
    out_path.write_text(json.dumps(doc, indent=2), encoding="utf-8")


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: style_bible_generator.py <project.csf.json> <deliverables_dir>")
        return 1

    csf = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out_dir = Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    ad = csf["artistic_direction"]

    # 1. Artistic_Style_Bible.md
    bible = [
        f"# Artistic Style Bible — {csf['title']} (V19.0)",
        "",
        f"**Visual Identity:** {ad['visual_identity']}  ",
        f"**Editorial Rhythm:** {ad['editorial_rhythm']}",
        "",
        "## 4-Act Color Script",
        "",
        f"- **Act I (Origins & Scale):** {ad['color_script']['act_1_origins']}",
        f"- **Act II (Measured Thresholds):** {ad['color_script']['act_2_thresholds']}",
        f"- **Act III (Hypothetical Explosion & Renaissance):** {ad['color_script']['act_3_explosion']}",
        f"- **Act IV (Alignment Reckoning & Dawn Choice):** {ad['color_script']['act_4_reckoning']}",
        "",
        "## Visual Continuity & Anti-Infographic Rules",
        "",
        "1. **Real-World Grounding:** Prioritize verified Public Domain / CC0 / CC-BY scientific photography (NASA orbital imagery, NIH/Wikimedia connectome, supercomputing halls, tokamak fusion chambers, silicon wafers) over primitive geometric proxies.",
        "2. **Physically Based 3D Hero Shots:** All Blender 5.0 3D shots use Poly Haven CC0 HDRI global illumination, Geometry Nodes procedural detail, real Z-depth/mist atmosphere, and Cycles denoising.",
        "3. **No Primitive Stick Figures:** Human presence is conveyed via anatomically proportioned Blender Armature-rigged 3D silhouettes and real licensed human photography.",
        "4. **Clean Editorial Typography:** Zero PowerPoint headers or noisy HUD chrome; restrained lower-third captions only where they clarify factual milestones or epistemic status.",
    ]
    (out_dir / "Artistic_Style_Bible.md").write_text("\n".join(bible), encoding="utf-8")

    # 2. Character_Design_Sheets.md
    char_sheet = [
        f"# Character Design & Rigging Sheet — {csf['title']} (V19.0)",
        "",
        "## Hero Character 01 — The Human Observer (Blender 5.0 Armature Rig)",
        "",
        "- **Asset Role:** Recurring scale & emotional anchor in Act IV (`SHOT-15` facing the monolithic AI aperture).",
        "- **Proportions:** Anatomically coherent 1.75 m adult human proportions (7.5-head ratio: pelvis, tapered torso, shoulders, upper/lower arms, hands, upper/lower legs, feet, neck, sculpted cranium).",
        "- **Rigging Architecture:** Native Blender Armature (`SAN_Human_Rig`) with hierarchical bone chain (`Root -> Spine -> Chest -> Neck -> Head`, `Shoulder_L/R -> UpperArm -> Forearm`, `Thigh_L/R -> Shin -> Foot`) posed with natural contrapposto weight shift and upward gaze toward the monolith.",
        "- **Material & Lighting:** Matte dark charcoal wool coat (`Roughness 0.85`) catching crisp crimson rim lighting and cool back-edge separation.",
        "",
        "## Hero Character 02 — Biological Humanity Close-Up (Licensed Documentary Macro)",
        "",
        "- **Asset Role:** `SHOT-09` intimate macro portrait representing the 20-watt human mind.",
        "- **Lighting Direction:** Warm chiaroscuro amber key light with subtle iris catch-light reflection.",
    ]
    (out_dir / "Character_Design_Sheets.md").write_text("\n".join(char_sheet), encoding="utf-8")

    # 3. Shot_by_Shot_Production_Report.md
    shot_lines = [
        f"# Shot-by-Shot Production Report — {csf['title']} (18 Shots / 60.0s)",
        "",
        "| Shot | Act | Window | Shot Type | Asset Key | Epistemic Status | Grade | Narrative Purpose |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    cur = 0.0
    for sh in csf["shots"]:
        d = float(sh["duration_seconds"])
        shot_lines.append(
            f"| `{sh['shot_id']}` | {sh['act']} | `{cur:.1f}s–{cur+d:.1f}s` | `{sh['shot_type']}` | `{sh['asset_key']}` | `{sh['epistemic_label']}` | `{sh['grade']}` | {sh['narrative_purpose']} |"
        )
        cur += d
    (out_dir / "Shot_by_Shot_Production_Report.md").write_text("\n".join(shot_lines), encoding="utf-8")

    # 4. Documentary_Script.md
    script_lines = [
        f"# Documentary Script — {csf['title']} (V19.0)",
        "",
        f"- **Format:** `1920×1080 (16:9) @ 30 FPS`, `60.0s`, `18 Cinematic Shots`, `8 Narration Beats`",
        "",
    ]
    for b in csf["narration_beats"]:
        script_lines.extend(
            [
                f"## {b['beat_id']} (`{b['start_s']:.2f}s – {b['end_s']:.2f}s`) — Tone: `{b['tone']}` (Speed `{b['speed']}x`)",
                "",
                f"> \"{b['text']}\"",
                "",
            ]
        )
    (out_dir / "Documentary_Script.md").write_text("\n".join(script_lines), encoding="utf-8")

    # 5. OpenTimelineIO
    generate_otio(csf, out_dir / "Timeline.otio")
    print(f"[ArtDirection] Generated Style Bible, Character Sheet, 18-shot Report & Timeline.otio -> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

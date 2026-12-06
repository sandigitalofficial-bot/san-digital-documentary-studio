#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V17.0)
Universal Cinematic Scene Compiler (CSF v1.0 -> Production Graph + OpenTimelineIO)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


REQUIRED_TOP_KEYS = {"schema_version", "project_id", "title", "output", "rendering", "scenes"}
REQUIRED_OUTPUT_KEYS = {"width", "height", "fps", "aspect_ratio", "target_duration_seconds"}


def validate_csf(csf: dict[str, Any]) -> list[str]:
    """Validate Cinematic Scene Format v1.0 schema and constitutional constraints."""
    errors: list[str] = []
    missing = REQUIRED_TOP_KEYS - set(csf.keys())
    if missing:
        errors.append(f"Missing top-level CSF keys: {sorted(missing)}")

    out = csf.get("output", {})
    missing_out = REQUIRED_OUTPUT_KEYS - set(out.keys())
    if missing_out:
        errors.append(f"Missing output keys: {sorted(missing_out)}")

    rendering = csf.get("rendering", {})
    if rendering.get("maximum_cost_pkr", -1) != 0:
        errors.append("CONST-001 violation: rendering.maximum_cost_pkr must be 0")
    if rendering.get("execution_location") != "remote":
        errors.append("CONST-012 violation: rendering.execution_location must be 'remote'")

    scenes = csf.get("scenes", [])
    if not scenes:
        errors.append("CSF must define at least one scene")

    total_dur = 0.0
    for idx, scene in enumerate(scenes):
        for req in ("scene_id", "title", "renderer", "duration_seconds", "epistemic_label", "narration_text"):
            if req not in scene:
                errors.append(f"Scene index {idx} missing required field '{req}'")
        dur = float(scene.get("duration_seconds", 0))
        if dur <= 0:
            errors.append(f"Scene {scene.get('scene_id', idx)} has non-positive duration {dur}")
        total_dur += dur

    target_dur = float(out.get("target_duration_seconds", 60.0))
    if abs(total_dur - target_dur) > 0.5:
        errors.append(f"Total scene duration ({total_dur:.2f}s) != target ({target_dur:.2f}s)")

    return errors


def build_otio_timeline(csf: dict[str, Any], out_otio_path: Path) -> None:
    """Export an industry-standard OpenTimelineIO (.otio) JSON timeline."""
    fps = float(csf["output"]["fps"])
    total_dur = float(csf["output"]["target_duration_seconds"])

    def rational_time(seconds: float) -> dict[str, Any]:
        return {
            "OTIO_SCHEMA": "RationalTime.1",
            "rate": fps,
            "value": round(seconds * fps, 3),
        }

    def time_range(start_s: float, dur_s: float) -> dict[str, Any]:
        return {
            "OTIO_SCHEMA": "TimeRange.1",
            "duration": rational_time(dur_s),
            "start_time": rational_time(start_s),
        }

    video_clips = []
    cursor = 0.0
    for scene in csf["scenes"]:
        dur = float(scene["duration_seconds"])
        video_clips.append(
            {
                "OTIO_SCHEMA": "Clip.2",
                "name": f"{scene['scene_id']} — {scene['title']}",
                "source_range": time_range(0.0, dur),
                "media_reference": {
                    "OTIO_SCHEMA": "ExternalReference.1",
                    "target_url": f"build/scenes/{scene['scene_id']}.mp4",
                    "available_range": time_range(0.0, dur),
                },
                "metadata": {
                    "san_cios": {
                        "scene_id": scene["scene_id"],
                        "renderer": scene["renderer"],
                        "epistemic_label": scene["epistemic_label"],
                        "camera_motion": scene.get("camera", {}).get("movement", "dolly_in"),
                        "timeline_start_s": round(cursor, 3),
                        "timeline_end_s": round(cursor + dur, 3),
                    }
                },
            }
        )
        cursor += dur

    otio_doc = {
        "OTIO_SCHEMA": "Timeline.1",
        "name": csf["title"],
        "global_start_time": rational_time(0.0),
        "metadata": {
            "san_cios_version": "V17.0",
            "project_id": csf["project_id"],
            "resolution": f"{csf['output']['width']}x{csf['output']['height']}",
            "fps": fps,
            "authorized_cost_pkr": 0,
        },
        "tracks": {
            "OTIO_SCHEMA": "Stack.1",
            "name": "Master Documentary Stack",
            "children": [
                {
                    "OTIO_SCHEMA": "Track.1",
                    "name": "V1 — 2D/2.5D Procedural Animation",
                    "kind": "Video",
                    "children": video_clips,
                },
                {
                    "OTIO_SCHEMA": "Track.1",
                    "name": "A1 — Narration Master (48kHz Stereo)",
                    "kind": "Audio",
                    "children": [
                        {
                            "OTIO_SCHEMA": "Clip.2",
                            "name": "Narration_Master",
                            "source_range": time_range(0.0, total_dur),
                            "media_reference": {
                                "OTIO_SCHEMA": "ExternalReference.1",
                                "target_url": "deliverables/Narration.wav",
                                "available_range": time_range(0.0, total_dur),
                            },
                        }
                    ],
                },
                {
                    "OTIO_SCHEMA": "Track.1",
                    "name": "A2 — Original Cinematic Score & SFX (Sidechain Ducked)",
                    "kind": "Audio",
                    "children": [
                        {
                            "OTIO_SCHEMA": "Clip.2",
                            "name": "Soundtrack_And_SFX",
                            "source_range": time_range(0.0, total_dur),
                            "media_reference": {
                                "OTIO_SCHEMA": "ExternalReference.1",
                                "target_url": "build/audio/soundtrack_sfx.wav",
                                "available_range": time_range(0.0, total_dur),
                            },
                        }
                    ],
                },
            ],
        },
    }

    out_otio_path.parent.mkdir(parents=True, exist_ok=True)
    out_otio_path.write_text(json.dumps(otio_doc, indent=2), encoding="utf-8")


def write_script_and_storyboard(csf: dict[str, Any], deliverables_dir: Path) -> None:
    """Generate human-readable Documentary_Script.md and Storyboard.json."""
    deliverables_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Documentary Script — {csf['title']}",
        "",
        f"- **Project ID:** `{csf['project_id']}`",
        f"- **Target Duration:** `{csf['output']['target_duration_seconds']} seconds`",
        f"- **Format:** `{csf['output']['width']}×{csf['output']['height']} ({csf['output']['aspect_ratio']}) @ {csf['output']['fps']} FPS`",
        f"- **Visual DNA:** `{csf.get('cinematic_dna', {}).get('visual_style', 'Futuristic 2D Cinematic Documentary')}`",
        "",
        "---",
        "",
    ]
    storyboard = []
    t = 0.0
    for sc in csf["scenes"]:
        dur = float(sc["duration_seconds"])
        lines.extend(
            [
                f"## {sc['scene_id']} — {sc['title']} (`{t:.1f}s – {t + dur:.1f}s`)",
                "",
                f"- **Epistemic Classification:** `{sc['epistemic_label']}`",
                f"- **Animation Module:** `{sc['renderer']}`",
                f"- **Camera & Motion:** `{sc.get('camera', {}).get('movement', 'smooth_dolly')}`",
                f"- **Visual Direction:** {sc.get('visual_direction', '')}",
                "",
                f"> **Narration:** \"{sc['narration_text']}\"",
                "",
            ]
        )
        storyboard.append(
            {
                "scene_id": sc["scene_id"],
                "title": sc["title"],
                "start_s": round(t, 2),
                "end_s": round(t + dur, 2),
                "duration_s": dur,
                "epistemic_label": sc["epistemic_label"],
                "renderer": sc["renderer"],
                "visual_direction": sc.get("visual_direction", ""),
                "narration_text": sc["narration_text"],
            }
        )
        t += dur

    (deliverables_dir / "Documentary_Script.md").write_text("\n".join(lines), encoding="utf-8")
    (deliverables_dir / "Storyboard.json").write_text(json.dumps(storyboard, indent=2), encoding="utf-8")


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: csf_compiler.py <project.csf.json> <deliverables_dir>")
        return 1
    csf_path = Path(sys.argv[1])
    deliverables_dir = Path(sys.argv[2])
    csf = json.loads(csf_path.read_text(encoding="utf-8"))

    errors = validate_csf(csf)
    if errors:
        for err in errors:
            print(f"[CSFCompiler] ERROR: {err}", file=sys.stderr)
        return 2

    build_otio_timeline(csf, deliverables_dir / "Timeline.otio")
    write_script_and_storyboard(csf, deliverables_dir)
    print(
        f"[CSFCompiler] Compiled {len(csf['scenes'])} scenes "
        f"({csf['output']['target_duration_seconds']}s) -> Timeline.otio & Documentary_Script.md"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

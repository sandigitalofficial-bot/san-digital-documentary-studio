#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V17.0)
Editorial Assembly & Broadcast H.264/AAC Rec.709 Master Encoder
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: assemble_master.py <build_dir> <deliverables_dir>")
        return 1

    build_dir = Path(sys.argv[1])
    deliverables_dir = Path(sys.argv[2])
    deliverables_dir.mkdir(parents=True, exist_ok=True)

    silent_video = build_dir / "video_silent_1080p.mp4"
    master_audio = build_dir / "audio" / "master_mix.wav"
    ass_subtitles = build_dir / "audio" / "subtitles.ass"
    final_mp4 = deliverables_dir / "Final_Documentary.mp4"
    thumbnail_jpg = deliverables_dir / "Thumbnail.jpg"

    # Escape path for FFmpeg libass filter
    ass_escaped = str(ass_subtitles.resolve()).replace("\\", "/").replace(":", "\\:")

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(silent_video),
        "-i",
        str(master_audio),
        "-vf",
        f"ass='{ass_escaped}',format=yuv420p",
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "libx264",
        "-profile:v",
        "high",
        "-level:v",
        "4.1",
        "-preset",
        "medium",
        "-crf",
        "18",
        "-r",
        "30",
        "-pix_fmt",
        "yuv420p",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        "-shortest",
        str(final_mp4),
    ]
    subprocess.run(cmd, check=True)

    # Extract 1920x1080 documentary thumbnail at t=3.2s (peak title reveal)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-ss",
            "3.2",
            "-i",
            str(final_mp4),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(thumbnail_jpg),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    size_mb = final_mp4.stat().st_size / (1024 * 1024)
    print(f"[Editorial] Encoded broadcast master -> {final_mp4} ({size_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

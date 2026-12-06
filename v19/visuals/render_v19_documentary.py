#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V19.0)
18-Shot Hybrid Documentary Compositor:
- Verified Licensed Photography (NASA / Wikimedia Commons)
- Poly Haven CC0 HDRI-Lit Blender 5.0 PBR 3D (Geometry Nodes & Armature Rig)
- Real Manim Community Edition Motion Graphics (SHOT-12 & SHOT-18)
- Unified Filmic Color Script, Smooth Camera Choreography, Motivated Overlays & Dissolves
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import cairo
import cv2
import numpy as np

W, H = 1920, 1080
FPS = 30
DISSOLVE_S = 0.35

GRADES: dict[str, tuple[float, float, float, float, float]] = {
    # (b_gain, g_gain, r_gain, contrast, bloom)
    "golden_orbital": (0.95, 1.00, 1.08, 1.08, 0.28),
    "warm_twilight": (0.98, 0.99, 1.05, 1.06, 0.22),
    "neural_amber": (0.90, 1.00, 1.10, 1.12, 0.30),
    "datacenter_cyan": (1.10, 1.02, 0.92, 1.10, 0.24),
    "hdri_sapphire": (1.08, 1.02, 0.96, 1.10, 0.32),
    "museum_gold": (0.94, 1.01, 1.07, 1.12, 0.26),
    "museum_teal": (1.06, 1.02, 0.95, 1.10, 0.20),
    "bio_cyan": (1.08, 1.03, 0.96, 1.10, 0.28),
    "warm_portrait": (0.92, 0.99, 1.08, 1.10, 0.22),
    "silicon_cyan": (1.10, 1.03, 0.94, 1.12, 0.26),
    "twilight_city": (1.06, 1.01, 1.03, 1.08, 0.30),
    "manim_clean": (1.00, 1.00, 1.00, 1.04, 0.18),
    "daylight_clean": (0.98, 1.02, 1.04, 1.04, 0.20),
    "fusion_warm": (0.96, 1.01, 1.10, 1.10, 0.32),
    "noir_crimson": (0.92, 0.92, 1.12, 1.16, 0.36),
    "noir_crimson_tight": (0.90, 0.90, 1.15, 1.18, 0.40),
    "golden_dawn": (0.96, 1.01, 1.08, 1.06, 0.28),
}


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def ease_in_out(x: float) -> float:
    x = clamp01(x)
    return -(math.cos(math.pi * x) - 1.0) / 2.0


def ease_out_cubic(x: float) -> float:
    x = clamp01(x)
    return 1.0 - (1.0 - x) ** 3


def camera_warp(img: np.ndarray, zoom: float, px: float, py: float) -> np.ndarray:
    cx, cy = W * 0.5, H * 0.5
    M = np.array([[zoom, 0.0, cx * (1.0 - zoom) + px], [0.0, zoom, cy * (1.0 - zoom) + py]], dtype=np.float32)
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def make_procedural_fallback(key: str) -> np.ndarray:
    """High-craft dark atmospheric gradient fallback ONLY if an external API asset failed."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W * 0.5) / (W * 0.5)
    ny = (yy - H * 0.5) / (H * 0.5)
    r = np.sqrt(nx * nx + ny * ny)
    bg = np.zeros((H, W, 3), dtype=np.float32)
    bg[:, :, 0] = np.clip(95 - 55 * r, 16, 120)
    bg[:, :, 1] = np.clip(58 - 32 * r, 12, 80)
    bg[:, :, 2] = np.clip(35 - 18 * r, 10, 55)
    return bg.astype(np.uint8)


def load_video_frames(mp4_path: Path | None) -> list[np.ndarray]:
    if not mp4_path or not mp4_path.exists():
        return []
    cap = cv2.VideoCapture(str(mp4_path))
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        if fr.shape[1] != W or fr.shape[0] != H:
            fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_LINEAR)
        frames.append(fr)
    cap.release()
    return frames


def render_overlay_bgra(shot: dict[str, Any], t_local: float, dur: float) -> np.ndarray:
    """Render restrained, cinema-grade atmospheric overlay, epistemic mark & editorial caption."""
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    ov = shot.get("overlay", "none")
    p = clamp01(t_local / max(0.1, dur))

    if ov == "opening_title":
        e = ease_out_cubic(t_local / 1.1)
        # Subtle dark scrim behind title for crisp legibility over bright orbital sunrise
        sg = cairo.RadialGradient(W * 0.5, H * 0.44, 40, W * 0.5, H * 0.44, 620)
        sg.add_color_stop_rgba(0.0, 0.02, 0.03, 0.06, 0.52 * e)
        sg.add_color_stop_rgba(1.0, 0.02, 0.03, 0.06, 0.0)
        ctx.set_source(sg)
        ctx.rectangle(0, 0, W, H)
        ctx.fill()

        ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        for txt, y_pos, sz, col in [
            ("WHAT IF ARTIFICIAL INTELLIGENCE", H * 0.42, 56, (0.98, 0.98, 1.0, 0.96 * e)),
            ("SURPASSES HUMAN INTELLIGENCE?", H * 0.50, 56, (1.0, 0.80, 0.42, 0.98 * e)),
        ]:
            ctx.set_font_size(sz)
            ext = ctx.text_extents(txt)
            ctx.set_source_rgba(*col)
            ctx.move_to(W * 0.5 - ext.width / 2, y_pos + (1 - e) * 14)
            ctx.show_text(txt)
            ctx.new_path()

    elif ov in {"star_motes", "dust_motes", "bokeh_depth"}:
        n_pts = 22 if ov != "bokeh_depth" else 14
        for i in range(n_pts):
            px = ((i * 193.0 + t_local * (28.0 + (i % 4) * 12.0)) % (W + 100)) - 50
            py = ((i * 127.0 + math.sin(t_local * 1.4 + i) * 26.0) % (H * 0.88))
            rad = (8.0 + (i % 4) * 6.0) if ov == "bokeh_depth" else (1.8 + (i % 3) * 0.9)
            alpha = (0.12 if ov == "bokeh_depth" else 0.42) * (0.5 + 0.5 * math.sin(t_local * 2.5 + i))
            ctx.set_source_rgba(1.0, 0.88, 0.62, alpha)
            ctx.arc(px, py, rad, 0, math.tau)
            ctx.fill()

    elif ov == "optical_scan":
        sy = (t_local * 260.0) % H
        lg = cairo.LinearGradient(0, sy - 60, 0, sy + 60)
        lg.add_color_stop_rgba(0.0, 0.0, 0.88, 1.0, 0.0)
        lg.add_color_stop_rgba(0.5, 0.0, 0.92, 1.0, 0.14)
        lg.add_color_stop_rgba(1.0, 0.0, 0.88, 1.0, 0.0)
        ctx.set_source(lg)
        ctx.rectangle(0, sy - 60, W, 120)
        ctx.fill()

    elif ov == "sunbeams":
        for k in range(3):
            sx = 280 + k * 480 + p * 60
            sg = cairo.LinearGradient(sx, 0, sx + 220, H)
            sg.add_color_stop_rgba(0.0, 1.0, 0.96, 0.84, 0.18)
            sg.add_color_stop_rgba(1.0, 1.0, 0.96, 0.84, 0.0)
            ctx.set_source(sg)
            ctx.move_to(sx, 0)
            ctx.line_to(sx + 140, 0)
            ctx.line_to(sx + 440, H)
            ctx.line_to(sx + 240, H)
            ctx.close_path()
            ctx.fill()

    elif ov == "crimson_flare":
        pulse = 0.55 + 0.45 * math.sin(t_local * 4.0)
        ey = H * 0.36
        fg = cairo.LinearGradient(W * 0.12, ey, W * 0.88, ey)
        fg.add_color_stop_rgba(0.0, 1.0, 0.12, 0.10, 0.0)
        fg.add_color_stop_rgba(0.5, 1.0, 0.24, 0.18, 0.42 * pulse)
        fg.add_color_stop_rgba(1.0, 1.0, 0.12, 0.10, 0.0)
        ctx.set_source(fg)
        ctx.rectangle(W * 0.12, ey - 10, W * 0.76, 20)
        ctx.fill()

    elif ov == "aerial_trails":
        for k in range(4):
            tx = ((t_local * (360 + k * 65) + k * 420) % (W + 300)) - 150
            ty = H * 0.45 + k * 58
            lg = cairo.LinearGradient(tx - 150, ty, tx, ty)
            lg.add_color_stop_rgba(0.0, 0.0, 0.90, 1.0, 0.0)
            lg.add_color_stop_rgba(1.0, 1.0, 0.76, 0.36, 0.72)
            ctx.set_source(lg)
            ctx.set_line_width(2.4)
            ctx.move_to(tx - 150, ty)
            ctx.line_to(tx, ty)
            ctx.stroke()

    # Subtle top-left editorial epistemic label (clean, restrained)
    ep = shot.get("epistemic_label", "ESTABLISHED_FACT")
    fade = ease_out_cubic(t_local / 0.55) * 0.72
    is_hyp = "HYPOTHETICAL" in ep
    ep_txt = "HYPOTHETICAL SCENARIO" if is_hyp else ("MEASURED BENCHMARK" if "BENCHMARK" in ep else "ESTABLISHED FACT")
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(15)
    ctx.set_source_rgba(1.0, 0.76, 0.38, fade) if is_hyp else ctx.set_source_rgba(0.72, 0.92, 1.0, fade)
    ctx.move_to(56, 52)
    ctx.show_text(ep_txt)
    ctx.new_path()

    # Restrained documentary lower-left caption (above subtitle safe zone)
    cap = shot.get("caption", "").strip()
    if cap:
        ce = ease_out_cubic((t_local - 0.25) / 0.6) * 0.90
        if ce > 0.02:
            ctx.set_font_size(19)
            ext = ctx.text_extents(cap)
            ctx.set_source_rgba(0.03, 0.05, 0.09, 0.58 * ce)
            ctx.rectangle(52, H - 152, ext.width + 28, 34)
            ctx.fill()
            ctx.set_source_rgba(1.0, 0.72, 0.30, 0.92 * ce) if is_hyp else ctx.set_source_rgba(0.0, 0.88, 1.0, 0.92 * ce)
            ctx.rectangle(52, H - 152, 4, 34)
            ctx.fill()
            ctx.set_source_rgba(0.96, 0.97, 0.99, ce)
            ctx.move_to(66, H - 128)
            ctx.show_text(cap)
            ctx.new_path()

    return np.frombuffer(surf.get_data(), dtype=np.uint8).reshape((H, W, 4)).copy()


def apply_grade(bgr: np.ndarray, grade_key: str, vignette: np.ndarray, f_idx: int, total_frames: int) -> np.ndarray:
    bg, gg, rg, contrast, bloom = GRADES.get(grade_key, (1.0, 1.0, 1.0, 1.06, 0.22))
    small = cv2.resize(bgr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    bright = cv2.threshold(small, 165, 255, cv2.THRESH_TOZERO)[1]
    glow = cv2.GaussianBlur(bright, (0, 0), sigmaX=7.5, sigmaY=7.5)
    glow_full = cv2.resize(glow, (W, H), interpolation=cv2.INTER_LINEAR)
    out = cv2.addWeighted(bgr, 1.0, glow_full, bloom, 0).astype(np.float32)

    # Filmic contrast & color-script channel gains
    out = ((out - 127.5) * contrast + 127.5) * np.array([bg, gg, rg], dtype=np.float32) * vignette

    if f_idx < 12:
        out *= f_idx / 12.0
    elif f_idx >= total_frames - 24:
        out *= max(0, total_frames - 1 - f_idx) / 24.0
    return np.clip(out, 0, 255).astype(np.uint8)


def render_shot_frame(
    shot: dict[str, Any],
    t_local: float,
    plates: dict[str, np.ndarray],
    manim_clips: dict[str, list[np.ndarray]],
) -> np.ndarray:
    dur = float(shot["duration_seconds"])
    p = ease_in_out(t_local / max(0.1, dur))
    key = shot["asset_key"]

    if key == "manim_recursive_loop" and manim_clips.get("recursive"):
        frames = manim_clips["recursive"]
        idx = min(len(frames) - 1, int(p * len(frames)))
        base = frames[idx].copy()
    elif key == "manim_finale_title":
        # Screen-blend Manim FinaleTitleOverlay cleanly over NASA golden dawn horizon!
        bg_plate = plates.get("nasa_earth_horizon_gold", make_procedural_fallback(key))
        base = camera_warp(bg_plate, 1.02 + 0.03 * p, 0.0, 0.0)
        # Soft darken for cinema title contrast
        base = (base.astype(np.float32) * 0.72).astype(np.uint8)
        m_frames = manim_clips.get("finale", [])
        if m_frames:
            idx = min(len(m_frames) - 1, int(clamp01(t_local / dur) * len(m_frames)))
            # Additive/screen blend black-background Manim text over sunrise!
            base = np.clip(base.astype(np.float32) + m_frames[idx].astype(np.float32), 0, 255).astype(np.uint8)
    else:
        raw = plates.get(key, make_procedural_fallback(key))
        cam = shot.get("camera", {})
        z0, z1 = cam.get("zoom", [1.0, 1.08])
        x0, x1 = cam.get("pan_x", [0.0, 0.0])
        y0, y1 = cam.get("pan_y", [0.0, 0.0])
        base = camera_warp(raw, z0 + (z1 - z0) * p, x0 + (x1 - x0) * p, y0 + (y1 - y0) * p)

    ov_bgra = render_overlay_bgra(shot, t_local, dur)
    a = ov_bgra[:, :, 3:4].astype(np.float32) / 255.0
    out = base.astype(np.float32) * (1.0 - a) + ov_bgra[:, :, :3].astype(np.float32)
    return np.clip(out, 0, 255).astype(np.uint8)


def render_chunk(args: tuple[int, int, int, dict[str, Any], str, str]) -> str:
    chunk_id, sf, ef, csf, build_dir_str, out_mp4 = args
    build_dir = Path(build_dir_str)

    # Load all licensed plates + Blender 5.0 plates
    plates: dict[str, np.ndarray] = {}
    for folder in [build_dir / "licensed_assets", build_dir / "blender_plates"]:
        if folder.exists():
            for fp in folder.iterdir():
                if fp.suffix.lower() in {".jpg", ".png"}:
                    im = cv2.imread(str(fp), cv2.IMREAD_COLOR)
                    if im is not None:
                        if im.shape[1] != W or im.shape[0] != H:
                            im = cv2.resize(im, (W, H), interpolation=cv2.INTER_LINEAR)
                        plates[fp.stem] = im

    # Load real Manim rendered clips
    manim_dir = build_dir / "manim_out"
    rec_mp4 = next(manim_dir.rglob("RecursiveSelfImprovement.mp4"), None) if manim_dir.exists() else None
    fin_mp4 = next(manim_dir.rglob("FinaleTitleOverlay.mp4"), None) if manim_dir.exists() else None
    manim_clips = {
        "recursive": load_video_frames(rec_mp4),
        "finale": load_video_frames(fin_mp4),
    }

    shots = csf["shots"]
    total_dur = float(csf["output"]["target_duration_seconds"])
    total_frames = int(round(total_dur * FPS))

    windows = []
    cur = 0.0
    for idx, sh in enumerate(shots):
        d = float(sh["duration_seconds"])
        windows.append((idx, sh, cur, cur + d))
        cur += d

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W * 0.5) / (W * 0.5)
    ny = (yy - H * 0.5) / (H * 0.5)
    vignette = (1.0 - 0.22 * (nx * nx + ny * ny)).clip(0.72, 1.0)[:, :, None]

    cmd = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p", out_mp4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None

    for f in range(sf, ef):
        t = f / FPS
        active = windows[-1]
        for w in windows:
            if w[2] <= t < w[3]:
                active = w
                break
        idx, sh, s0, s1 = active
        frame = render_shot_frame(sh, t - s0, plates, manim_clips)

        # Smooth motivated cross-dissolve (hard cut into Act IV SHOT-15 for dramatic impact!)
        if idx + 1 < len(windows) and (s1 - t) < DISSOLVE_S and windows[idx + 1][1]["shot_id"] != "SHOT-15":
            n_idx, n_sh, n_s0, _ = windows[idx + 1]
            alpha = clamp01(1.0 - (s1 - t) / DISSOLVE_S)
            nf = render_shot_frame(n_sh, max(0.0, t - n_s0), plates, manim_clips)
            frame = cv2.addWeighted(frame, 1.0 - alpha, nf, alpha, 0)

        frame = apply_grade(frame, sh.get("grade", "golden_orbital"), vignette, f, total_frames)
        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg chunk {chunk_id} failed ({rc})")
    return out_mp4


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: render_v19_documentary.py <project.csf.json> <build_dir>")
        return 1
    csf = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    build_dir = Path(sys.argv[2])
    total_frames = int(round(float(csf["output"]["target_duration_seconds"]) * FPS))
    workers = max(1, min(4, os.cpu_count() or 2))

    chunk_dir = build_dir / "video_chunks"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    chunk_size = math.ceil(total_frames / workers)

    jobs = []
    for i in range(workers):
        sf = i * chunk_size
        ef = min(total_frames, (i + 1) * chunk_size)
        if sf < ef:
            jobs.append((i, sf, ef, csf, str(build_dir), str(chunk_dir / f"chunk_{i:02d}.mp4")))

    print(f"[V19Compositor] Rendering {total_frames} frames across 18 shots ({len(jobs)} workers)...")
    with ProcessPoolExecutor(max_workers=len(jobs)) as ex:
        chunk_paths = list(ex.map(render_chunk, jobs))

    concat_list = chunk_dir / "concat.txt"
    concat_list.write_text("\n".join(f"file '{Path(p).resolve()}'" for p in chunk_paths) + "\n", encoding="utf-8")
    out_silent = build_dir / "video_silent_1080p.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(out_silent)], check=True, capture_output=True, text=True)
    print(f"[V19Compositor] Assembled 18-shot 1080p 30 FPS cinema master -> {out_silent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

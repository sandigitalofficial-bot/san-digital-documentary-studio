#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V18.0)
Hybrid Cinematic 2D/2.5D Compositor, Animated Character & Atmospheric Lighting Engine
- Integrates actual Blender 3D Cycles plates + Grease Pencil + Manim kinetic typography
- Diverse per-scene color psychology, volumetric light shafts, water reflections, animated characters
- Zero PowerPoint headers or repetitive dark grids: pure visual documentary storytelling
- Multiprocessing 1920x1080 @ 30 FPS (1800 frames)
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
TRANSITION_S = 0.55


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def ease_out_cubic(x: float) -> float:
    x = clamp01(x)
    return 1.0 - (1.0 - x) ** 3


def ease_in_out_sine(x: float) -> float:
    x = clamp01(x)
    return -(math.cos(math.pi * x) - 1.0) / 2.0


def camera_transform_bgr(img: np.ndarray, zoom: float, pan_x: float, pan_y: float) -> np.ndarray:
    """Apply smooth subpixel virtual camera dolly & pan to a 1920x1080 plate."""
    cx, cy = W * 0.5, H * 0.5
    M = np.array(
        [
            [zoom, 0.0, cx * (1.0 - zoom) + pan_x],
            [0.0, zoom, cy * (1.0 - zoom) + pan_y],
        ],
        dtype=np.float32,
    )
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def cairo_to_bgr(surface: cairo.ImageSurface) -> np.ndarray:
    buf = np.frombuffer(surface.get_data(), dtype=np.uint8).reshape((H, W, 4))
    return buf[:, :, :3].copy()


def cairo_to_bgra(surface: cairo.ImageSurface) -> np.ndarray:
    return np.frombuffer(surface.get_data(), dtype=np.uint8).reshape((H, W, 4)).copy()


def alpha_composite_bgra_over_bgr(base_bgr: np.ndarray, over_bgra: np.ndarray) -> np.ndarray:
    """Alpha-blend premultiplied Cairo BGRA overlay over a BGR plate."""
    a = over_bgra[:, :, 3:4].astype(np.float32) / 255.0
    out = base_bgr.astype(np.float32) * (1.0 - a) + over_bgra[:, :, :3].astype(np.float32)
    return np.clip(out, 0, 255).astype(np.uint8)


def draw_subtle_epistemic_tag(ctx: cairo.Context, label: str, t_local: float) -> None:
    """Ultra-minimal cinema editorial label (60% opacity, no loud HUD chrome)."""
    fade = ease_out_cubic(t_local / 0.8) * 0.65
    is_hyp = "HYPOTHETICAL" in label.upper()
    txt = "HYPOTHETICAL SCENARIO" if is_hyp else ("MEASURED BENCHMARK" if "BENCHMARK" in label.upper() else "ESTABLISHED FACT")
    ctx.save()
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(15)
    ctx.set_source_rgba(1.0, 0.72, 0.36, fade) if is_hyp else ctx.set_source_rgba(0.62, 0.90, 1.0, fade)
    ctx.move_to(56, 54)
    ctx.show_text(txt)
    ctx.new_path()
    ctx.restore()


def draw_human_silhouette(
    ctx: cairo.Context,
    foot_x: float,
    foot_y: float,
    scale: float,
    t: float,
    rim_rgba: tuple[float, float, float, float],
    reaching: bool = False,
) -> None:
    """Stylized animated 2D human figure with gentle breathing & swaying cloak."""
    ctx.save()
    ctx.translate(foot_x, foot_y)
    ctx.scale(scale, scale)
    breath = math.sin(t * 2.1) * 1.8
    sway = math.sin(t * 1.6) * 5.0

    # Body + flowing cloak
    ctx.set_source_rgba(0.03, 0.03, 0.05, 0.96)
    ctx.move_to(-24, 0)
    ctx.curve_to(-34 + sway * 0.6, -55, -26, -125, -18, -165 + breath)
    ctx.line_to(16, -165 + breath)
    ctx.curve_to(24, -120, 32 + sway, -55, 22 + sway * 0.4, 0)
    ctx.close_path()
    ctx.fill()

    # Optional reaching arm toward light orb
    if reaching:
        ctx.set_line_width(11.0)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(12, -148 + breath)
        ctx.curve_to(48, -158 + breath, 76, -172 + breath, 96, -186 + math.sin(t * 1.8) * 3.0)
        ctx.stroke()

    # Head & neck
    ctx.arc(0, -190 + breath, 19.5, 0, math.tau)
    ctx.fill()

    # Golden/Warm cinematic rim light along back edge
    ctx.set_source_rgba(*rim_rgba)
    ctx.set_line_width(2.4)
    ctx.arc(2, -190 + breath, 20.0, -math.pi * 0.65, math.pi * 0.35)
    ctx.stroke()
    ctx.new_path()
    ctx.restore()


# ---------------------------------------------------------------------------
# 8 V18.0 CINEMATIC SCENE RENDERERS
# ---------------------------------------------------------------------------

def render_v18_scene_01_origins(t_local: float, dur: float, t_global: float, plates: dict[str, np.ndarray]) -> np.ndarray:
    """Scene 1: Warm Golden-Hour Savanna Twilight + Animated Human Silhouette + Rising Star Constellation."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    p = clamp01(t_local / dur)

    # Rich warm twilight sky gradient (indigo zenith -> amber horizon)
    sky = cairo.LinearGradient(0, 0, 0, H * 0.85)
    sky.add_color_stop_rgb(0.0, 0.04, 0.06, 0.16)
    sky.add_color_stop_rgb(0.45, 0.14, 0.11, 0.24)
    sky.add_color_stop_rgb(0.78, 0.56, 0.25, 0.16)
    sky.add_color_stop_rgb(1.0, 0.92, 0.54, 0.22)
    ctx.set_source(sky)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    # Warm setting sun glow behind horizon
    sun_y = H * 0.78 + p * 35.0
    sg = cairo.RadialGradient(W * 0.55, sun_y, 20, W * 0.55, sun_y, 580)
    sg.add_color_stop_rgba(0.0, 1.0, 0.88, 0.56, 0.92)
    sg.add_color_stop_rgba(0.35, 0.98, 0.50, 0.18, 0.45)
    sg.add_color_stop_rgba(1.0, 0.95, 0.35, 0.12, 0.0)
    ctx.set_source(sg)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    # Upper sky starfield + emerging neural constellation
    stars = []
    for i in range(65):
        sx = (i * 173.7 + 90) % W
        sy = (i * 89.3 + 40) % (H * 0.56)
        twinkle = 0.35 + 0.65 * math.sin(t_local * 2.2 + i)
        r = 1.4 + (i % 3) * 0.9
        ctx.set_source_rgba(0.95, 0.96, 1.0, twinkle * 0.85)
        ctx.arc(sx, sy, r, 0, math.tau)
        ctx.fill()
        if i < 20:
            stars.append((sx, sy))

    # Subtle constellation lines fading in gently (metaphor for emerging intelligence)
    c_alpha = ease_out_cubic((t_local - 1.5) / 2.5) * 0.32
    if c_alpha > 0.01:
        ctx.set_source_rgba(0.45, 0.90, 1.0, c_alpha)
        ctx.set_line_width(1.3)
        for i in range(len(stars)):
            for j in range(i + 1, len(stars)):
                d = math.hypot(stars[i][0] - stars[j][0], stars[i][1] - stars[j][1])
                if d < 280:
                    ctx.move_to(*stars[i])
                    ctx.line_to(*stars[j])
                    ctx.stroke()

    # 3 layered parallax mountain / savanna ridges
    ridge_specs = [
        (0.70, 58, 0.0022, 12.0, (0.16, 0.10, 0.16, 0.92)),
        (0.77, 48, 0.0031, 28.0, (0.09, 0.06, 0.10, 0.96)),
        (0.84, 34, 0.0040, 52.0, (0.03, 0.03, 0.05, 1.00)),
    ]
    for base_frac, amp, freq, shift_speed, col in ridge_specs:
        ctx.set_source_rgba(*col)
        ctx.move_to(0, H)
        for x in range(0, W + 40, 32):
            y = H * base_frac + math.sin((x + t_local * shift_speed) * freq) * amp + math.cos((x + t_local * shift_speed) * freq * 1.9) * (amp * 0.45)
            ctx.line_to(x, y)
        ctx.line_to(W, H)
        ctx.close_path()
        ctx.fill()

    # Lone animated human figure on foreground left-third ridge (rule of thirds!)
    draw_human_silhouette(ctx, W * 0.28 + p * 18.0, H * 0.875, 1.15, t_local, (1.0, 0.72, 0.32, 0.85))

    # Golden rising fireflies / embers
    for i in range(28):
        fx = (i * 191.0 + math.sin(t_local * 1.3 + i) * 35.0) % W
        fy = H * 0.92 - ((t_local * (28 + (i % 5) * 9) + i * 37) % (H * 0.72))
        fa = 0.45 + 0.55 * math.sin(t_local * 3.5 + i)
        ctx.set_source_rgba(1.0, 0.82, 0.38, fa * 0.78)
        ctx.arc(fx, fy, 2.2 + (i % 3) * 0.8, 0, math.tau)
        ctx.fill()

    # Minimalist cinema opening title (clean, floating, zero boxes)
    te = ease_out_cubic((t_local - 0.6) / 1.4)
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(58)
    for txt, y_pos, col in [
        ("WHAT IF ARTIFICIAL INTELLIGENCE", H * 0.34, (0.98, 0.97, 0.95, 0.95 * te)),
        ("SURPASSES HUMAN INTELLIGENCE?", H * 0.42, (1.0, 0.78, 0.42, 0.96 * te)),
    ]:
        ext = ctx.text_extents(txt)
        ctx.set_source_rgba(*col)
        ctx.move_to(W * 0.56 - ext.width / 2, y_pos + (1 - te) * 16)
        ctx.show_text(txt)
        ctx.new_path()

    draw_subtle_epistemic_tag(ctx, "ESTABLISHED_FACT", t_local)
    return cairo_to_bgr(surface)


def render_v18_scene_02_blender_neural(t_local: float, dur: float, t_global: float, plates: dict[str, np.ndarray]) -> np.ndarray:
    """Scene 2: Blender 3D Volumetric Neural Cathedral + Live 2.5D Optical Arcs & Bokeh."""
    p = ease_in_out_sine(t_local / dur)
    base = camera_transform_bgr(plates["plate_02_neural_cathedral.png"], zoom=1.00 + 0.13 * p, pan_x=0.0, pan_y=-14.0 * p)

    ov = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(ov)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    # Volumetric sapphire god-rays streaming down from cathedral ceiling
    for k in range(5):
        rx = W * (0.18 + k * 0.16) + math.sin(t_local * 0.4 + k) * 28
        rg = cairo.LinearGradient(rx, 0, rx + 120, H * 0.85)
        rg.add_color_stop_rgba(0.0, 0.0, 0.85, 1.0, 0.16)
        rg.add_color_stop_rgba(1.0, 0.0, 0.85, 1.0, 0.0)
        ctx.set_source(rg)
        ctx.move_to(rx - 40, 0)
        ctx.line_to(rx + 60, 0)
        ctx.line_to(rx + 260, H * 0.88)
        ctx.line_to(rx + 40, H * 0.88)
        ctx.close_path()
        ctx.fill()

    # Live electrical data pulses streaking from central core outward in 3D perspective
    cx, cy = W * 0.5, H * 0.44
    for i in range(18):
        ang = (i / 18.0) * math.tau + t_local * 0.18
        u = (t_local * 0.9 + i * 0.17) % 1.0
        r0 = 60 + u * 620
        r1 = r0 + 75
        x0, y0 = cx + math.cos(ang) * r0, cy + math.sin(ang) * r0 * 0.65
        x1, y1 = cx + math.cos(ang) * r1, cy + math.sin(ang) * r1 * 0.65
        col = (1.0, 0.55, 0.18) if i % 3 == 0 else (0.0, 0.92, 1.0)
        ctx.set_source_rgba(*col, (1.0 - u) * 0.85)
        ctx.set_line_width(2.5)
        ctx.move_to(x0, y0)
        ctx.line_to(x1, y1)
        ctx.stroke()

    # Soft drifting foreground lens bokeh orbs
    for i in range(14):
        bx = ((i * 223 + t_local * 45 * (1 + i % 3)) % (W + 160)) - 80
        by = (i * 137 + math.sin(t_local + i) * 30) % H
        br = 10 + (i % 4) * 8
        ctx.set_source_rgba(0.15, 0.88, 1.0, 0.14)
        ctx.arc(bx, by, br, 0, math.tau)
        ctx.fill()

    draw_subtle_epistemic_tag(ctx, "ESTABLISHED_FACT", t_local)
    return alpha_composite_bgra_over_bgr(base, cairo_to_bgra(ov))


def render_v18_scene_03_blender_crossing(t_local: float, dur: float, t_global: float, plates: dict[str, np.ndarray]) -> np.ndarray:
    """Scene 3: Blender 3D Macro Chiaroscuro (Chess King + Folded 3D Protein) + Subtle Editorial Whispers."""
    p = ease_in_out_sine(t_local / dur)
    base = camera_transform_bgr(plates["plate_03_protein_chess.png"], zoom=1.02 + 0.08 * p, pan_x=-34.0 * (p - 0.5), pan_y=0.0)

    ov = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(ov)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    # Drifting illuminated dust motes in museum key light
    for i in range(36):
        dx = ((i * 157 + t_local * 22.0) % W)
        dy = ((i * 109 + math.sin(t_local * 1.1 + i) * 24.0) % (H * 0.85))
        ctx.set_source_rgba(1.0, 0.86, 0.62, 0.25 + 0.25 * math.sin(t_local * 2.5 + i))
        ctx.arc(dx, dy, 1.8 + (i % 3) * 0.8, 0, math.tau)
        ctx.fill()

    # Subtle glowing molecular energy halo pulsing gently around right-side 3D protein
    pulse = 0.18 + 0.10 * math.sin(t_local * 3.0)
    pg = cairo.RadialGradient(W * 0.68, H * 0.48, 20, W * 0.68, H * 0.48, 320)
    pg.add_color_stop_rgba(0.0, 0.0, 0.90, 1.0, pulse)
    pg.add_color_stop_rgba(1.0, 0.0, 0.90, 1.0, 0.0)
    ctx.set_source(pg)
    ctx.arc(W * 0.68, H * 0.48, 320, 0, math.tau)
    ctx.fill()

    # Subtle editorial milestone stamps (cinematic lower-third captions, NOT a chart!)
    stamps = [
        (0.6, "1997  ·  DEEP BLUE", W * 0.27, H * 0.82),
        (2.4, "2016  ·  ALPHAGO", W * 0.50, H * 0.82),
        (4.2, "2021  ·  ALPHAFOLD 2", W * 0.72, H * 0.82),
    ]
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(20)
    for t0, label, sx, sy in stamps:
        a = ease_out_cubic((t_local - t0) / 0.8)
        if a > 0.02:
            ext = ctx.text_extents(label)
            ctx.set_source_rgba(0.96, 0.94, 0.90, 0.86 * a)
            ctx.move_to(sx - ext.width / 2, sy + (1 - a) * 10)
            ctx.show_text(label)
            ctx.new_path()

    draw_subtle_epistemic_tag(ctx, "MEASURED_BENCHMARK", t_local)
    return alpha_composite_bgra_over_bgr(base, cairo_to_bgra(ov))


def render_v18_scene_04_human_vs_datacenter(t_local: float, dur: float, t_global: float, plates: dict[str, np.ndarray]) -> np.ndarray:
    """Scene 4: Chiaroscuro Split — Expressive Animated Human Profile (20W) vs. Hyper-Scale Server Corridor."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    p = clamp01(t_local / dur)

    # LEFT HALF: Warm amber studio chiaroscuro
    lg = cairo.RadialGradient(W * 0.28, H * 0.48, 30, W * 0.25, H * 0.5, W * 0.42)
    lg.add_color_stop_rgb(0.0, 0.34, 0.16, 0.06)
    lg.add_color_stop_rgb(0.6, 0.10, 0.05, 0.03)
    lg.add_color_stop_rgb(1.0, 0.03, 0.02, 0.02)
    ctx.set_source(lg)
    ctx.rectangle(0, 0, W * 0.5, H)
    ctx.fill()

    # Illustrated human head & shoulders in dramatic profile (facing right)
    breath = math.sin(t_local * 2.0) * 3.0
    hx, hy = W * 0.24, H * 0.52 + breath
    ctx.save()
    ctx.translate(hx, hy)
    ctx.set_source_rgba(0.05, 0.03, 0.03, 0.96)
    # Sculpted profile silhouette (crown -> forehead -> nose -> lips -> chin -> neck -> shoulders)
    ctx.move_to(-140, 380)
    ctx.curve_to(-120, 210, -85, 150, -55, 120)   # back shoulder/neck
    ctx.curve_to(-95, 50, -135, -45, -105, -145) # back of head
    ctx.curve_to(-75, -245, 45, -265, 118, -195) # crown -> forehead
    ctx.curve_to(138, -155, 134, -110, 162, -62) # nose bridge & tip
    ctx.curve_to(146, -42, 136, -24, 144, -6)    # upper lip
    ctx.curve_to(134, 14, 142, 34, 122, 68)      # lower lip & chin
    ctx.curve_to(92, 92, 62, 108, 56, 155)       # jaw & throat
    ctx.curve_to(110, 195, 165, 250, 195, 380)   # front shoulder
    ctx.close_path()
    ctx.fill()

    # Warm candlelit rim highlight along profile contour
    ctx.set_source_rgba(1.0, 0.68, 0.28, 0.88)
    ctx.set_line_width(3.2)
    ctx.move_to(50, -235)
    ctx.curve_to(105, -220, 134, -155, 162, -62)
    ctx.curve_to(146, -42, 136, -24, 144, -6)
    ctx.curve_to(134, 14, 142, 34, 122, 68)
    ctx.stroke()
    ctx.new_path()

    # Subtle animated eye blink
    blink = 1.0 if (t_local % 3.8) > 0.14 else 0.15
    ctx.set_source_rgba(1.0, 0.78, 0.45, 0.75)
    ctx.save()
    ctx.translate(92, -105)
    ctx.scale(1.0, blink)
    ctx.arc(0, 0, 5.5, 0, math.tau)
    ctx.fill()
    ctx.restore()

    # Translucent luminous organic neural light-tree glowing inside cranium
    for i in range(24):
        ang = i * 2.399 + t_local * 0.22
        r = 18 + (i % 6) * 14
        nx = -12 + math.cos(ang) * r * 1.15
        ny = -130 + math.sin(ang) * r * 0.85
        g = 0.4 + 0.6 * math.sin(t_local * 3.2 + i)
        ctx.set_source_rgba(1.0, 0.72, 0.25, g * 0.85)
        ctx.arc(nx, ny, 3.2 + 1.8 * g, 0, math.tau)
        ctx.fill()
        if i > 0:
            prev_a = (i - 1) * 2.399 + t_local * 0.22
            pr = 18 + ((i - 1) % 6) * 14
            ctx.set_source_rgba(1.0, 0.58, 0.18, 0.24)
            ctx.set_line_width(1.2)
            ctx.move_to(nx, ny)
            ctx.line_to(-12 + math.cos(prev_a) * pr * 1.15, -130 + math.sin(prev_a) * pr * 0.85)
            ctx.stroke()
    ctx.restore()

    # RIGHT HALF: Towering 1-Point Perspective Volumetric Hyper-Scale Server Corridor
    ctx.save()
    ctx.rectangle(W * 0.5, 0, W * 0.5, H)
    ctx.clip()
    rg = cairo.LinearGradient(W * 0.5, 0, W, H)
    rg.add_color_stop_rgb(0.0, 0.02, 0.07, 0.14)
    rg.add_color_stop_rgb(0.6, 0.01, 0.04, 0.09)
    rg.add_color_stop_rgb(1.0, 0.01, 0.02, 0.05)
    ctx.set_source(rg)
    ctx.rectangle(W * 0.5, 0, W * 0.5, H)
    ctx.fill()

    vx, vy = W * 0.75, H * 0.48
    # Receding server rack bays in perspective
    for d_i in range(10):
        z = ((d_i / 10.0) + p * 0.22) % 1.0
        scale_z = 0.12 + (z ** 1.8) * 1.15
        half_w = 460 * scale_z
        half_h = 440 * scale_z
        alpha = clamp01(z * 1.3)
        ctx.set_source_rgba(0.0, 0.85, 1.0, 0.28 * alpha)
        ctx.set_line_width(1.8 * scale_z + 0.8)
        ctx.rectangle(vx - half_w, vy - half_h, half_w * 2, half_h * 2)
        ctx.stroke()

        # Glowing server rack LEDs along left and right corridor walls
        for side in (-1, 1):
            rx = vx + side * half_w * 0.92
            for row in range(6):
                ry = vy - half_h * 0.72 + row * (half_h * 0.28)
                blink_led = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t_local * 7.0 + d_i * 1.7 + row))
                ctx.set_source_rgba(0.0, 0.92, 1.0, blink_led * alpha)
                ctx.rectangle(rx - 8 * scale_z, ry, 16 * scale_z, 5 * scale_z)
                ctx.fill()

    # Vanishing point volumetric cyan light bloom
    vg = cairo.RadialGradient(vx, vy, 8, vx, vy, 260)
    vg.add_color_stop_rgba(0.0, 0.55, 0.96, 1.0, 0.65)
    vg.add_color_stop_rgba(1.0, 0.0, 0.75, 1.0, 0.0)
    ctx.set_source(vg)
    ctx.arc(vx, vy, 260, 0, math.tau)
    ctx.fill()
    ctx.restore()

    # Subtle glowing seam between the two worlds
    ctx.set_source_rgba(0.95, 0.95, 0.98, 0.35)
    ctx.set_line_width(1.5)
    ctx.move_to(W * 0.5, 0)
    ctx.line_to(W * 0.5, H)
    ctx.stroke()

    # Subtle minimal captions (20 WATTS vs MEGAWATTS)
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(22)
    for txt, tx, col in [
        ("86 BILLION NEURONS  ·  20 WATTS", W * 0.25, (1.0, 0.76, 0.42, 0.88)),
        ("HYPER-SCALE SILICON  ·  MEGAWATTS", W * 0.75, (0.35, 0.92, 1.0, 0.88)),
    ]:
        ext = ctx.text_extents(txt)
        ctx.set_source_rgba(*col)
        ctx.move_to(tx - ext.width / 2, H * 0.86)
        ctx.show_text(txt)
        ctx.new_path()

    draw_subtle_epistemic_tag(ctx, "ESTABLISHED_FACT", t_local)
    return cairo_to_bgr(surface)


def render_v18_scene_05_futuristic_megacity(t_local: float, dur: float, t_global: float, plates: dict[str, np.ndarray]) -> np.ndarray:
    """Scene 5: Atmospheric Twilight Futuristic Megacity + Shimmering Water + Blender 3D Orbital Nexus."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    p = clamp01(t_local / dur)

    # Atmospheric twilight-haze sky
    sky = cairo.LinearGradient(0, 0, 0, H * 0.78)
    sky.add_color_stop_rgb(0.0, 0.03, 0.07, 0.16)
    sky.add_color_stop_rgb(0.55, 0.08, 0.18, 0.30)
    sky.add_color_stop_rgb(0.82, 0.36, 0.28, 0.26)
    sky.add_color_stop_rgb(1.0, 0.04, 0.08, 0.14)
    ctx.set_source(sky)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    # Drifting volumetric twilight clouds
    for i in range(7):
        cx_c = ((i * 340 + t_local * 24.0) % (W + 500)) - 250
        cy_c = 170 + (i % 3) * 95
        cg = cairo.RadialGradient(cx_c, cy_c, 20, cx_c, cy_c, 240)
        cg.add_color_stop_rgba(0.0, 0.55, 0.72, 0.85, 0.16)
        cg.add_color_stop_rgba(1.0, 0.10, 0.22, 0.35, 0.0)
        ctx.set_source(cg)
        ctx.save()
        ctx.translate(cx_c, cy_c)
        ctx.scale(2.0, 0.45)
        ctx.arc(0, 0, 140, 0, math.tau)
        ctx.fill()
        ctx.restore()

    # Composite Blender 3D RGBA Orbital Nexus hovering majestically over skyline
    base_bgr = cairo_to_bgr(surface)
    nexus = plates["plate_05_orbital_nexus.png"]
    # Gently float & scale up the 3D nexus
    zoom_n = 0.72 + 0.14 * ease_out_cubic(p)
    pan_yn = -150.0 - 28.0 * p
    M = np.array(
        [[zoom_n, 0.0, W * 0.5 * (1.0 - zoom_n)], [0.0, zoom_n, H * 0.5 * (1.0 - zoom_n) + pan_yn]],
        dtype=np.float32,
    )
    nexus_warped = cv2.warpAffine(nexus, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    # Premultiply check: Blender PNG is straight alpha -> convert to premultiplied blend
    na = nexus_warped[:, :, 3:4].astype(np.float32) / 255.0
    base_bgr = np.clip(base_bgr.astype(np.float32) * (1.0 - na) + nexus_warped[:, :, :3].astype(np.float32) * na, 0, 255).astype(np.uint8)

    # Foreground 2.5D architectural metropolis + shimmering water reflections
    ov = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(ov)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    water_y = H * 0.78

    for l_idx, (speed, max_h, b_col, win_col) in enumerate([
        (0.25, 290, (0.06, 0.12, 0.20, 0.88), (0.35, 0.88, 1.0, 0.45)),
        (0.55, 230, (0.04, 0.07, 0.13, 0.95), (1.0, 0.72, 0.32, 0.72)),
        (0.95, 165, (0.02, 0.04, 0.08, 1.00), (0.0, 0.92, 1.0, 0.85)),
    ]):
        shift = (t_local * 48.0 * speed) % 150.0
        for i in range(-1, 16):
            bx = i * 150 - shift
            bh = 80 + ((i * 83 + l_idx * 37) % max_h)
            bw = 78 + ((i * 23) % 44)
            by = water_y - bh
            ctx.set_source_rgba(*b_col)
            ctx.rectangle(bx, by, bw, bh)
            ctx.fill()
            # Spire silhouette on tall towers
            if bh > 190:
                ctx.move_to(bx + bw * 0.5, by - 48)
                ctx.line_to(bx + bw * 0.44, by)
                ctx.line_to(bx + bw * 0.56, by)
                ctx.close_path()
                ctx.fill()
            # Glowing architectural windows
            ctx.set_source_rgba(*win_col)
            for wy in range(int(by + 16), int(water_y - 12), 18):
                if (wy + i) % 3 != 0:
                    ctx.rectangle(bx + 10, wy, bw - 20, 3.0)
                    ctx.fill()

    # Shimmering twilight bay water along bottom
    wg = cairo.LinearGradient(0, water_y, 0, H)
    wg.add_color_stop_rgba(0.0, 0.04, 0.09, 0.16, 0.96)
    wg.add_color_stop_rgba(1.0, 0.01, 0.03, 0.06, 1.0)
    ctx.set_source(wg)
    ctx.rectangle(0, water_y, W, H - water_y)
    ctx.fill()

    # Animated horizontal light reflections shimmering on water
    for i in range(44):
        ry = water_y + 10 + (i * 5.2)
        rw = 45 + (i % 7) * 32
        rx = (i * 197 + math.sin(t_local * 2.5 + i) * 18.0) % W
        col = (0.0, 0.88, 1.0, 0.35) if i % 2 == 0 else (1.0, 0.68, 0.28, 0.32)
        ctx.set_source_rgba(*col)
        ctx.rectangle(rx - rw / 2, ry, rw, 2.2)
        ctx.fill()

    # Sweeping autonomous aerial light-trails
    for k in range(5):
        tx = ((t_local * (320 + k * 55) + k * 390) % (W + 300)) - 150
        ty = 520 + k * 36
        lg = cairo.LinearGradient(tx - 140, ty, tx, ty)
        lg.add_color_stop_rgba(0.0, 0.0, 0.9, 1.0, 0.0)
        lg.add_color_stop_rgba(1.0, 1.0, 0.78, 0.38, 0.90)
        ctx.set_source(lg)
        ctx.set_line_width(2.6)
        ctx.move_to(tx - 140, ty)
        ctx.line_to(tx, ty)
        ctx.stroke()

    draw_subtle_epistemic_tag(ctx, "HYPOTHETICAL_SCENARIO", t_local)
    return alpha_composite_bgra_over_bgr(base_bgr, cairo_to_bgra(ov))


def render_v18_scene_06_daylight_renaissance(t_local: float, dur: float, t_global: float, plates: dict[str, np.ndarray]) -> np.ndarray:
    """Scene 6: Bright Sunlit Clean-Future Bio-Laboratory + Human Scientist & Sleek Robot Assistant."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    p = clamp01(t_local / dur)

    # Bright sunlit daylight sky visible through panoramic laboratory glass
    sky = cairo.LinearGradient(0, 0, 0, H * 0.75)
    sky.add_color_stop_rgb(0.0, 0.56, 0.82, 0.94)
    sky.add_color_stop_rgb(0.55, 0.86, 0.93, 0.96)
    sky.add_color_stop_rgb(1.0, 0.98, 0.92, 0.80)
    ctx.set_source(sky)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    # Distant gleaming clean-energy domes & hills outside the glass
    ctx.set_source_rgba(0.42, 0.66, 0.68, 0.55)
    ctx.move_to(0, H * 0.66)
    for x in range(0, W + 40, 40):
        ctx.line_to(x, H * 0.63 + math.sin((x - p * 60) * 0.003) * 28)
    ctx.line_to(W, H * 0.78)
    ctx.line_to(0, H * 0.78)
    ctx.close_path()
    ctx.fill()

    # Clean glass domes on horizon
    for dx, dr in [(360, 75), (540, 52), (1480, 88), (1650, 58)]:
        ctx.set_source_rgba(0.95, 0.98, 1.0, 0.72)
        ctx.arc(dx - p * 35, H * 0.66, dr, math.pi, math.tau)
        ctx.fill()

    # Architectural panoramic window mullions
    ctx.set_source_rgba(0.84, 0.88, 0.92, 0.95)
    for mx in range(160, W, 380):
        ctx.rectangle(mx - p * 45, 0, 18, H * 0.76)
        ctx.fill()

    # Polished ivory-slate laboratory floor
    fg = cairo.LinearGradient(0, H * 0.74, 0, H)
    fg.add_color_stop_rgb(0.0, 0.84, 0.89, 0.92)
    fg.add_color_stop_rgb(1.0, 0.62, 0.72, 0.78)
    ctx.set_source(fg)
    ctx.rectangle(0, H * 0.74, W, H * 0.26)
    ctx.fill()

    # Diagonal golden volumetric sunbeams streaming across lab
    for k in range(4):
        sx = 220 + k * 420 + p * 30
        sg = cairo.LinearGradient(sx, 0, sx + 260, H)
        sg.add_color_stop_rgba(0.0, 1.0, 0.96, 0.82, 0.24)
        sg.add_color_stop_rgba(1.0, 1.0, 0.96, 0.82, 0.0)
        ctx.set_source(sg)
        ctx.move_to(sx, 0)
        ctx.line_to(sx + 160, 0)
        ctx.line_to(sx + 480, H)
        ctx.line_to(sx + 260, H)
        ctx.close_path()
        ctx.fill()

    # Center floating holographic molecular helix (teal/gold daylight projection)
    hcx, hy0 = W * 0.50, 260.0
    for i in range(14):
        u = i / 13.0
        y = hy0 + u * 380
        ph = u * math.tau * 1.4 + t_local * 2.2
        x1 = hcx + math.sin(ph) * 85
        x2 = hcx - math.sin(ph) * 85
        ctx.set_source_rgba(0.0, 0.58, 0.72, 0.65)
        ctx.set_line_width(2.5)
        ctx.move_to(x1, y)
        ctx.line_to(x2, y)
        ctx.stroke()
        ctx.set_source_rgba(0.0, 0.68, 0.82, 0.95)
        ctx.arc(x1, y, 7.5, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgba(0.92, 0.48, 0.12, 0.95)
        ctx.arc(x2, y, 7.5, 0, math.tau)
        ctx.fill()

    # LEFT: Animated Human Scientist silhouette examining molecular hologram
    draw_human_silhouette(ctx, W * 0.34, H * 0.86, 1.55, t_local, (1.0, 0.88, 0.62, 0.9), reaching=True)

    # RIGHT: Sleek Articulated Humanoid Robot Assistant (brushed titanium & cyan visor for crisp daylight contrast)
    rx, ry = W * 0.66, H * 0.86
    ctx.save()
    ctx.translate(rx, ry)
    bob = math.sin(t_local * 2.0 + 1.0) * 3.0
    # Torso & legs (sleek slate-titanium metallic silhouette)
    ctx.set_source_rgba(0.16, 0.22, 0.30, 0.98)
    ctx.rectangle(-28, -242 + bob, 56, 128)
    ctx.fill()
    ctx.set_line_width(18.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(-14, -115 + bob)
    ctx.line_to(-18, 0)
    ctx.move_to(14, -115 + bob)
    ctx.line_to(18, 0)
    ctx.stroke()
    # Articulated arm gesturing toward hologram
    ctx.move_to(-26, -220 + bob)
    ctx.line_to(-85, -245 + bob)
    ctx.line_to(-132, -265 + math.sin(t_local * 1.8) * 6.0)
    ctx.stroke()
    # Sleek visor head
    ctx.arc(0, -278 + bob, 27, 0, math.tau)
    ctx.fill()
    ctx.set_source_rgba(0.0, 0.84, 0.98, 0.98)
    ctx.rectangle(-25, -286 + bob, 24, 11)
    ctx.fill()
    # Subtle glowing shoulder joint accent
    ctx.set_source_rgba(0.95, 0.55, 0.16, 0.95)
    ctx.arc(-26, -220 + bob, 7.0, 0, math.tau)
    ctx.fill()
    ctx.restore()

    draw_subtle_epistemic_tag(ctx, "HYPOTHETICAL_SCENARIO", t_local)
    return cairo_to_bgr(surface)


def render_v18_scene_07_blender_monolith(t_local: float, dur: float, t_global: float, plates: dict[str, np.ndarray]) -> np.ndarray:
    """Scene 7: Noir Crimson Blender 3D Monolith + Anamorphic Red Flare + Drifting Mist."""
    p = ease_in_out_sine(t_local / dur)
    base = camera_transform_bgr(plates["plate_07_crimson_monolith.png"], zoom=1.00 + 0.11 * p, pan_x=0.0, pan_y=12.0 * p)

    ov = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(ov)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    # Pulsing anamorphic horizontal crimson lens flare across the AI aperture
    pulse = 0.55 + 0.45 * math.sin(t_local * 3.8)
    ey = H * 0.34 + 12.0 * p
    fg = cairo.LinearGradient(W * 0.15, ey, W * 0.85, ey)
    fg.add_color_stop_rgba(0.0, 1.0, 0.12, 0.10, 0.0)
    fg.add_color_stop_rgba(0.5, 1.0, 0.22, 0.16, 0.45 * pulse)
    fg.add_color_stop_rgba(1.0, 1.0, 0.12, 0.10, 0.0)
    ctx.set_source(fg)
    ctx.rectangle(W * 0.15, ey - 10, W * 0.70, 20)
    ctx.fill()

    # Low-lying drifting atmospheric mist around foreground human silhouette
    for i in range(6):
        mx = ((i * 410 + t_local * 38.0) % (W + 400)) - 200
        my = H * 0.84 + (i % 3) * 35
        mg = cairo.RadialGradient(mx, my, 20, mx, my, 280)
        mg.add_color_stop_rgba(0.0, 0.85, 0.22, 0.20, 0.15)
        mg.add_color_stop_rgba(1.0, 0.25, 0.05, 0.06, 0.0)
        ctx.set_source(mg)
        ctx.save()
        ctx.translate(mx, my)
        ctx.scale(2.2, 0.42)
        ctx.arc(0, 0, 150, 0, math.tau)
        ctx.fill()
        ctx.restore()

    draw_subtle_epistemic_tag(ctx, "HYPOTHETICAL_SCENARIO", t_local)
    return alpha_composite_bgra_over_bgr(base, cairo_to_bgra(ov))


def render_v18_scene_08_dawn_choice(t_local: float, dur: float, t_global: float, plates: dict[str, np.ndarray]) -> np.ndarray:
    """Scene 8: Poetic Golden-Blue Dawn Over Ocean + Animated Human & Floating Light Orb + Finale Title."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    p = clamp01(t_local / dur)

    # Golden-blue sunrise sky
    sky = cairo.LinearGradient(0, 0, 0, H * 0.74)
    sky.add_color_stop_rgb(0.0, 0.05, 0.12, 0.28)
    sky.add_color_stop_rgb(0.45, 0.16, 0.34, 0.54)
    sky.add_color_stop_rgb(0.82, 0.94, 0.66, 0.36)
    sky.add_color_stop_rgb(1.0, 1.0, 0.88, 0.58)
    ctx.set_source(sky)
    ctx.rectangle(0, 0, W, H * 0.74)
    ctx.fill()

    # Rising sunrise glow
    sg = cairo.RadialGradient(W * 0.55, H * 0.74, 20, W * 0.55, H * 0.74, 520)
    sg.add_color_stop_rgba(0.0, 1.0, 0.96, 0.80, 0.96)
    sg.add_color_stop_rgba(0.4, 1.0, 0.68, 0.28, 0.42)
    sg.add_color_stop_rgba(1.0, 0.2, 0.5, 0.8, 0.0)
    ctx.set_source(sg)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    # Shimmering ocean horizon
    og = cairo.LinearGradient(0, H * 0.74, 0, H)
    og.add_color_stop_rgb(0.0, 0.18, 0.28, 0.42)
    og.add_color_stop_rgb(1.0, 0.04, 0.08, 0.15)
    ctx.set_source(og)
    ctx.rectangle(0, H * 0.74, W, H * 0.26)
    ctx.fill()

    # Sun reflection ripples across ocean
    for i in range(32):
        ry = H * 0.75 + i * 7.8
        rw = 160 - i * 3.5 + math.sin(t_local * 3.0 + i) * 20
        ctx.set_source_rgba(1.0, 0.84, 0.48, 0.45 * (1.0 - i / 36.0))
        ctx.rectangle(W * 0.55 - rw / 2, ry, max(12, rw), 2.5)
        ctx.fill()

    # Foreground rocky cliffside silhouette on left
    ctx.set_source_rgba(0.03, 0.04, 0.07, 1.0)
    ctx.move_to(0, H)
    ctx.line_to(0, H * 0.78)
    ctx.curve_to(W * 0.16, H * 0.76, W * 0.28, H * 0.82, W * 0.36, H * 0.92)
    ctx.line_to(W * 0.42, H)
    ctx.close_path()
    ctx.fill()

    # Animated human silhouette reaching gently toward a warm-cyan floating sphere of light
    draw_human_silhouette(ctx, W * 0.24, H * 0.845, 1.15, t_local, (1.0, 0.84, 0.48, 0.92), reaching=True)

    orb_x = W * 0.325
    orb_y = H * 0.62 + math.sin(t_local * 2.0) * 8.0
    oglow = cairo.RadialGradient(orb_x, orb_y, 4, orb_x, orb_y, 64)
    oglow.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.98)
    oglow.add_color_stop_rgba(0.35, 0.45, 0.92, 1.0, 0.62)
    oglow.add_color_stop_rgba(1.0, 1.0, 0.72, 0.30, 0.0)
    ctx.set_source(oglow)
    ctx.arc(orb_x, orb_y, 64, 0, math.tau)
    ctx.fill()

    # Silhouetted birds gliding peacefully across the dawn sky
    for b in range(5):
        bx = W * 0.62 + b * 46 - t_local * 38.0
        by = H * 0.28 + b * 14 + math.sin(t_local * 4.5 + b) * 6.0
        wing = math.sin(t_local * 6.0 + b) * 7.0
        ctx.set_source_rgba(0.06, 0.08, 0.14, 0.78)
        ctx.set_line_width(2.2)
        ctx.move_to(bx - 14, by + wing)
        ctx.curve_to(bx - 6, by - 6, bx - 2, by - 2, bx, by)
        ctx.curve_to(bx + 2, by - 2, bx + 6, by - 6, bx + 14, by + wing)
        ctx.stroke()

    # Minimalist cinema closing typography (matches Manim FinaleTitleOverlay)
    e1 = ease_out_cubic((t_local - 0.5) / 1.2)
    e2 = ease_out_cubic((t_local - 1.5) / 1.2)
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(44)
    t1 = "Superintelligence is not destiny."
    ex1 = ctx.text_extents(t1)
    ctx.set_source_rgba(0.98, 0.98, 1.0, 0.96 * e1)
    ctx.move_to(W * 0.64 - ex1.width / 2, H * 0.39 + (1 - e1) * 14)
    ctx.show_text(t1)
    ctx.new_path()

    ctx.set_font_size(56)
    t2 = "It is a choice."
    ex2 = ctx.text_extents(t2)
    ctx.set_source_rgba(1.0, 0.80, 0.40, 0.98 * e2)
    ctx.move_to(W * 0.64 - ex2.width / 2, H * 0.48 + (1 - e2) * 14)
    ctx.show_text(t2)
    ctx.new_path()

    draw_subtle_epistemic_tag(ctx, "HYPOTHETICAL_SCENARIO", t_local)
    return cairo_to_bgr(surface)


SCENE_RENDERERS = {
    "v18_scene_01_origins": render_v18_scene_01_origins,
    "v18_scene_02_blender_neural": render_v18_scene_02_blender_neural,
    "v18_scene_03_blender_crossing": render_v18_scene_03_blender_crossing,
    "v18_scene_04_human_vs_datacenter": render_v18_scene_04_human_vs_datacenter,
    "v18_scene_05_futuristic_megacity": render_v18_scene_05_futuristic_megacity,
    "v18_scene_06_daylight_renaissance": render_v18_scene_06_daylight_renaissance,
    "v18_scene_07_blender_monolith": render_v18_scene_07_blender_monolith,
    "v18_scene_08_dawn_choice": render_v18_scene_08_dawn_choice,
}


def apply_film_grade(
    bgr: np.ndarray,
    grade: dict[str, float],
    vignette_mask: np.ndarray,
    frame_idx: int,
    total_frames: int,
) -> np.ndarray:
    """Cinematic additive bloom + per-scene color psychology grade + subtle vignette + intro/outro fade."""
    small = cv2.resize(bgr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    bright = cv2.threshold(small, 150, 255, cv2.THRESH_TOZERO)[1]
    glow = cv2.GaussianBlur(bright, (0, 0), sigmaX=8.0, sigmaY=8.0)
    glow_full = cv2.resize(glow, (W, H), interpolation=cv2.INTER_LINEAR)
    out = cv2.addWeighted(bgr, 1.0, glow_full, float(grade.get("bloom", 0.35)), 0).astype(np.float32)

    # Color psychology channel gains (BGR order)
    gains = np.array([grade.get("b_gain", 1.0), grade.get("g_gain", 1.0), grade.get("r_gain", 1.0)], dtype=np.float32)
    out = out * gains * vignette_mask

    # Intro fade-in (0.4s) & Outro fade-out (0.8s)
    if frame_idx < 12:
        out *= frame_idx / 12.0
    elif frame_idx >= total_frames - 24:
        out *= max(0, total_frames - 1 - frame_idx) / 24.0

    return np.clip(out, 0, 255).astype(np.uint8)


def render_chunk(args: tuple[int, int, int, dict[str, Any], dict[str, Any], str, str]) -> str:
    chunk_id, start_f, end_f, csf, shot_plan, plates_dir_str, out_path_str = args
    plates_dir = Path(plates_dir_str)
    plates: dict[str, np.ndarray] = {}
    for p_name in [
        "plate_02_neural_cathedral.png",
        "plate_03_protein_chess.png",
        "plate_05_orbital_nexus.png",
        "plate_07_crimson_monolith.png",
    ]:
        flag = cv2.IMREAD_UNCHANGED if "nexus" in p_name else cv2.IMREAD_COLOR
        img = cv2.imread(str(plates_dir / p_name), flag)
        if img is None:
            raise RuntimeError(f"Missing Blender plate: {plates_dir / p_name}")
        plates[p_name] = img

    scenes = csf["scenes"]
    grade_by_id = {s["scene_id"]: s["color_grade"] for s in shot_plan["shots"]}
    total_dur = float(csf["output"]["target_duration_seconds"])
    total_frames = int(round(total_dur * FPS))

    windows = []
    cur = 0.0
    for idx, sc in enumerate(scenes):
        d = float(sc["duration_seconds"])
        windows.append((idx, sc, cur, cur + d))
        cur += d

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W * 0.5) / (W * 0.5)
    ny = (yy - H * 0.5) / (H * 0.5)
    vignette = (1.0 - 0.20 * (nx * nx + ny * ny)).clip(0.74, 1.0)[:, :, None]

    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "16",
        "-pix_fmt",
        "yuv420p",
        out_path_str,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None

    for f in range(start_f, end_f):
        t = f / FPS
        active = windows[-1]
        for w in windows:
            if w[2] <= t < w[3]:
                active = w
                break
        idx, sc, s0, s1 = active
        frame = SCENE_RENDERERS[sc["renderer"]](t - s0, float(sc["duration_seconds"]), t, plates)

        # Motivated smooth cross-dissolve or light-wash transition
        if idx + 1 < len(windows) and (s1 - t) < TRANSITION_S:
            n_idx, n_sc, n_s0, _ = windows[idx + 1]
            alpha = clamp01(1.0 - (s1 - t) / TRANSITION_S)
            next_frame = SCENE_RENDERERS[n_sc["renderer"]](max(0.0, t - n_s0), float(n_sc["duration_seconds"]), t, plates)
            frame = cv2.addWeighted(frame, 1.0 - alpha, next_frame, alpha, 0)
            if sc.get("transition_out") == "light_wash":
                flash = math.sin(math.pi * alpha) * 42.0
                frame = np.clip(frame.astype(np.float32) + flash, 0, 255).astype(np.uint8)

        grade = grade_by_id.get(sc["scene_id"], {"r_gain": 1.0, "g_gain": 1.0, "b_gain": 1.0, "bloom": 0.35})
        frame = apply_film_grade(frame, grade, vignette, f, total_frames)
        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg chunk {chunk_id} failed ({rc})")
    return out_path_str


def main() -> int:
    if len(sys.argv) < 4:
        print("Usage: render_v18_cinema.py <project.csf.json> <shot_plan.json> <build_dir>")
        return 1

    csf = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    shot_plan = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    build_dir = Path(sys.argv[3])
    plates_dir = build_dir / "blender_plates"

    total_dur = float(csf["output"]["target_duration_seconds"])
    total_frames = int(round(total_dur * FPS))
    workers = max(1, min(4, os.cpu_count() or 2))

    chunk_dir = build_dir / "video_chunks"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    chunk_size = math.ceil(total_frames / workers)

    jobs = []
    for i in range(workers):
        sf = i * chunk_size
        ef = min(total_frames, (i + 1) * chunk_size)
        if sf < ef:
            jobs.append((i, sf, ef, csf, shot_plan, str(plates_dir), str(chunk_dir / f"chunk_{i:02d}.mp4")))

    print(f"[V18CinemaEngine] Rendering {total_frames} hybrid Blender+2.5D frames across {len(jobs)} workers...")
    with ProcessPoolExecutor(max_workers=len(jobs)) as ex:
        chunk_paths = list(ex.map(render_chunk, jobs))

    concat_list = chunk_dir / "concat.txt"
    concat_list.write_text("\n".join(f"file '{Path(p).resolve()}'" for p in chunk_paths) + "\n", encoding="utf-8")

    raw_video = build_dir / "video_silent_1080p.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(raw_video)],
        check=True,
        capture_output=True,
        text=True,
    )
    print(f"[V18CinemaEngine] Assembled 1920x1080 30 FPS V18 cinema master -> {raw_video}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

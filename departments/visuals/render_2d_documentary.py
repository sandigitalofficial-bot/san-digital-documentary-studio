#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V17.0)
Procedural 2D/2.5D Vector Animation & Motion Graphics Engine (1920x1080 @ 30 FPS)
- Crisp anti-aliased vector cinematography via PyCairo
- Additive cinematic glow/bloom, subtle Rec.709 grading, vignette & film grain via OpenCV/NumPy
- Multiprocessing chunked rendering -> exact 1800 frames (60.000s @ 30 FPS)
- Zero static slideshows: every scene has continuous mathematical motion & visual storytelling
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
TRANSITION_S = 0.45


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_in_out_sine(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return -(math.cos(math.pi * x) - 1.0) / 2.0


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def draw_bg_canvas(ctx: cairo.Context, t_global: float, accent: tuple[float, float, float]) -> None:
    """Deep midnight cinematic gradient + subtle parallax perspective grid + ambient particles."""
    grad = cairo.RadialGradient(W * 0.5, H * 0.42, 80, W * 0.5, H * 0.5, W * 0.78)
    grad.add_color_stop_rgb(0.0, 0.055 + accent[0] * 0.05, 0.095 + accent[1] * 0.05, 0.175 + accent[2] * 0.05)
    grad.add_color_stop_rgb(0.55, 0.028, 0.048, 0.095)
    grad.add_color_stop_rgb(1.0, 0.014, 0.022, 0.048)
    ctx.set_source(grad)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    # Subtle drifting perspective grid
    ctx.save()
    ctx.set_line_width(1.0)
    ctx.set_source_rgba(accent[0], accent[1], accent[2], 0.065)
    drift_x = (t_global * 18.0) % 96.0
    drift_y = (t_global * 10.0) % 96.0
    for x in range(-96, W + 96, 96):
        ctx.move_to(x + drift_x, 0)
        ctx.line_to(x + drift_x, H)
    for y in range(-96, H + 96, 96):
        ctx.move_to(0, y + drift_y)
        ctx.line_to(W, y + drift_y)
    ctx.stroke()
    ctx.restore()

    # Ambient parallax floating dust particles
    for i in range(42):
        depth = 0.35 + (i % 5) * 0.16
        px = ((i * 197.3 + t_global * 24.0 * depth) % (W + 80)) - 40
        py = ((i * 131.7 + math.sin(t_global * 0.7 + i) * 28.0) % (H + 60)) - 30
        r = 1.4 + (i % 3) * 1.1
        alpha = 0.14 + 0.14 * math.sin(t_global * 1.8 + i * 0.7)
        ctx.set_source_rgba(0.65, 0.90, 1.0, max(0.03, alpha))
        ctx.arc(px, py, r, 0, math.tau)
        ctx.fill()


def draw_hud_chrome(
    ctx: cairo.Context,
    scene_idx: int,
    total_scenes: int,
    chapter_title: str,
    epistemic_label: str,
    t_local: float,
    t_global: float,
    total_dur: float,
) -> None:
    """Minimalist broadcast documentary HUD: epistemic badge, chapter title, thin progress bar."""
    fade = ease_out_cubic(t_local / 0.6)
    ctx.save()

    # Epistemic pill (top-left)
    is_hyp = "HYPOTHETICAL" in epistemic_label.upper()
    badge_col = (0.95, 0.45, 0.15) if is_hyp else (0.0, 0.85, 0.98)
    label_txt = epistemic_label.replace("_", " ").upper()

    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(18)
    ext = ctx.text_extents(label_txt)
    bw = ext.width + 44
    bh = 36
    bx, by = 64, 46

    ctx.set_source_rgba(0.04, 0.07, 0.13, 0.78 * fade)
    ctx.rectangle(bx, by, bw, bh)
    ctx.fill()
    ctx.set_source_rgba(badge_col[0], badge_col[1], badge_col[2], 0.85 * fade)
    ctx.set_line_width(1.6)
    ctx.rectangle(bx, by, bw, bh)
    ctx.stroke()

    # Status dot
    ctx.set_source_rgba(badge_col[0], badge_col[1], badge_col[2], fade)
    ctx.arc(bx + 18, by + bh / 2, 4.5, 0, math.tau)
    ctx.fill()

    ctx.set_source_rgba(0.92, 0.96, 1.0, 0.95 * fade)
    ctx.move_to(bx + 30, by + 24)
    ctx.show_text(label_txt)

    # Top-right subtle chapter & SAN Digital mark
    ch_txt = f"{scene_idx + 1:02d}/{total_scenes:02d}  |  {chapter_title.upper()}"
    ctx.set_font_size(17)
    cext = ctx.text_extents(ch_txt)
    ctx.set_source_rgba(0.75, 0.84, 0.95, 0.78 * fade)
    ctx.move_to(W - 64 - cext.width, 70)
    ctx.show_text(ch_txt)

    # Ultra-slim timeline progress bar along very top edge
    prog = clamp01(t_global / max(1.0, total_dur))
    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.12)
    ctx.rectangle(0, 0, W, 4)
    ctx.fill()
    ctx.set_source_rgba(0.0, 0.88, 1.0, 0.9)
    ctx.rectangle(0, 0, W * prog, 4)
    ctx.fill()
    ctx.restore()


def draw_centered_text(
    ctx: cairo.Context,
    text: str,
    cx: float,
    cy: float,
    size: float,
    rgba: tuple[float, float, float, float],
    bold: bool = True,
) -> None:
    weight = cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, weight)
    ctx.set_font_size(size)
    ext = ctx.text_extents(text)
    ctx.set_source_rgba(*rgba)
    ctx.move_to(cx - ext.width / 2 - ext.x_bearing, cy)
    ctx.show_text(text)
    ctx.new_path()


# ---------------------------------------------------------------------------
# 8 CUSTOM PROCEDURAL 2D/2.5D DOCUMENTARY SCENE RENDERERS
# ---------------------------------------------------------------------------

def render_scene_01_hook(ctx: cairo.Context, t_local: float, dur: float, t_global: float) -> None:
    """Opening Hook: Glowing Cognitive Horizon + Orbiting Neural Rings + Kinetic Title."""
    draw_bg_canvas(ctx, t_global, (0.0, 0.85, 1.0))
    p = clamp01(t_local / dur)

    # Parallax horizon planet/cognitive arc rising gently
    cx, cy = W * 0.5, H * 1.48 - p * 95.0
    rad = 980.0
    for k, (dr, a) in enumerate([(75, 0.09), (38, 0.18), (12, 0.45)]):
        ctx.set_source_rgba(0.0, 0.82, 1.0, a)
        ctx.set_line_width(4.0 + (2 - k) * 3.0)
        ctx.arc(cx, cy, rad + dr, math.pi * 1.15, math.pi * 1.85)
        ctx.stroke()

    # Warm amber secondary horizon shimmer
    ctx.set_source_rgba(0.95, 0.42, 0.12, 0.35)
    ctx.set_line_width(3.0)
    ctx.arc(cx, cy + 8, rad - 8, math.pi * 1.2, math.pi * 1.8)
    ctx.stroke()

    # Concentric animated orbital intelligence rings behind title
    rcx, rcy = W * 0.5, H * 0.44
    for idx, r in enumerate([210, 295, 390]):
        ctx.save()
        ctx.translate(rcx, rcy)
        ctx.rotate(t_local * (0.28 if idx % 2 == 0 else -0.20) + idx)
        ctx.set_source_rgba(0.0, 0.88, 1.0, 0.22 - idx * 0.04)
        ctx.set_line_width(2.0)
        ctx.set_dash([28, 18, 8, 18])
        ctx.arc(0, 0, r, 0, math.tau)
        ctx.stroke()
        # Orbiting node dot
        ctx.set_dash([])
        ctx.set_source_rgba(0.98, 0.50, 0.16, 0.9)
        ctx.arc(r, 0, 5.5, 0, math.tau)
        ctx.fill()
        ctx.restore()

    # Kinetic title reveal
    e1 = ease_out_cubic(t_local / 1.1)
    e2 = ease_out_cubic((t_local - 0.55) / 1.1)
    e3 = ease_out_cubic((t_local - 1.2) / 1.0)

    draw_centered_text(ctx, "SAN DIGITAL DOCUMENTARY", W * 0.5, H * 0.31 - (1 - e1) * 18, 22, (0.95, 0.48, 0.15, 0.92 * e1))
    draw_centered_text(ctx, "WHAT IF ARTIFICIAL INTELLIGENCE", W * 0.5, H * 0.43 + (1 - e1) * 28, 62, (0.96, 0.98, 1.0, e1))
    draw_centered_text(ctx, "SURPASSES HUMAN INTELLIGENCE?", W * 0.5, H * 0.52 + (1 - e2) * 28, 62, (0.0, 0.90, 1.0, e2))

    # Expanding luminous divider bar
    bar_w = 540.0 * e3
    ctx.set_source_rgba(0.95, 0.45, 0.14, 0.9 * e3)
    ctx.rectangle(W * 0.5 - bar_w / 2, H * 0.575, bar_w, 3.5)
    ctx.fill()

    draw_centered_text(
        ctx,
        "SCIENCE  •  COMPUTATION  •  THE COGNITIVE HORIZON",
        W * 0.5,
        H * 0.635,
        22,
        (0.75, 0.85, 0.96, 0.85 * e3),
        bold=False,
    )


def render_scene_02_neural_net(ctx: cairo.Context, t_local: float, dur: float, t_global: float) -> None:
    """Animated 5-layer Artificial Neural Network with live Bezier signal pulses & activation bars."""
    draw_bg_canvas(ctx, t_global, (0.0, 0.88, 1.0))
    p = clamp01(t_local / dur)

    # Gentle 2.5D zoom-in
    ctx.save()
    scale = 1.0 + 0.045 * ease_in_out_sine(p)
    ctx.translate(W * 0.5, H * 0.5)
    ctx.scale(scale, scale)
    ctx.translate(-W * 0.5, -H * 0.5)

    layers = [6, 9, 11, 9, 5]
    x_positions = [260, 560, 880, 1200, 1480]
    node_coords: list[list[tuple[float, float]]] = []

    for l_idx, count in enumerate(layers):
        col = []
        span = 620.0
        y0 = H * 0.52 - span / 2
        for i in range(count):
            yn = y0 + (i / max(1, count - 1)) * span
            # Subtle living oscillation
            yn += math.sin(t_local * 1.4 + l_idx + i * 0.7) * 5.0
            col.append((x_positions[l_idx], yn))
        node_coords.append(col)

    # Draw weighted Bezier synapses + animated signal pulses traveling left->right
    wave_pos = (t_local * 0.85) % 1.35
    for l_idx in range(len(layers) - 1):
        src_col = node_coords[l_idx]
        dst_col = node_coords[l_idx + 1]
        layer_prog = l_idx / (len(layers) - 1)
        for i, (x1, y1) in enumerate(src_col):
            for j, (x2, y2) in enumerate(dst_col):
                if (i + j) % 2 != 0 and abs(i - j) > 2:
                    continue
                dist_wave = abs(wave_pos - layer_prog)
                pulse = math.exp(-((dist_wave * 4.2) ** 2))
                alpha = 0.08 + 0.34 * pulse
                ctx.set_source_rgba(0.0, 0.85, 1.0, alpha)
                ctx.set_line_width(1.0 + 1.6 * pulse)
                mx = (x1 + x2) * 0.5
                ctx.move_to(x1, y1)
                ctx.curve_to(mx, y1, mx, y2, x2, y2)
                ctx.stroke()

                # Glowing photon packet sliding along selected connections
                if (i * 3 + j) % 5 == 0:
                    u = (t_local * 1.15 + i * 0.17 + j * 0.11) % 1.0
                    # Cubic Bezier evaluation
                    bx = (1 - u) ** 3 * x1 + 3 * (1 - u) ** 2 * u * mx + 3 * (1 - u) * u ** 2 * mx + u ** 3 * x2
                    by = (1 - u) ** 3 * y1 + 3 * (1 - u) ** 2 * u * y1 + 3 * (1 - u) * u ** 2 * y2 + u ** 3 * y2
                    ctx.set_source_rgba(0.98, 0.55, 0.18, 0.88)
                    ctx.arc(bx, by, 3.6, 0, math.tau)
                    ctx.fill()

    # Draw glowing nodes
    for l_idx, col in enumerate(node_coords):
        layer_prog = l_idx / (len(layers) - 1)
        pulse = math.exp(-(((wave_pos - layer_prog) * 4.5) ** 2))
        for i, (nx, ny) in enumerate(col):
            r = 8.5 + 3.5 * pulse
            ctx.set_source_rgba(0.0, 0.88, 1.0, 0.25 + 0.35 * pulse)
            ctx.arc(nx, ny, r * 2.0, 0, math.tau)
            ctx.fill()
            ctx.set_source_rgba(0.92, 0.98, 1.0, 0.95)
            ctx.arc(nx, ny, r * 0.72, 0, math.tau)
            ctx.fill()

    # Live right-side activation telemetry panel
    px, py = 1585, 230
    ctx.set_source_rgba(0.05, 0.09, 0.16, 0.82)
    ctx.rectangle(px, py, 260, 560)
    ctx.fill()
    ctx.set_source_rgba(0.0, 0.85, 1.0, 0.55)
    ctx.set_line_width(1.5)
    ctx.rectangle(px, py, 260, 560)
    ctx.stroke()

    draw_centered_text(ctx, "ACTIVATION TENSOR", px + 130, py + 42, 18, (0.0, 0.90, 1.0, 0.95))
    for k in range(10):
        by = py + 82 + k * 44
        val = 0.25 + 0.68 * (0.5 + 0.5 * math.sin(t_local * 2.4 + k * 0.9))
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.10)
        ctx.rectangle(px + 22, by, 216, 20)
        ctx.fill()
        col_r = 0.95 if val > 0.72 else 0.0
        col_g = 0.45 if val > 0.72 else 0.85
        col_b = 0.14 if val > 0.72 else 1.0
        ctx.set_source_rgba(col_r, col_g, col_b, 0.90)
        ctx.rectangle(px + 22, by, 216 * val, 20)
        ctx.fill()

    ctx.restore()
    draw_centered_text(ctx, "DEEP NEURAL ARCHITECTURES SCALE WITH COMPUTE & DATA", W * 0.5, 148, 30, (0.94, 0.97, 1.0, ease_out_cubic(t_local / 0.8)))


def render_scene_03_exponential_chart(ctx: cairo.Context, t_local: float, dur: float, t_global: float) -> None:
    """Animated Scientific Chart: Historical AI Milestones vs Human Cognitive Baseline."""
    draw_bg_canvas(ctx, t_global, (0.0, 0.85, 1.0))
    draw_centered_text(ctx, "DOCUMENTED AI BENCHMARK TRAJECTORY (1997 – 2025)", W * 0.5, 146, 32, (0.95, 0.98, 1.0, ease_out_cubic(t_local / 0.7)))

    ox, oy = 210.0, 820.0
    cw, ch = 1500.0, 560.0

    # Axes
    ctx.set_source_rgba(0.65, 0.82, 0.98, 0.65)
    ctx.set_line_width(2.2)
    ctx.move_to(ox, oy - ch)
    ctx.line_to(ox, oy)
    ctx.line_to(ox + cw, oy)
    ctx.stroke()

    # Horizontal gridlines & labels
    for i in range(1, 5):
        gy = oy - (ch * i / 4.0)
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.09)
        ctx.set_line_width(1.0)
        ctx.move_to(ox, gy)
        ctx.line_to(ox + cw, gy)
        ctx.stroke()

    # Human Domain Specialist Baseline (dashed amber line)
    hb_y = oy - ch * 0.64
    ctx.save()
    ctx.set_source_rgba(0.95, 0.48, 0.14, 0.88)
    ctx.set_line_width(2.5)
    ctx.set_dash([14, 10])
    ctx.move_to(ox, hb_y)
    ctx.line_to(ox + cw * ease_out_cubic(t_local / 1.4), hb_y)
    ctx.stroke()
    ctx.restore()
    draw_centered_text(ctx, "HUMAN SPECIALIST BENCHMARK (NARROW DOMAINS)", ox + 380, hb_y - 16, 18, (0.98, 0.58, 0.22, 0.95))

    # Animated exponential curve drawing left to right
    draw_p = ease_out_cubic(clamp01((t_local - 0.35) / (dur * 0.68)))
    pts = []
    steps = 120
    max_step = max(2, int(steps * draw_p))
    for s in range(max_step + 1):
        u = s / steps
        x = ox + u * cw
        # Smooth exponential rise
        y = oy - ch * (0.06 + 0.88 * (u ** 2.6))
        pts.append((x, y))

    # Gradient fill under curve
    if len(pts) > 2:
        ctx.move_to(pts[0][0], oy)
        for x, y in pts:
            ctx.line_to(x, y)
        ctx.line_to(pts[-1][0], oy)
        ctx.close_path()
        fg = cairo.LinearGradient(0, oy - ch, 0, oy)
        fg.add_color_stop_rgba(0.0, 0.0, 0.88, 1.0, 0.32)
        fg.add_color_stop_rgba(1.0, 0.0, 0.88, 1.0, 0.02)
        ctx.set_source(fg)
        ctx.fill()

        # Glowing main stroke
        ctx.set_source_rgba(0.0, 0.92, 1.0, 0.98)
        ctx.set_line_width(5.0)
        ctx.move_to(pts[0][0], pts[0][1])
        for x, y in pts[1:]:
            ctx.line_to(x, y)
        ctx.stroke()

    # Milestones popping in cleanly as the curve passes them
    milestones = [
        (0.14, "1997", "Deep Blue (Chess)", -70),
        (0.45, "2016", "AlphaGo (Strategy)", -85),
        (0.72, "2021", "AlphaFold 2 (Proteins)", -95),
        (0.92, "2024–25", "Frontier Reasoning", -85),
    ]
    for u, year, label, dy in milestones:
        if draw_p >= u:
            pop = ease_out_cubic((draw_p - u) / 0.12)
            mx = ox + u * cw
            my = oy - ch * (0.06 + 0.88 * (u ** 2.6))
            # Outer halo
            ctx.set_source_rgba(0.98, 0.50, 0.16, 0.35 * pop)
            ctx.arc(mx, my, 18 * pop, 0, math.tau)
            ctx.fill()
            ctx.set_source_rgba(1.0, 1.0, 1.0, pop)
            ctx.arc(mx, my, 7.5 * pop, 0, math.tau)
            ctx.fill()

            # Leader line & callout card
            ctx.set_source_rgba(0.0, 0.90, 1.0, 0.7 * pop)
            ctx.set_line_width(1.8)
            ctx.move_to(mx, my - 10)
            ctx.line_to(mx, my + dy + 24)
            ctx.stroke()

            draw_centered_text(ctx, year, mx, my + dy - 4, 22, (0.98, 0.56, 0.20, pop))
            draw_centered_text(ctx, label, mx, my + dy + 20, 18, (0.92, 0.96, 1.0, pop), bold=False)

    # X-axis year ticks
    for u, yr in [(0.0, "1990"), (0.25, "2002"), (0.50, "2014"), (0.75, "2021"), (1.0, "2026+")]:
        tx = ox + u * cw
        draw_centered_text(ctx, yr, tx, oy + 36, 18, (0.68, 0.78, 0.90, 0.85), bold=False)


def render_scene_04_human_vs_ai(ctx: cairo.Context, t_local: float, dur: float, t_global: float) -> None:
    """Split-Screen Scientific Comparison: Biological Human Mind vs. Silicon AI."""
    draw_bg_canvas(ctx, t_global, (0.2, 0.75, 0.95))
    draw_centered_text(ctx, "BIOLOGICAL INTELLIGENCE  VS.  SILICON COMPUTATION", W * 0.5, 142, 32, (0.96, 0.98, 1.0, ease_out_cubic(t_local / 0.7)))

    # Center split divider
    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.22)
    ctx.set_line_width(2.0)
    ctx.move_to(W * 0.5, 190)
    ctx.line_to(W * 0.5, 920)
    ctx.stroke()

    # LEFT: Human Brain Organic Neural Network (Warm Amber)
    lcx, lcy = W * 0.26, H * 0.435
    # Stylized brain silhouette (two hemispheres via smooth overlapping curves)
    ctx.save()
    ctx.translate(lcx, lcy)
    pulse = 1.0 + 0.025 * math.sin(t_local * 2.5)
    ctx.scale(pulse, pulse)
    for sign in (-1, 1):
        ctx.set_source_rgba(0.95, 0.45, 0.14, 0.18)
        ctx.arc(sign * 52, -18, 102, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgba(0.98, 0.52, 0.18, 0.88)
        ctx.set_line_width(3.2)
        ctx.arc(sign * 52, -18, 102, 0, math.tau)
        ctx.stroke()
    # Organic synaptic firing nodes inside cortex
    for i in range(18):
        ang = i * 2.399 + t_local * 0.35
        rr = 26 + (i % 5) * 18
        nx = math.cos(ang) * rr * 1.25
        ny = math.sin(ang) * rr * 0.82 - 18
        glow = 0.45 + 0.55 * math.sin(t_local * 3.5 + i)
        ctx.set_source_rgba(1.0, 0.68, 0.25, glow)
        ctx.arc(nx, ny, 4.5 + 2.0 * glow, 0, math.tau)
        ctx.fill()
    ctx.restore()

    draw_centered_text(ctx, "HUMAN BRAIN", lcx, 232, 28, (0.98, 0.55, 0.18, 0.98))
    human_stats = [
        ("~86 Billion Neurons", 0.72),
        ("~20 Watts Energy", 0.95),
        ("General Adaptability", 0.90),
    ]
    for idx, (lbl, fill) in enumerate(human_stats):
        by = 708 + idx * 72
        draw_centered_text(ctx, lbl, lcx, by - 10, 20, (0.92, 0.95, 1.0, 0.92), bold=False)
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.12)
        ctx.rectangle(lcx - 220, by + 6, 440, 16)
        ctx.fill()
        w_cur = 440 * fill * ease_out_cubic((t_local - 0.3 * idx) / 1.1)
        ctx.set_source_rgba(0.95, 0.46, 0.14, 0.92)
        ctx.rectangle(lcx - 220, by + 6, w_cur, 16)
        ctx.fill()

    # RIGHT: Crystalline Silicon Processor & Photonic Bus (Electric Cyan)
    rcx, rcy = W * 0.74, H * 0.435
    ctx.save()
    ctx.translate(rcx, rcy - 18)
    # Rotating geometric outer ring + processor die
    ctx.set_source_rgba(0.0, 0.88, 1.0, 0.16)
    ctx.rectangle(-105, -105, 210, 210)
    ctx.fill()
    ctx.set_source_rgba(0.0, 0.90, 1.0, 0.92)
    ctx.set_line_width(3.2)
    ctx.rectangle(-105, -105, 210, 210)
    ctx.stroke()
    # Inner compute cores grid (4x4 pulsing squares)
    for gx in range(4):
        for gy in range(4):
            cx_i = -78 + gx * 42
            cy_i = -78 + gy * 42
            act = 0.25 + 0.75 * (0.5 + 0.5 * math.sin(t_local * 6.0 + gx * 1.1 + gy * 0.8))
            ctx.set_source_rgba(0.0, 0.92, 1.0, act)
            ctx.rectangle(cx_i, cy_i, 30, 30)
            ctx.fill()
    # Radiating photonic bus pins
    for k in range(-3, 4):
        off = k * 27
        p_anim = (t_local * 2.2 + abs(k) * 0.2) % 1.0
        ctx.set_source_rgba(0.0, 0.90, 1.0, 0.55)
        ctx.set_line_width(2.0)
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            x0 = dx * 105 + (0 if dx else off)
            y0 = dy * 105 + (0 if dy else off)
            x1 = dx * 150 + (0 if dx else off)
            y1 = dy * 150 + (0 if dy else off)
            ctx.move_to(x0, y0)
            ctx.line_to(x1, y1)
            ctx.stroke()
            # Moving data pulse dot
            px_d = x0 + (x1 - x0) * p_anim
            py_d = y0 + (y1 - y0) * p_anim
            ctx.set_source_rgba(0.85, 0.98, 1.0, 0.95)
            ctx.arc(px_d, py_d, 3.0, 0, math.tau)
            ctx.fill()
    ctx.restore()

    draw_centered_text(ctx, "ARTIFICIAL INTELLIGENCE", rcx, 232, 28, (0.0, 0.90, 1.0, 0.98))
    ai_stats = [
        ("Gigahertz Signal Speed", 0.96),
        ("Parallel Data Center Scale", 0.92),
        ("Continuous 24/7 Learning", 0.88),
    ]
    for idx, (lbl, fill) in enumerate(ai_stats):
        by = 708 + idx * 72
        draw_centered_text(ctx, lbl, rcx, by - 10, 20, (0.92, 0.95, 1.0, 0.92), bold=False)
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.12)
        ctx.rectangle(rcx - 220, by + 6, 440, 16)
        ctx.fill()
        w_cur = 440 * fill * ease_out_cubic((t_local - 0.3 * idx) / 1.1)
        ctx.set_source_rgba(0.0, 0.88, 1.0, 0.92)
        ctx.rectangle(rcx - 220, by + 6, w_cur, 16)
        ctx.fill()


def render_scene_05_intelligence_explosion(ctx: cairo.Context, t_local: float, dur: float, t_global: float) -> None:
    """2.5D Parallax Futuristic Metropolis + Recursive Self-Improvement Orbital Nexus."""
    draw_bg_canvas(ctx, t_global, (0.0, 0.82, 1.0))
    p = clamp01(t_local / dur)

    # Expanding recursive intelligence nexus in upper sky
    ncx, ncy = W * 0.5, 365.0
    for k in range(5):
        r = 75 + k * 54 + math.sin(t_local * 2.0 + k) * 8.0
        ctx.save()
        ctx.translate(ncx, ncy)
        ctx.rotate(t_local * (0.45 if k % 2 == 0 else -0.35) * (1 + k * 0.12))
        ctx.set_source_rgba(0.0, 0.90, 1.0, 0.42 - k * 0.06)
        ctx.set_line_width(2.4)
        ctx.set_dash([45, 22, 12, 22])
        ctx.arc(0, 0, r, 0, math.tau)
        ctx.stroke()
        ctx.restore()

    # Core glowing sphere
    cg = cairo.RadialGradient(ncx, ncy, 6, ncx, ncy, 88)
    cg.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.95)
    cg.add_color_stop_rgba(0.35, 0.0, 0.88, 1.0, 0.72)
    cg.add_color_stop_rgba(1.0, 0.0, 0.45, 0.95, 0.0)
    ctx.set_source(cg)
    ctx.arc(ncx, ncy, 88, 0, math.tau)
    ctx.fill()

    # 3-layer 2.5D Parallax Futuristic Skyline
    layer_specs = [
        (0.28, 320, (0.04, 0.08, 0.15, 0.90), (0.0, 0.65, 0.85, 0.35)),
        (0.55, 250, (0.03, 0.06, 0.12, 0.95), (0.0, 0.82, 1.0, 0.55)),
        (0.95, 185, (0.02, 0.04, 0.08, 1.00), (0.95, 0.48, 0.16, 0.75)),
    ]
    for l_idx, (speed, max_h, b_col, win_col) in enumerate(layer_specs):
        shift = (t_local * 55.0 * speed) % 160.0
        for i in range(-1, 15):
            bx = i * 160 - shift
            bh = 95 + ((i * 73 + l_idx * 41) % max_h)
            bw = 96 + ((i * 29) % 44)
            by = H - bh
            ctx.set_source_rgba(*b_col)
            ctx.rectangle(bx, by, bw, bh)
            ctx.fill()
            # Glowing architectural roof edge & vertical light strips
            ctx.set_source_rgba(*win_col)
            ctx.set_line_width(1.6)
            ctx.move_to(bx, by)
            ctx.line_to(bx + bw, by)
            ctx.stroke()
            for wx in range(14, int(bw - 14), 22):
                ctx.set_source_rgba(win_col[0], win_col[1], win_col[2], win_col[3] * 0.55)
                ctx.rectangle(bx + wx, by + 18, 4, bh - 34)
                ctx.fill()

    # Autonomous aerial light-trails streaking across metropolis
    for t_i in range(6):
        ty = 560 + t_i * 44
        tx = ((t_local * (360 + t_i * 65) + t_i * 420) % (W + 400)) - 200
        lg = cairo.LinearGradient(tx - 160, ty, tx, ty)
        lg.add_color_stop_rgba(0.0, 0.0, 0.88, 1.0, 0.0)
        lg.add_color_stop_rgba(1.0, 0.98, 0.55, 0.18, 0.92)
        ctx.set_source(lg)
        ctx.set_line_width(3.0)
        ctx.move_to(tx - 160, ty)
        ctx.line_to(tx, ty)
        ctx.stroke()

    draw_centered_text(ctx, "RECURSIVE SELF-IMPROVEMENT  •  THE INTELLIGENCE EXPLOSION", W * 0.5, 148, 30, (0.96, 0.98, 1.0, ease_out_cubic(t_local / 0.8)))


def render_scene_06_scientific_renaissance(ctx: cairo.Context, t_local: float, dur: float, t_global: float) -> None:
    """Animated Molecular Double Helix + Stylized Precision Robotics & Clean Fusion Torus."""
    draw_bg_canvas(ctx, t_global, (0.0, 0.92, 0.82))
    draw_centered_text(ctx, "POTENTIAL BENEFITS  •  ACCELERATED SCIENTIFIC DISCOVERY", W * 0.5, 145, 32, (0.96, 0.98, 1.0, ease_out_cubic(t_local / 0.7)))

    # LEFT: Rotating 2.5D DNA / Protein Double Helix
    hcx, hy0, h_span = 470.0, 260.0, 560.0
    n_rungs = 16
    for i in range(n_rungs):
        u = i / (n_rungs - 1)
        y = hy0 + u * h_span
        phase = u * math.tau * 1.6 + t_local * 2.2
        x1 = hcx + math.sin(phase) * 115.0
        x2 = hcx - math.sin(phase) * 115.0
        depth = math.cos(phase)

        # Base-pair rung
        ctx.set_source_rgba(0.0, 0.88, 1.0, 0.35 + 0.35 * abs(depth))
        ctx.set_line_width(2.4)
        ctx.move_to(x1, y)
        ctx.line_to(x2, y)
        ctx.stroke()

        # Strand nodes
        r1 = 7.5 + 3.0 * max(0.0, depth)
        r2 = 7.5 + 3.0 * max(0.0, -depth)
        ctx.set_source_rgba(0.0, 0.92, 1.0, 0.95)
        ctx.arc(x1, y, r1, 0, math.tau)
        ctx.fill()
        ctx.set_source_rgba(0.98, 0.52, 0.16, 0.95)
        ctx.arc(x2, y, r2, 0, math.tau)
        ctx.fill()
    draw_centered_text(ctx, "MEDICINE & PROTEIN DESIGN", hcx, 885, 22, (0.0, 0.92, 1.0, 0.92))

    # RIGHT: Clean Fusion Energy Torus + Articulating Precision Robotic Arm
    fcx, fcy = 1340.0, 520.0
    # Magnetic fusion containment rings
    for k in range(4):
        ctx.save()
        ctx.translate(fcx, fcy)
        ctx.rotate(t_local * (0.55 + k * 0.15) * (1 if k % 2 == 0 else -1))
        ctx.scale(1.0, 0.42 + k * 0.14)
        ctx.set_source_rgba(0.0, 0.92, 0.98, 0.55 - k * 0.08)
        ctx.set_line_width(3.2)
        ctx.arc(0, 0, 200 - k * 24, 0, math.tau)
        ctx.stroke()
        ctx.restore()

    # Plasma core glow
    pg = cairo.RadialGradient(fcx, fcy, 8, fcx, fcy, 95)
    pg.add_color_stop_rgba(0.0, 1.0, 0.95, 0.80, 0.98)
    pg.add_color_stop_rgba(0.45, 0.98, 0.48, 0.12, 0.72)
    pg.add_color_stop_rgba(1.0, 0.0, 0.85, 1.0, 0.0)
    ctx.set_source(pg)
    ctx.arc(fcx, fcy, 95, 0, math.tau)
    ctx.fill()

    # Stylized articulating robotic arm reaching toward plasma containment sensor
    base_x, base_y = 980.0, 820.0
    a1 = -0.95 + 0.18 * math.sin(t_local * 1.5)
    a2 = 0.55 + 0.22 * math.cos(t_local * 1.5)
    j1x, j1y = base_x + math.cos(a1) * 185, base_y + math.sin(a1) * 185
    j2x, j2y = j1x + math.cos(a1 + a2) * 160, j1y + math.sin(a1 + a2) * 160
    ctx.set_source_rgba(0.82, 0.90, 0.98, 0.92)
    ctx.set_line_width(14.0)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(base_x, base_y)
    ctx.line_to(j1x, j1y)
    ctx.line_to(j2x, j2y)
    ctx.stroke()
    for jx, jy in [(base_x, base_y), (j1x, j1y), (j2x, j2y)]:
        ctx.set_source_rgba(0.98, 0.50, 0.16, 0.98)
        ctx.arc(jx, jy, 11.0, 0, math.tau)
        ctx.fill()

    draw_centered_text(ctx, "CLEAN ENERGY & INTELLIGENT ROBOTICS", fcx, 885, 22, (0.98, 0.56, 0.20, 0.92))


def render_scene_07_alignment_risk(ctx: cairo.Context, t_local: float, dur: float, t_global: float) -> None:
    """Dramatic Alignment & Control Problem: Diverging Trajectory Vectors + Containment Lattice."""
    draw_bg_canvas(ctx, t_global, (0.95, 0.25, 0.22))
    draw_centered_text(ctx, "THE ALIGNMENT CHALLENGE  •  CONTROL & SAFETY", W * 0.5, 146, 32, (0.98, 0.94, 0.94, ease_out_cubic(t_local / 0.7)))

    # Pulsing hexagonal containment lattice on left
    lcx, lcy = 480.0, 540.0
    for ring in range(1, 4):
        r = ring * 82.0 + math.sin(t_local * 3.2 - ring) * 6.0
        ctx.save()
        ctx.translate(lcx, lcy)
        ctx.rotate(t_local * (0.25 if ring % 2 else -0.25))
        ctx.set_source_rgba(0.95, 0.28, 0.22, 0.75 - ring * 0.15)
        ctx.set_line_width(2.8)
        for v in range(6):
            ang = v * math.tau / 6.0
            vx, vy = math.cos(ang) * r, math.sin(ang) * r
            if v == 0:
                ctx.move_to(vx, vy)
            else:
                ctx.line_to(vx, vy)
        ctx.close_path()
        ctx.stroke()
        ctx.restore()

    draw_centered_text(ctx, "HUMAN VALUES", lcx, lcy + 8, 22, (0.98, 0.95, 0.95, 0.95))

    # Diverging Trajectory Graph on right
    gx0, gy0 = 880.0, 560.0
    gw = 840.0
    draw_p = ease_out_cubic(clamp01(t_local / (dur * 0.75)))

    # Aligned trajectory (Cyan — straight toward human target)
    ctx.set_source_rgba(0.0, 0.90, 1.0, 0.95)
    ctx.set_line_width(4.5)
    ctx.move_to(gx0, gy0)
    ctx.line_to(gx0 + gw * draw_p, gy0)
    ctx.stroke()
    draw_centered_text(ctx, "ALIGNED OBJECTIVE VECTOR", gx0 + gw * 0.55, gy0 - 22, 19, (0.0, 0.92, 1.0, 0.95))

    # Misaligned diverging trajectories (Crimson/Amber)
    for sign, amp in [(-1, 220.0), (1, 210.0), (-1, 130.0), (1, 125.0)]:
        ctx.set_source_rgba(0.96, 0.26, 0.22, 0.82 if amp > 180 else 0.45)
        ctx.set_line_width(3.6 if amp > 180 else 2.0)
        ctx.move_to(gx0, gy0)
        segs = 60
        for s in range(1, int(segs * draw_p) + 1):
            u = s / segs
            x = gx0 + u * gw
            y = gy0 + sign * amp * (u ** 2.15)
            ctx.line_to(x, y)
        ctx.stroke()

    draw_centered_text(ctx, "UNALIGNED GOAL DRIFT", gx0 + gw * 0.68, gy0 - 215, 19, (0.98, 0.34, 0.28, 0.95))
    draw_centered_text(ctx, "UNINTENDED CONSEQUENCES", gx0 + gw * 0.68, gy0 + 235, 19, (0.98, 0.48, 0.22, 0.95))


def render_scene_08_conclusion(ctx: cairo.Context, t_local: float, dur: float, t_global: float) -> None:
    """Poetic Finale: Rising Golden-Cyan Horizon + Human & Neural Sphere in Harmony."""
    draw_bg_canvas(ctx, t_global, (0.95, 0.55, 0.20))
    p = clamp01(t_local / dur)

    # Rising sunrise glow
    rg = cairo.RadialGradient(W * 0.5, H * 0.78, 30, W * 0.5, H * 0.78, 760)
    rg.add_color_stop_rgba(0.0, 0.98, 0.62, 0.22, 0.58 * ease_out_cubic(p * 1.4))
    rg.add_color_stop_rgba(0.45, 0.0, 0.75, 0.95, 0.24)
    rg.add_color_stop_rgba(1.0, 0.02, 0.04, 0.08, 0.0)
    ctx.set_source(rg)
    ctx.rectangle(0, 0, W, H)
    ctx.fill()

    # Balanced Harmony Emblem: Warm Human Ring + Cyan AI Ring intersecting
    cx, cy = W * 0.5, H * 0.36
    sep = 95.0 - 25.0 * ease_in_out_sine(p)
    ctx.set_line_width(4.0)
    ctx.set_source_rgba(0.98, 0.52, 0.16, 0.92)
    ctx.arc(cx - sep, cy, 118, 0, math.tau)
    ctx.stroke()
    ctx.set_source_rgba(0.0, 0.90, 1.0, 0.92)
    ctx.arc(cx + sep, cy, 118, 0, math.tau)
    ctx.stroke()

    # Center luminous intersection core
    ctx.set_source_rgba(1.0, 0.98, 0.94, 0.85)
    ctx.arc(cx, cy, 12.0 + 3.0 * math.sin(t_local * 3.0), 0, math.tau)
    ctx.fill()

    e1 = ease_out_cubic(t_local / 1.0)
    e2 = ease_out_cubic((t_local - 0.8) / 1.1)
    draw_centered_text(
        ctx,
        "THE FUTURE OF INTELLIGENCE IS NOT INEVITABLE.",
        W * 0.5,
        H * 0.62 + (1 - e1) * 18,
        42,
        (0.96, 0.98, 1.0, e1),
    )
    draw_centered_text(
        ctx,
        "IT IS A CHOICE.",
        W * 0.5,
        H * 0.70 + (1 - e2) * 18,
        52,
        (0.98, 0.54, 0.18, e2),
    )
    draw_centered_text(
        ctx,
        "SAN DIGITAL CINEMATIC INTELLIGENCE OS  •  V17.0",
        W * 0.5,
        H * 0.84,
        20,
        (0.72, 0.84, 0.96, 0.80 * e2),
        bold=False,
    )


SCENE_RENDERERS = {
    "scene_01_hook": render_scene_01_hook,
    "scene_02_neural_net": render_scene_02_neural_net,
    "scene_03_exponential_chart": render_scene_03_exponential_chart,
    "scene_04_human_vs_ai": render_scene_04_human_vs_ai,
    "scene_05_intelligence_explosion": render_scene_05_intelligence_explosion,
    "scene_06_scientific_renaissance": render_scene_06_scientific_renaissance,
    "scene_07_alignment_risk": render_scene_07_alignment_risk,
    "scene_08_conclusion": render_scene_08_conclusion,
}


def render_single_scene_frame(
    scene: dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    t_local: float,
    t_global: float,
    total_dur: float,
) -> np.ndarray:
    """Render one crisp 1920x1080 RGB frame with PyCairo."""
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    fn = SCENE_RENDERERS[scene["renderer"]]
    fn(ctx, t_local, float(scene["duration_seconds"]), t_global)
    draw_hud_chrome(
        ctx,
        scene_idx=scene_idx,
        total_scenes=total_scenes,
        chapter_title=scene["title"],
        epistemic_label=scene["epistemic_label"],
        t_local=t_local,
        t_global=t_global,
        total_dur=total_dur,
    )

    buf = np.frombuffer(surface.get_data(), dtype=np.uint8).reshape((H, W, 4))
    # Cairo ARGB32 on little-endian is BGRA -> convert to BGR
    return buf[:, :, :3].copy()


def apply_cinematic_post(bgr: np.ndarray, vignette_mask: np.ndarray, frame_idx: int, total_frames: int) -> np.ndarray:
    """Additive soft bloom + subtle Rec.709 contrast + vignette + intro/outro fade."""
    # Fast half-res Gaussian bloom for luminous vector glow
    small = cv2.resize(bgr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    bright = cv2.threshold(small, 140, 255, cv2.THRESH_TOZERO)[1]
    glow = cv2.GaussianBlur(bright, (0, 0), sigmaX=7.5, sigmaY=7.5)
    glow_full = cv2.resize(glow, (W, H), interpolation=cv2.INTER_LINEAR)
    out = cv2.addWeighted(bgr, 1.0, glow_full, 0.34, 0)

    # Apply subtle radial vignette
    out = (out.astype(np.float32) * vignette_mask).clip(0, 255).astype(np.uint8)

    # Intro fade-in (first 12 frames = 0.4s) & Outro fade-out (last 24 frames = 0.8s)
    if frame_idx < 12:
        out = (out.astype(np.float32) * (frame_idx / 12.0)).astype(np.uint8)
    elif frame_idx >= total_frames - 24:
        rem = max(0, total_frames - 1 - frame_idx)
        out = (out.astype(np.float32) * (rem / 24.0)).astype(np.uint8)
    return out


def render_chunk(args: tuple[int, int, int, dict[str, Any], str]) -> str:
    """Render a contiguous frame range [start_f, end_f) directly to a lossless-ish H.264 chunk."""
    chunk_id, start_f, end_f, csf, out_path_str = args
    scenes = csf["scenes"]
    total_dur = float(csf["output"]["target_duration_seconds"])
    total_frames = int(round(total_dur * FPS))

    # Build scene time windows
    windows = []
    cur = 0.0
    for idx, sc in enumerate(scenes):
        d = float(sc["duration_seconds"])
        windows.append((idx, sc, cur, cur + d))
        cur += d

    # Precompute radial vignette mask once per worker
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W * 0.5) / (W * 0.5)
    ny = (yy - H * 0.5) / (H * 0.5)
    vignette = (1.0 - 0.24 * (nx * nx + ny * ny)).clip(0.68, 1.0)[:, :, None]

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
        # Find active scene
        active = windows[-1]
        for w in windows:
            if w[2] <= t < w[3]:
                active = w
                break
        idx, sc, s0, s1 = active
        frame = render_single_scene_frame(sc, idx, len(scenes), t - s0, t, total_dur)

        # Smooth cross-dissolve during final TRANSITION_S of scene into next scene
        if idx + 1 < len(windows) and (s1 - t) < TRANSITION_S:
            n_idx, n_sc, n_s0, _ = windows[idx + 1]
            alpha = clamp01(1.0 - (s1 - t) / TRANSITION_S)
            next_frame = render_single_scene_frame(n_sc, n_idx, len(scenes), max(0.0, t - n_s0), t, total_dur)
            frame = cv2.addWeighted(frame, 1.0 - alpha, next_frame, alpha, 0)

        frame = apply_cinematic_post(frame, vignette, f, total_frames)
        proc.stdin.write(frame.tobytes())

    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg chunk {chunk_id} failed with exit code {rc}")
    return out_path_str


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: render_2d_documentary.py <project.csf.json> <build_dir>")
        return 1

    csf_path = Path(sys.argv[1])
    build_dir = Path(sys.argv[2])
    csf = json.loads(csf_path.read_text(encoding="utf-8"))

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
            jobs.append((i, sf, ef, csf, str(chunk_dir / f"chunk_{i:02d}.mp4")))

    print(f"[VisualEngine] Rendering {total_frames} frames (1920x1080 @ {FPS} FPS) across {len(jobs)} CPU workers...")
    with ProcessPoolExecutor(max_workers=len(jobs)) as ex:
        chunk_paths = list(ex.map(render_chunk, jobs))

    concat_list = chunk_dir / "concat.txt"
    concat_list.write_text("\n".join(f"file '{Path(p).resolve()}'" for p in chunk_paths) + "\n", encoding="utf-8")

    raw_video = build_dir / "video_silent_1080p.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c",
            "copy",
            str(raw_video),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    print(f"[VisualEngine] Assembled silent 1080p 30 FPS animated master -> {raw_video}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

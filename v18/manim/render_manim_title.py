#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V18.0)
Real Manim Community Edition — Mathematical Constellation & Finale Title Overlay
Rendered remotely on GitHub Actions to provide verified Manim execution evidence
and crisp cinematic mathematical motion graphics.
"""

from __future__ import annotations

from manim import (
    BLUE_B,
    BLUE_C,
    DOWN,
    FadeIn,
    FadeOut,
    GOLD_B,
    ORANGE,
    Scene,
    Text,
    UP,
    VGroup,
    WHITE,
    Write,
    config,
)


class FinaleTitleOverlay(Scene):
    """Minimalist editorial cinema closing typography rendered with Manim."""

    def construct(self) -> None:
        self.camera.background_color = "#000000"
        line1 = Text(
            "Superintelligence is not destiny.",
            font="DejaVu Sans",
            font_size=44,
            color=WHITE,
            weight="BOLD",
        ).shift(UP * 0.45)

        line2 = Text(
            "It is a choice.",
            font="DejaVu Sans",
            font_size=56,
            color=GOLD_B,
            weight="BOLD",
        ).next_to(line1, DOWN, buff=0.45)

        sub = Text(
            "SAN DIGITAL DOCUMENTARY STUDIO  •  V18.0",
            font="DejaVu Sans",
            font_size=18,
            color=BLUE_B,
        ).next_to(line2, DOWN, buff=0.95)

        self.play(Write(line1, run_time=1.8))
        self.play(FadeIn(line2, shift=UP * 0.25, run_time=1.2))
        self.play(FadeIn(sub, run_time=0.8))
        self.wait(2.2)
        self.play(FadeOut(VGroup(line1, line2, sub), run_time=1.0))

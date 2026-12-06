#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V19.0)
Real Manim Community Edition — Scientific & Editorial Motion Graphics
1. RecursiveSelfImprovement (4.0s @ 1920x1080 30 FPS) -> Composited directly into SHOT-12
2. FinaleTitleOverlay (3.6s @ 1920x1080 30 FPS) -> Composited directly into SHOT-18
"""

from __future__ import annotations

from manim import (
    Arrow,
    BLUE_B,
    BLUE_C,
    Circle,
    Create,
    CurvedArrow,
    DOWN,
    FadeIn,
    FadeOut,
    GOLD_B,
    LEFT,
    RIGHT,
    RoundedRectangle,
    Scene,
    TEAL_C,
    Text,
    UP,
    VGroup,
    WHITE,
    Write,
)


class RecursiveSelfImprovement(Scene):
    """4.0s animated scientific diagram explaining recursive self-improvement (SHOT-12)."""

    def construct(self) -> None:
        self.camera.background_color = "#0E1A2E"

        # Immediate subtle glowing orbital backdrop so frame 0 has rich cinematic depth (zero dark frames)
        halo1 = Circle(radius=3.4, color=BLUE_C, stroke_opacity=0.22, stroke_width=2)
        halo2 = Circle(radius=4.6, color=TEAL_C, stroke_opacity=0.14, stroke_width=1.5)
        self.add(halo1, halo2)

        title = Text(
            "HYPOTHETICAL  ·  RECURSIVE SELF-IMPROVEMENT",
            font="DejaVu Sans",
            font_size=22,
            color=GOLD_B,
            weight="BOLD",
        ).to_edge(UP, buff=0.55)

        def make_node(label: str, sub: str, col):
            box = RoundedRectangle(corner_radius=0.18, width=3.2, height=1.35, stroke_color=col, stroke_width=3, fill_color="#0D1829", fill_opacity=0.92)
            t1 = Text(label, font="DejaVu Sans", font_size=24, color=WHITE, weight="BOLD").move_to(box.get_center() + UP * 0.22)
            t2 = Text(sub, font="DejaVu Sans", font_size=16, color=col).move_to(box.get_center() + DOWN * 0.28)
            return VGroup(box, t1, t2)

        n1 = make_node("AI SYSTEM v1", "Designs Architecture", BLUE_C).shift(LEFT * 4.0 + UP * 0.2)
        n2 = make_node("AI SYSTEM v2", "Higher Capability", TEAL_C).shift(RIGHT * 0.0 + UP * 0.2)
        n3 = make_node("SUPERINTELLIGENCE", "Rapid Feedback Loop", GOLD_B).shift(RIGHT * 4.2 + UP * 0.2)

        a1 = Arrow(n1.get_right(), n2.get_left(), buff=0.12, color=BLUE_B, stroke_width=4)
        a2 = Arrow(n2.get_right(), n3.get_left(), buff=0.12, color=TEAL_C, stroke_width=4)
        loop = CurvedArrow(n3.get_bottom() + DOWN * 0.15, n1.get_bottom() + DOWN * 0.15, angle=-0.55, color=GOLD_B, stroke_width=4)
        loop_lbl = Text("Iterative Self-Optimization Cycle", font="DejaVu Sans", font_size=20, color=GOLD_B).next_to(loop, DOWN, buff=0.18)

        self.play(FadeIn(title, run_time=0.4), FadeIn(n1, shift=UP * 0.2, run_time=0.5))
        self.play(Create(a1, run_time=0.45), FadeIn(n2, shift=UP * 0.2, run_time=0.5))
        self.play(Create(a2, run_time=0.45), FadeIn(n3, shift=UP * 0.2, run_time=0.5))
        self.play(Create(loop, run_time=0.65), FadeIn(loop_lbl, run_time=0.45))
        self.wait(0.75)


class FinaleTitleOverlay(Scene):
    """3.6s minimalist cinema closing title rendered with Manim (composited over SHOT-18)."""

    def construct(self) -> None:
        self.camera.background_color = "#000000"
        l1 = Text("Superintelligence is not destiny.", font="DejaVu Sans", font_size=46, color=WHITE, weight="BOLD").shift(UP * 0.45)
        l2 = Text("It is a choice.", font="DejaVu Sans", font_size=60, color=GOLD_B, weight="BOLD").next_to(l1, DOWN, buff=0.42)
        sub = Text("SAN DIGITAL DOCUMENTARY STUDIO  ·  V19.0", font="DejaVu Sans", font_size=18, color=BLUE_B).next_to(l2, DOWN, buff=0.85)

        self.play(Write(l1, run_time=1.2))
        self.play(FadeIn(l2, shift=UP * 0.2, run_time=0.85))
        self.play(FadeIn(sub, run_time=0.5))
        self.wait(1.05)

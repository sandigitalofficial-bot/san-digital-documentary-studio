#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V17.0)
Original Cinematic Music, Sound Design & Broadcast Mastering Engine (V16.0 Part 23)
- 100% original procedural 48 kHz stereo documentary soundtrack (zero copyright risk)
- Scene-synced transition whooshes, neural chimes, and cinematic sub-impacts
- FFmpeg sidechain audio ducking + two-pass EBU R128 (-14.0 LUFS, <= -1.5 dBTP) mastering
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import scipy.io.wavfile as wavfile
from scipy.signal import butter, sosfilt

SR = 48000


def lowpass(sig: np.ndarray, cutoff_hz: float, order: int = 4) -> np.ndarray:
    sos = butter(order, min(cutoff_hz, SR * 0.45), btype="low", fs=SR, output="sos")
    return sosfilt(sos, sig)


def bandpass(sig: np.ndarray, low_hz: float, high_hz: float, order: int = 3) -> np.ndarray:
    sos = butter(order, [low_hz, min(high_hz, SR * 0.45)], btype="band", fs=SR, output="sos")
    return sosfilt(sos, sig)


def synth_warm_pad(t: np.ndarray, freqs: list[float], amp: float) -> tuple[np.ndarray, np.ndarray]:
    """Generate a lush stereo detuned cinematic pad chord."""
    left = np.zeros_like(t, dtype=np.float64)
    right = np.zeros_like(t, dtype=np.float64)
    for i, f in enumerate(freqs):
        detune = 1.0 + (0.0028 if i % 2 == 0 else -0.0028)
        ph_l = 2.0 * np.pi * f * t
        ph_r = 2.0 * np.pi * (f * detune) * t
        # Soft triangle + sine blend for rich, non-harsh warmth
        w_l = 0.70 * np.sin(ph_l) + 0.22 * np.sin(2.0 * ph_l) + 0.08 * np.sin(3.0 * ph_l)
        w_r = 0.70 * np.sin(ph_r) + 0.22 * np.sin(2.0 * ph_r) + 0.08 * np.sin(3.0 * ph_r)
        left += w_l
        right += w_r
    norm = max(1.0, len(freqs))
    return (left / norm) * amp, (right / norm) * amp


def build_soundtrack_and_sfx(csf: dict[str, Any], out_wav: Path) -> None:
    dur = float(csf["output"]["target_duration_seconds"])
    n = int(round(dur * SR))
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float64)

    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    # 8-bar cinematic D-minor documentary progression (7.5s per harmonic movement)
    chords = [
        (0.0, 7.5, [73.42, 146.83, 220.00, 261.63, 329.63]),   # Dm9 — Wonder & Hook
        (7.5, 15.5, [58.27, 116.54, 174.61, 220.00, 293.66]),  # Bbmaj7 — Neural Architecture
        (15.5, 23.5, [87.31, 174.61, 220.00, 261.63, 329.63]), # Fmaj7 — Exponential Scaling
        (23.5, 31.5, [65.41, 130.81, 196.00, 246.94, 293.66]), # Cmaj9 — Human vs Silicon
        (31.5, 39.5, [73.42, 146.83, 220.00, 293.66, 349.23]), # Dm(add4) — Superintelligence
        (39.5, 46.5, [58.27, 174.61, 220.00, 261.63, 349.23]), # Bbmaj9 — Scientific Renaissance
        (46.5, 53.5, [55.00, 110.00, 164.81, 220.00, 277.18]), # A7sus/maj tension — Control Problem
        (53.5, 60.0, [73.42, 146.83, 220.00, 293.66, 440.00]), # Dm resolution — The Choice Ahead
    ]

    for s0, s1, freqs in chords:
        i0 = int(round(s0 * SR))
        i1 = min(n, int(round(s1 * SR)))
        if i1 <= i0:
            continue
        seg_t = t[i0:i1] - s0
        seg_dur = (i1 - i0) / SR
        # Smooth crossfade envelope
        env = np.ones_like(seg_t)
        fade_in = min(int(1.2 * SR), len(env) // 3)
        fade_out = min(int(1.4 * SR), len(env) // 3)
        env[:fade_in] *= np.linspace(0.0, 1.0, fade_in) ** 1.5
        env[-fade_out:] *= np.linspace(1.0, 0.0, fade_out) ** 1.5
        pl, pr = synth_warm_pad(seg_t, freqs, amp=0.22)
        left[i0:i1] += pl * env
        right[i0:i1] += pr * env

    # Subtle rhythmic documentary pulse (15.0s to 52.0s, 112 BPM = 0.5357s per beat)
    beat_period = 60.0 / 112.0
    arp_notes = [293.66, 349.23, 440.00, 523.25, 440.00, 349.23, 329.63, 261.63]
    beat_idx = 0
    bt = 14.5
    while bt < 52.5:
        i0 = int(round(bt * SR))
        note_len = int(round(0.42 * SR))
        i1 = min(n, i0 + note_len)
        if i1 > i0:
            nt = np.linspace(0.0, (i1 - i0) / SR, i1 - i0, endpoint=False)
            freq = arp_notes[beat_idx % len(arp_notes)]
            # Intensity rises gently toward mid-documentary
            arc = np.sin(np.pi * max(0.0, min(1.0, (bt - 14.5) / 38.0)))
            env = np.exp(-nt * 7.5) * (1.0 - np.exp(-nt * 160.0))
            tone = (0.75 * np.sin(2.0 * np.pi * freq * nt) + 0.25 * np.sin(4.0 * np.pi * freq * nt)) * env
            pan = 0.5 + 0.28 * np.sin(beat_idx * 0.9)
            gain = 0.045 + 0.035 * arc
            left[i0:i1] += tone * gain * (1.0 - pan)
            right[i0:i1] += tone * gain * pan
        bt += beat_period * 0.5
        beat_idx += 1

    # Filter the musical bed softly for cinematic warmth
    left = lowpass(left, 1850.0, order=3)
    right = lowpass(right, 1850.0, order=3)

    # Scene-synced sound design: soft whooshes & crystalline neural accents
    rng = np.random.default_rng(2035)
    cursor = 0.0
    for idx, sc in enumerate(csf["scenes"]):
        dur_s = float(sc["duration_seconds"])
        if idx == 0:
            # Opening deep cinematic sub-impact
            i0 = int(round(0.15 * SR))
            ilen = int(round(2.4 * SR))
            i1 = min(n, i0 + ilen)
            st = np.linspace(0.0, (i1 - i0) / SR, i1 - i0, endpoint=False)
            f_sweep = 95.0 * np.exp(-st * 1.4) + 38.0
            sub = np.sin(2.0 * np.pi * np.cumsum(f_sweep) / SR) * np.exp(-st * 1.6) * 0.26
            left[i0:i1] += sub
            right[i0:i1] += sub
        else:
            # Smooth transition air-whoosh centered on scene boundary
            w_dur = 0.9
            i0 = max(0, int(round((cursor - 0.45) * SR)))
            i1 = min(n, i0 + int(round(w_dur * SR)))
            if i1 > i0:
                noise = rng.normal(0.0, 1.0, i1 - i0)
                noise = bandpass(noise, 180.0, 1400.0, order=3)
                wt = np.linspace(0.0, 1.0, i1 - i0)
                w_env = np.sin(np.pi * wt) ** 2 * 0.055
                left[i0:i1] += noise * w_env * 0.92
                right[i0:i1] += noise * w_env * 1.08

            # Soft crystalline accent chime at scene reveal
            c0 = int(round((cursor + 0.05) * SR))
            c1 = min(n, c0 + int(round(1.1 * SR)))
            if c1 > c0:
                ct = np.linspace(0.0, (c1 - c0) / SR, c1 - c0, endpoint=False)
                cf = 587.33 if idx % 2 == 1 else 659.25  # D5 / E5
                chime = np.sin(2.0 * np.pi * cf * ct) * np.exp(-ct * 4.5) * 0.042
                left[c0:c1] += chime
                right[c0:c1] += chime * 0.95
        cursor += dur_s

    # Overall gentle fade-in (0.8s) and fade-out (2.2s)
    fi = int(round(0.8 * SR))
    fo = int(round(2.2 * SR))
    left[:fi] *= np.linspace(0.0, 1.0, fi)
    right[:fi] *= np.linspace(0.0, 1.0, fi)
    left[-fo:] *= np.linspace(1.0, 0.0, fo) ** 1.4
    right[-fo:] *= np.linspace(1.0, 0.0, fo) ** 1.4

    stereo = np.stack([np.clip(left, -0.95, 0.95), np.clip(right, -0.95, 0.95)], axis=1)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(out_wav, SR, (stereo * 32767.0).astype(np.int16))


def master_mix_with_ducking(narration_wav: Path, music_wav: Path, master_wav: Path) -> dict[str, Any]:
    """Mix narration + score with FFmpeg sidechain ducking and two-pass EBU R128 (-14 LUFS)."""
    pre_master = master_wav.parent / "pre_master_mix.wav"

    # Sidechain duck music under narration cleanly
    filter_complex = (
        "[0:a]asplit=2[narr][narr_sc];"
        "[1:a]volume=0.46[mus];"
        "[mus][narr_sc]sidechaincompress=threshold=0.025:ratio=6:attack=25:release=320:makeup=1[mus_ducked];"
        "[narr][mus_ducked]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,"
        "alimiter=limit=0.95[mix]"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(narration_wav),
            "-i",
            str(music_wav),
            "-filter_complex",
            filter_complex,
            "-map",
            "[mix]",
            "-ar",
            str(SR),
            "-ac",
            "2",
            str(pre_master),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    # Pass 1: Measure loudness
    p1 = subprocess.run(
        [
            "ffmpeg",
            "-i",
            str(pre_master),
            "-af",
            "loudnorm=I=-14.0:TP=-1.5:LRA=9:print_format=json",
            "-f",
            "null",
            "-",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    match = re.search(r"\{[\s\S]*\}", p1.stderr)
    if not match:
        raise RuntimeError("Failed to parse loudnorm pass 1 JSON")
    stats = json.loads(match.group(0))

    # Pass 2: Linear EBU R128 mastering
    ln_filter = (
        f"loudnorm=I=-14.0:TP=-1.5:LRA=9:linear=true:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}"
    )
    p2 = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(pre_master),
            "-af",
            ln_filter,
            "-ar",
            str(SR),
            "-ac",
            "2",
            str(master_wav),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return {
        "input_i": stats["input_i"],
        "input_tp": stats["input_tp"],
        "target_lufs": -14.0,
        "target_tp_dbtp": -1.5,
        "sample_rate_hz": SR,
        "channels": 2,
    }


def main() -> int:
    if len(sys.argv) < 4:
        print("Usage: sound_studio.py <project.csf.json> <build_dir> <deliverables_dir>")
        return 1

    csf_path = Path(sys.argv[1])
    build_dir = Path(sys.argv[2])
    deliverables_dir = Path(sys.argv[3])

    csf = json.loads(csf_path.read_text(encoding="utf-8"))
    audio_dir = build_dir / "audio"
    music_wav = audio_dir / "soundtrack_sfx.wav"
    master_wav = audio_dir / "master_mix.wav"
    narration_wav = deliverables_dir / "Narration.wav"

    build_soundtrack_and_sfx(csf, music_wav)
    mix_stats = master_mix_with_ducking(narration_wav, music_wav, master_wav)
    (audio_dir / "mix_meta.json").write_text(json.dumps(mix_stats, indent=2), encoding="utf-8")
    print(f"[SoundStudio] Synthesized original 60s score & mastered audio -> {master_wav}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

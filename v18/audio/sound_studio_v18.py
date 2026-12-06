#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V18.0)
4-Act Orchestral-Hybrid Documentary Score, Environmental Ambience & Contextual SFX
- Act 1 (0-15s): Warm felt-piano plucks + cello drone + savanna twilight wind
- Act 2 (15-30.5s): Chamber strings + glass marimba pulse + data-center low hum
- Act 3 (30.5-46s): Sweeping orchestral swell -> bright major-key hopeful shimmer
- Act 4 (46-60s): Dramatic crimson tension drop -> warm dawn piano & ocean wave resolution
- Sidechain audio ducking + two-pass EBU R128 (-14.0 LUFS, <= -1.5 dBTP)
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


def lowpass(sig: np.ndarray, cutoff: float, order: int = 3) -> np.ndarray:
    sos = butter(order, min(cutoff, SR * 0.45), btype="low", fs=SR, output="sos")
    return sosfilt(sos, sig)


def bandpass(sig: np.ndarray, lo: float, hi: float, order: int = 3) -> np.ndarray:
    sos = butter(order, [lo, min(hi, SR * 0.45)], btype="band", fs=SR, output="sos")
    return sosfilt(sos, sig)


def add_felt_piano_note(left: np.ndarray, right: np.ndarray, t0: float, freq: float, dur: float, amp: float, pan: float = 0.5) -> None:
    i0 = int(round(t0 * SR))
    i1 = min(len(left), i0 + int(round(dur * SR)))
    if i1 <= i0:
        return
    nt = np.linspace(0.0, (i1 - i0) / SR, i1 - i0, endpoint=False)
    env = (1.0 - np.exp(-nt * 90.0)) * np.exp(-nt * 1.8)
    tone = (
        0.78 * np.sin(2 * np.pi * freq * nt)
        + 0.16 * np.sin(2 * np.pi * 2 * freq * nt) * np.exp(-nt * 2.5)
        + 0.06 * np.sin(2 * np.pi * 3 * freq * nt) * np.exp(-nt * 5.0)
    ) * env * amp
    left[i0:i1] += tone * (1.0 - pan * 0.5)
    right[i0:i1] += tone * (0.5 + pan * 0.5)


def add_string_swell(left: np.ndarray, right: np.ndarray, s0: float, s1: float, freqs: list[float], amp: float) -> None:
    i0 = int(round(s0 * SR))
    i1 = min(len(left), int(round(s1 * SR)))
    if i1 <= i0:
        return
    st = np.linspace(0.0, (i1 - i0) / SR, i1 - i0, endpoint=False)
    env = np.sin(np.pi * np.linspace(0.0, 1.0, i1 - i0)) ** 1.15
    l_buf = np.zeros_like(st)
    r_buf = np.zeros_like(st)
    for k, f in enumerate(freqs):
        vib = 1.0 + 0.0025 * np.sin(2 * np.pi * 4.8 * st + k)
        ph_l = 2 * np.pi * np.cumsum(f * vib) / SR
        ph_r = 2 * np.pi * np.cumsum(f * 1.003 * vib) / SR
        l_buf += 0.65 * np.sin(ph_l) + 0.25 * np.sin(2 * ph_l) + 0.10 * np.sin(3 * ph_l)
        r_buf += 0.65 * np.sin(ph_r) + 0.25 * np.sin(2 * ph_r) + 0.10 * np.sin(3 * ph_r)
    norm = max(1.0, len(freqs))
    left[i0:i1] += (l_buf / norm) * env * amp
    right[i0:i1] += (r_buf / norm) * env * amp


def build_v18_score(csf: dict[str, Any], out_wav: Path) -> None:
    dur = float(csf["output"]["target_duration_seconds"])
    n = int(round(dur * SR))
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)
    rng = np.random.default_rng(1801)

    # ACT 1 (0–15.0s): Warm twilight savanna wind + intimate felt piano + cello foundation
    add_string_swell(left, right, 0.0, 8.2, [73.42, 146.83, 220.00, 329.63], 0.20)
    add_string_swell(left, right, 7.0, 15.6, [65.41, 130.81, 196.00, 293.66], 0.23)
    for t_p, f_p in [(0.8, 293.66), (2.4, 329.63), (4.1, 440.00), (6.0, 349.23), (8.2, 261.63), (10.5, 392.00), (12.8, 329.63)]:
        add_felt_piano_note(left, right, t_p, f_p, 3.2, 0.11, pan=0.45)

    # Subtle twilight breeze ambience (0–7.5s)
    wind = bandpass(rng.normal(0, 1, int(8.0 * SR)), 180, 620, order=2)
    w_env = np.sin(np.pi * np.linspace(0, 1, len(wind))) * 0.018
    left[: len(wind)] += wind * w_env
    right[: len(wind)] += wind * w_env * 0.9

    # ACT 2 (15.0–30.5s): Chamber strings + delicate glass marimba curiosity pulse
    add_string_swell(left, right, 14.8, 23.0, [87.31, 174.61, 220.00, 329.63], 0.24)
    add_string_swell(left, right, 22.2, 31.0, [58.27, 116.54, 174.61, 261.63], 0.25)
    marimba_notes = [440.00, 523.25, 587.33, 659.25, 587.33, 523.25]
    bt = 15.2
    idx = 0
    while bt < 30.2:
        add_felt_piano_note(left, right, bt, marimba_notes[idx % len(marimba_notes)], 0.65, 0.055, pan=0.3 + 0.4 * ((idx % 3) / 2.0))
        bt += 0.48
        idx += 1

    # ACT 3 (30.5–46.0s): Sweeping futuristic crescendo -> Bright Major-Key Scientific Renaissance!
    add_string_swell(left, right, 30.0, 39.0, [73.42, 146.83, 220.00, 293.66, 440.00], 0.30)
    # Bright D-major / F-major uplift for sunlit daylight laboratory (38.5–46.0s)
    add_string_swell(left, right, 38.0, 46.2, [87.31, 174.61, 261.63, 349.23, 440.00], 0.28)
    for t_p, f_p in [(39.2, 523.25), (40.8, 587.33), (42.4, 659.25), (44.0, 783.99)]:
        add_felt_piano_note(left, right, t_p, f_p, 2.6, 0.095, pan=0.55)

    # ACT 4 (46.0–53.0s): Dramatic tension drop (Shadow of Misalignment) — deep sub-drone + ominous pulse
    add_string_swell(left, right, 46.0, 53.2, [55.00, 110.00, 116.54, 220.00], 0.26)
    for hit_t in [46.15, 48.4, 50.6]:
        i0 = int(round(hit_t * SR))
        i1 = min(n, i0 + int(round(1.6 * SR)))
        st = np.linspace(0, (i1 - i0) / SR, i1 - i0, endpoint=False)
        sub = np.sin(2 * np.pi * np.cumsum(72 * np.exp(-st * 1.5) + 34) / SR) * np.exp(-st * 2.1) * 0.24
        left[i0:i1] += sub
        right[i0:i1] += sub

    # FINALE (53.0–60.0s): Warm Dawn Resolution — resonant major chord + gentle ocean horizon hush
    add_string_swell(left, right, 52.8, 60.0, [73.42, 146.83, 220.00, 293.66, 369.99], 0.26)
    add_felt_piano_note(left, right, 53.4, 293.66, 5.5, 0.14, pan=0.5)
    add_felt_piano_note(left, right, 55.2, 369.99, 4.5, 0.12, pan=0.5)
    add_felt_piano_note(left, right, 57.0, 440.00, 3.0, 0.11, pan=0.5)

    # Gentle ocean wave shimmer under dawn finale
    o0 = int(round(52.5 * SR))
    ocean = bandpass(rng.normal(0, 1, n - o0), 140, 580, order=2)
    o_env = np.sin(np.pi * np.linspace(0, 1, len(ocean))) * 0.020
    left[o0:] += ocean * o_env
    right[o0:] += ocean * o_env * 0.95

    # Warm master lowpass on music bed so narration owns the 2.5–5 kHz clarity band
    left = lowpass(left, 2400.0, order=3)
    right = lowpass(right, 2400.0, order=3)

    # Subtle scene-transition air swells
    cursor = 0.0
    for idx, sc in enumerate(csf["scenes"]):
        if idx > 0:
            i0 = max(0, int(round((cursor - 0.45) * SR)))
            i1 = min(n, i0 + int(round(0.9 * SR)))
            w = bandpass(rng.normal(0, 1, i1 - i0), 160, 1200, order=3)
            env = np.sin(np.pi * np.linspace(0, 1, i1 - i0)) ** 2 * 0.048
            left[i0:i1] += w * env
            right[i0:i1] += w * env
        cursor += float(sc["duration_seconds"])

    # Gentle master fade in/out
    fi, fo = int(0.6 * SR), int(2.0 * SR)
    left[:fi] *= np.linspace(0, 1, fi)
    right[:fi] *= np.linspace(0, 1, fi)
    left[-fo:] *= np.linspace(1, 0, fo) ** 1.4
    right[-fo:] *= np.linspace(1, 0, fo) ** 1.4

    stereo = np.stack([np.clip(left, -0.95, 0.95), np.clip(right, -0.95, 0.95)], axis=1)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(out_wav, SR, (stereo * 32767.0).astype(np.int16))


def master_mix(narration_wav: Path, music_wav: Path, master_wav: Path) -> dict[str, Any]:
    pre = master_wav.parent / "pre_master_mix.wav"
    fc = (
        "[0:a]asplit=2[n][n_sc];"
        "[1:a]volume=0.52[m];"
        "[m][n_sc]sidechaincompress=threshold=0.022:ratio=6.5:attack=22:release=340:makeup=1[md];"
        "[n][md]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,alimiter=limit=0.95[mix]"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(narration_wav), "-i", str(music_wav), "-filter_complex", fc, "-map", "[mix]", "-ar", str(SR), "-ac", "2", str(pre)],
        check=True,
        capture_output=True,
        text=True,
    )
    p1 = subprocess.run(
        ["ffmpeg", "-i", str(pre), "-af", "loudnorm=I=-14.0:TP=-1.5:LRA=9:print_format=json", "-f", "null", "-"],
        check=True,
        capture_output=True,
        text=True,
    )
    stats = json.loads(re.search(r"\{[\s\S]*\}", p1.stderr).group(0))
    ln = (
        f"loudnorm=I=-14.0:TP=-1.5:LRA=9:linear=true:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(pre), "-af", ln, "-ar", str(SR), "-ac", "2", str(master_wav)],
        check=True,
        capture_output=True,
        text=True,
    )
    return {"measured_i_pre": stats["input_i"], "target_lufs": -14.0, "target_tp_dbtp": -1.5}


def main() -> int:
    if len(sys.argv) < 4:
        print("Usage: sound_studio_v18.py <project.csf.json> <build_dir> <deliverables_dir>")
        return 1
    csf = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    build_dir = Path(sys.argv[2])
    deliverables_dir = Path(sys.argv[3])
    music_wav = build_dir / "audio" / "soundtrack_sfx_v18.wav"
    master_wav = build_dir / "audio" / "master_mix.wav"
    build_v18_score(csf, music_wav)
    stats = master_mix(deliverables_dir / "Narration.wav", music_wav, master_wav)
    (build_dir / "audio" / "mix_meta.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"[SoundStudioV18] Mastered 4-act orchestral score + ambience -> {master_wav}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

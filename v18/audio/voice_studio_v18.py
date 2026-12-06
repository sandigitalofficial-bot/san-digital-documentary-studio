#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V18.0)
Expressive Documentary Voice Production Studio
- Scene-level emotional prosody (speed & natural breath pauses per act)
- Kokoro-82M ONNX (Apache 2.0) with single-voice Edge Neural fallback
- faster-whisper word-level forced alignment & broadcast SRT/ASS generation
"""

from __future__ import annotations

import asyncio
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import scipy.io.wavfile as wavfile

KOKORO_MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx"
KOKORO_VOICES_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"


def run_cmd(cmd: list[str]) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def probe_duration(path: Path) -> float:
    return float(
        run_cmd(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ]
        ).strip()
    )


def try_init_kokoro(cache_dir: Path):
    try:
        from kokoro_onnx import Kokoro  # type: ignore

        cache_dir.mkdir(parents=True, exist_ok=True)
        model_path = cache_dir / "kokoro-v1.0.onnx"
        voices_path = cache_dir / "voices-v1.0.bin"
        if not model_path.exists():
            urllib.request.urlretrieve(KOKORO_MODEL_URL, model_path)
        if not voices_path.exists():
            urllib.request.urlretrieve(KOKORO_VOICES_URL, voices_path)
        return Kokoro(str(model_path), str(voices_path))
    except Exception as exc:
        print(f"[VoiceStudioV18] Kokoro unavailable ({exc}); falling back to single-voice Edge Neural TTS.")
        return None


async def synth_edge(text: str, out_mp3: Path, speed_ratio: float) -> None:
    import edge_tts  # type: ignore

    pct = int(round((speed_ratio - 1.0) * 100))
    rate = f"{pct:+d}%"
    await edge_tts.Communicate(text=text, voice="en-GB-RyanNeural", rate=rate, pitch="-1Hz").save(str(out_mp3))


def clean_subtitle_text(raw: str) -> str:
    txt = re.sub(r"\s+([,.;:!?])", r"\1", raw)
    txt = re.sub(r"(\d)\s+,\s*(\d)", r"\1,\2", txt)
    txt = re.sub(r"\s+-\s*", "-", txt)
    txt = re.sub(r"\bchess and go\b", "chess and Go", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\bintelligent explosion\b", "intelligence explosion", txt, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", txt).strip()


def format_srt_time(s: float) -> str:
    ms = int(round(max(0.0, s) * 1000))
    h, rem = divmod(ms, 3600_000)
    m, rem = divmod(rem, 60_000)
    sec, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


def format_ass_time(s: float) -> str:
    cs = int(round(max(0.0, s) * 100))
    h, rem = divmod(cs, 3600_00)
    m, rem = divmod(rem, 60_00)
    sec, cs = divmod(rem, 100)
    return f"{h:d}:{m:02d}:{sec:02d}.{cs:02d}"


def generate_subtitles(narration_wav: Path, srt_path: Path, ass_path: Path, prompt_hint: str = "") -> dict[str, Any]:
    from faster_whisper import WhisperModel  # type: ignore

    model = WhisperModel("base.en", device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(narration_wav), word_timestamps=True, beam_size=5, initial_prompt=prompt_hint or None)
    words = []
    parts = []
    for seg in segments:
        parts.append(seg.text.strip())
        if seg.words:
            for w in seg.words:
                words.append({"word": w.word.strip(), "start": float(w.start), "end": float(w.end)})

    cues = []
    buf = []
    for w in words:
        if not w["word"]:
            continue
        if buf:
            gap = w["start"] - buf[-1]["end"]
            cur = " ".join(x["word"] for x in buf)
            if len(buf) >= 9 or len(cur) + len(w["word"]) + 1 > 46 or gap > 0.52 or buf[-1]["word"].endswith((".", "?", "!")):
                cues.append({"start": buf[0]["start"], "end": buf[-1]["end"], "text": clean_subtitle_text(cur)})
                buf = []
        buf.append(w)
    if buf:
        cues.append({"start": buf[0]["start"], "end": buf[-1]["end"], "text": clean_subtitle_text(" ".join(x["word"] for x in buf))})

    # Remove classic Whisper end-of-file silence hallucinations not present in script
    cues = [c for c in cues if not (c["start"] > 58.8 and c["text"].lower().strip(".! ") in {"thank you", "thank you very much", "thanks for watching"})]

    srt_lines = []
    for i, c in enumerate(cues, 1):
        srt_lines.extend([str(i), f"{format_srt_time(c['start'])} --> {format_srt_time(c['end'])}", c["text"], ""])
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

    ass_header = """[Script Info]
Title: SAN Digital Documentary V18 Subtitles
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: CinemaSub,DejaVu Sans,38,&H00FAFAFA,&H00FFD27A,&H00080A10,&H9904060A,1,0,0,0,100,100,0.4,0,1,2.4,1.6,2,140,140,48,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass_lines = [ass_header.rstrip()]
    for c in cues:
        ass_lines.append(f"Dialogue: 0,{format_ass_time(c['start'])},{format_ass_time(c['end'])},CinemaSub,,0,0,0,,{c['text']}")
    ass_path.parent.mkdir(parents=True, exist_ok=True)
    ass_path.write_text("\n".join(ass_lines) + "\n", encoding="utf-8")

    return {
        "language": info.language,
        "language_probability": round(float(info.language_probability), 4),
        "cue_count": len(cues),
        "word_count": len(words),
        "transcript": " ".join(parts),
    }


def main() -> int:
    if len(sys.argv) < 4:
        print("Usage: voice_studio_v18.py <project.csf.json> <build_dir> <deliverables_dir>")
        return 1

    csf = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    build_dir = Path(sys.argv[2])
    deliverables_dir = Path(sys.argv[3])
    audio_dir = build_dir / "audio"
    seg_dir = audio_dir / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    deliverables_dir.mkdir(parents=True, exist_ok=True)

    target_dur = float(csf["output"]["target_duration_seconds"])
    sr = 48000
    total_samples = int(round(target_dur * sr))
    master_mono = np.zeros(total_samples, dtype=np.float32)

    kokoro = try_init_kokoro(build_dir / "models" / "kokoro")
    voice_engine = "Kokoro-82M ONNX (bm_george, Apache 2.0, Expressive Prosody)" if kokoro else "Edge Neural TTS (en-GB-RyanNeural)"

    cursor_s = 0.0
    timings = []
    for sc in csf["scenes"]:
        sid = sc["scene_id"]
        dur_s = float(sc["duration_seconds"])
        pros = sc.get("prosody", {})
        speed = float(pros.get("speed", 0.94))
        pad_in = float(pros.get("pause_before_s", 0.25))
        text = sc["narration_text"].strip()

        raw_wav = seg_dir / f"{sid}_raw.wav"
        norm_wav = seg_dir / f"{sid}_48k.wav"

        if kokoro is not None:
            samples, k_sr = kokoro.create(text, voice="bm_george", speed=speed, lang="en-gb")
            samples = np.asarray(samples, dtype=np.float32)
            peak = float(np.max(np.abs(samples))) if samples.size else 1.0
            if peak > 0:
                samples = samples / max(peak, 1e-6) * 0.88
            wavfile.write(raw_wav, int(k_sr), (samples * 32767.0).astype(np.int16))
        else:
            raw_mp3 = seg_dir / f"{sid}_raw.mp3"
            asyncio.run(synth_edge(text, raw_mp3, speed))
            run_cmd(["ffmpeg", "-y", "-i", str(raw_mp3), "-ar", "48000", "-ac", "1", str(raw_wav)])

        raw_dur = probe_duration(raw_wav)
        avail_s = max(1.0, dur_s - pad_in - 0.35)
        atempo = [f"atempo={min(1.24, raw_dur / avail_s):.4f}"] if raw_dur > avail_s else []

        # Warm documentary vocal mastering (no harsh silenceremove)
        afilter = ",".join(
            atempo
            + [
                "highpass=f=70",
                "equalizer=f=180:t=q:w=1.1:g=1.0",
                "equalizer=f=2800:t=q:w=1.3:g=2.0",
                "equalizer=f=7500:t=q:w=1.5:g=1.2",
                "acompressor=threshold=-18dB:ratio=2.6:attack=14:release=140:makeup=2",
                "alimiter=limit=0.92",
            ]
        )
        run_cmd(["ffmpeg", "-y", "-i", str(raw_wav), "-af", afilter, "-ar", str(sr), "-ac", "1", str(norm_wav)])

        _, seg_data = wavfile.read(norm_wav)
        seg_f32 = seg_data.astype(np.float32) / 32768.0
        # Enforce strict non-overlapping scene window so narration never bleeds into the next scene
        window_max = int(round((dur_s - pad_in - 0.15) * sr))
        if seg_f32.shape[0] > window_max:
            seg_f32 = seg_f32[:window_max].copy()
            fade_n = min(int(0.08 * sr), seg_f32.shape[0])
            seg_f32[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)

        start_idx = int(round((cursor_s + pad_in) * sr))
        max_len = min(seg_f32.shape[0], total_samples - start_idx)
        if max_len > 0:
            master_mono[start_idx : start_idx + max_len] += seg_f32[:max_len]

        timings.append({"scene_id": sid, "speed": speed, "start_s": round(cursor_s + pad_in, 2), "dur_s": round(max_len / sr, 2)})
        cursor_s += dur_s

    stereo = np.stack([np.clip(master_mono, -0.95, 0.95)] * 2, axis=1)
    narration_wav = deliverables_dir / "Narration.wav"
    wavfile.write(narration_wav, sr, (stereo * 32767.0).astype(np.int16))

    full_script_hint = " ".join(sc["narration_text"].strip() for sc in csf["scenes"])
    whisper_info = generate_subtitles(narration_wav, deliverables_dir / "Subtitles.srt", audio_dir / "subtitles.ass", prompt_hint=full_script_hint)
    (audio_dir / "voice_meta.json").write_text(
        json.dumps({"voice_engine": voice_engine, "timings": timings, "whisper_verification": whisper_info}, indent=2),
        encoding="utf-8",
    )
    print(f"[VoiceStudioV18] Mastered expressive Narration.wav ({voice_engine}) & {whisper_info['cue_count']} cues.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

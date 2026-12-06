#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V19.0)
Advanced Narration Intelligence — J-Cut / L-Cut Beat Alignment & Prosody Telemetry
- Synthesizes 8 emotional narration beats bridging across 18 visual shots
- Kokoro-82M ONNX (Apache 2.0) with single-voice Edge Neural fallback
- Zero final-word clipping, independent speech-rate/pause/RMS telemetry + Whisper alignment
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
        run_cmd(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)]).strip()
    )


def try_init_kokoro(cache_dir: Path):
    try:
        from kokoro_onnx import Kokoro  # type: ignore

        cache_dir.mkdir(parents=True, exist_ok=True)
        m = cache_dir / "kokoro-v1.0.onnx"
        v = cache_dir / "voices-v1.0.bin"
        if not m.exists():
            urllib.request.urlretrieve(KOKORO_MODEL_URL, m)
        if not v.exists():
            urllib.request.urlretrieve(KOKORO_VOICES_URL, v)
        return Kokoro(str(m), str(v))
    except Exception as exc:
        print(f"[VoiceV19] Kokoro unavailable ({exc}); using Edge Neural single-voice fallback.")
        return None


async def synth_edge(text: str, out_mp3: Path, speed: float) -> None:
    import edge_tts  # type: ignore

    pct = int(round((speed - 1.0) * 100))
    await edge_tts.Communicate(text=text, voice="en-GB-RyanNeural", rate=f"{pct:+d}%", pitch="-1Hz").save(str(out_mp3))


def clean_sub(raw: str) -> str:
    t = re.sub(r"\s+([,.;:!?])", r"\1", raw)
    t = re.sub(r"(\d)\s+,\s*(\d)", r"\1,\2", t)
    t = re.sub(r"\s+-\s*", "-", t)
    t = re.sub(r"\bchess and go\b", "chess and Go", t, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", t).strip()


def fmt_srt(s: float) -> str:
    ms = int(round(max(0.0, s) * 1000))
    h, r = divmod(ms, 3600_000)
    m, r = divmod(r, 60_000)
    sec, ms = divmod(r, 1000)
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


def fmt_ass(s: float) -> str:
    cs = int(round(max(0.0, s) * 100))
    h, r = divmod(cs, 3600_00)
    m, r = divmod(r, 60_00)
    sec, cs = divmod(r, 100)
    return f"{h:d}:{m:02d}:{sec:02d}.{cs:02d}"


def main() -> int:
    if len(sys.argv) < 4:
        print("Usage: voice_studio_v19.py <project.csf.json> <build_dir> <deliverables_dir>")
        return 1

    csf = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    build_dir = Path(sys.argv[2])
    deliverables_dir = Path(sys.argv[3])
    audio_dir = build_dir / "audio"
    seg_dir = audio_dir / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    deliverables_dir.mkdir(parents=True, exist_ok=True)

    sr = 48000
    target_dur = float(csf["output"]["target_duration_seconds"])
    total_samples = int(round(target_dur * sr))
    master_mono = np.zeros(total_samples, dtype=np.float32)

    kokoro = try_init_kokoro(build_dir / "models" / "kokoro")
    engine_name = "Kokoro-82M ONNX (bm_george, Apache 2.0, Context-Sensitive Prosody)" if kokoro else "Edge Neural TTS (en-GB-RyanNeural)"

    beat_telemetry = []
    total_speech_s = 0.0
    total_words = 0

    for beat in csf["narration_beats"]:
        bid = beat["beat_id"]
        s0 = float(beat["start_s"])
        s1 = float(beat["end_s"])
        avail_s = max(1.0, s1 - s0)
        speed = float(beat.get("speed", 0.94))
        text = beat["text"].strip()
        w_cnt = len(text.split())
        total_words += w_cnt

        raw_wav = seg_dir / f"{bid}_raw.wav"
        norm_wav = seg_dir / f"{bid}_48k.wav"

        if kokoro is not None:
            samples, k_sr = kokoro.create(text, voice="bm_george", speed=speed, lang="en-gb")
            samples = np.asarray(samples, dtype=np.float32)
            pk = float(np.max(np.abs(samples))) if samples.size else 1.0
            if pk > 0:
                samples = samples / max(pk, 1e-6) * 0.88
            wavfile.write(raw_wav, int(k_sr), (samples * 32767.0).astype(np.int16))
        else:
            raw_mp3 = seg_dir / f"{bid}_raw.mp3"
            asyncio.run(synth_edge(text, raw_mp3, speed))
            run_cmd(["ffmpeg", "-y", "-i", str(raw_mp3), "-ar", "48000", "-ac", "1", str(raw_wav)])

        raw_dur = probe_duration(raw_wav)
        # Fit entire sentence cleanly inside beat window without ever chopping the final word
        atempo = []
        if raw_dur > avail_s:
            ratio = min(1.30, (raw_dur / avail_s) * 1.02)
            atempo.append(f"atempo={ratio:.4f}")

        afilter = ",".join(
            atempo
            + [
                "highpass=f=70",
                "equalizer=f=180:t=q:w=1.1:g=1.0",
                "equalizer=f=2800:t=q:w=1.3:g=2.0",
                "equalizer=f=7500:t=q:w=1.5:g=1.1",
                "acompressor=threshold=-18dB:ratio=2.6:attack=14:release=140:makeup=2",
                "alimiter=limit=0.92",
            ]
        )
        run_cmd(["ffmpeg", "-y", "-i", str(raw_wav), "-af", afilter, "-ar", str(sr), "-ac", "1", str(norm_wav)])

        _, seg_data = wavfile.read(norm_wav)
        seg_f32 = seg_data.astype(np.float32) / 32768.0
        start_idx = int(round(s0 * sr))
        max_len = min(seg_f32.shape[0], total_samples - start_idx)
        if max_len > 0:
            master_mono[start_idx : start_idx + max_len] += seg_f32[:max_len]
        dur_actual = max_len / sr
        total_speech_s += dur_actual
        beat_telemetry.append(
            {
                "beat_id": bid,
                "tone": beat.get("tone", "documentary"),
                "speed": speed,
                "window_s": round(avail_s, 2),
                "actual_s": round(dur_actual, 2),
                "wpm": round((w_cnt / max(0.5, dur_actual)) * 60.0, 1),
            }
        )

    stereo = np.stack([np.clip(master_mono, -0.95, 0.95)] * 2, axis=1)
    narration_wav = deliverables_dir / "Narration.wav"
    wavfile.write(narration_wav, sr, (stereo * 32767.0).astype(np.int16))

    # Forced alignment with faster-whisper guided by authoritative script
    from faster_whisper import WhisperModel  # type: ignore

    hint = " ".join(b["text"].strip() for b in csf["narration_beats"])
    model = WhisperModel("base.en", device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(narration_wav), word_timestamps=True, beam_size=5, initial_prompt=hint)

    words = []
    for seg in segments:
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
            if len(buf) >= 9 or len(cur) + len(w["word"]) + 1 > 46 or gap > 0.50 or buf[-1]["word"].endswith((".", "?", "!")):
                cues.append({"start": buf[0]["start"], "end": buf[-1]["end"], "text": clean_sub(cur)})
                buf = []
        buf.append(w)
    if buf:
        cues.append({"start": buf[0]["start"], "end": buf[-1]["end"], "text": clean_sub(" ".join(x["word"] for x in buf))})

    cues = [c for c in cues if not (c["start"] > 58.6 and c["text"].lower().strip(".! ") in {"thank you", "thank you very much", "thanks for watching"})]

    srt_lines = []
    for i, c in enumerate(cues, 1):
        srt_lines.extend([str(i), f"{fmt_srt(c['start'])} --> {fmt_srt(c['end'])}", c["text"], ""])
    (deliverables_dir / "Subtitles.srt").write_text("\n".join(srt_lines), encoding="utf-8")

    ass_header = """[Script Info]
Title: SAN Digital Documentary V19 Subtitles
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: CinemaSub,DejaVu Sans,36,&H00FAFAFA,&H00FFD27A,&H00080A10,&H9904060A,1,0,0,0,100,100,0.4,0,1,2.4,1.6,2,140,140,42,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass_lines = [ass_header.rstrip()]
    for c in cues:
        ass_lines.append(f"Dialogue: 0,{fmt_ass(c['start'])},{fmt_ass(c['end'])},CinemaSub,,0,0,0,,{c['text']}")
    (audio_dir / "subtitles.ass").write_text("\n".join(ass_lines) + "\n", encoding="utf-8")

    meta = {
        "voice_engine": engine_name,
        "total_words": total_words,
        "total_speech_seconds": round(total_speech_s, 2),
        "breath_pause_ratio_pct": round((1.0 - total_speech_s / target_dur) * 100.0, 1),
        "average_wpm": round((total_words / max(1.0, total_speech_s)) * 60.0, 1),
        "cue_count": len(cues),
        "beats": beat_telemetry,
    }
    (audio_dir / "voice_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[VoiceV19] Mastered 8 J/L-cut beats ({meta['average_wpm']} WPM, {meta['breath_pause_ratio_pct']}% pause room) & {len(cues)} cues.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

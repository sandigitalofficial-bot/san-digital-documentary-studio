#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V17.0)
Professional Voice Production Studio (V16.0 Part 22)
- Primary: Kokoro-82M ONNX (Apache 2.0) for natural documentary narration
- Single-voice fallback: Microsoft Neural TTS (edge-tts) if Kokoro download fails
- Independent forced alignment & subtitle generation: faster-whisper (base.en)
- Output: 48 kHz stereo mastered Narration.wav, Subtitles.srt, subtitles.ass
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
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return proc.stdout


def probe_duration(path: Path) -> float:
    out = run_cmd(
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
    )
    return float(out.strip())


def try_init_kokoro(cache_dir: Path):
    """Attempt to initialize Kokoro-82M ONNX (Apache 2.0)."""
    try:
        from kokoro_onnx import Kokoro  # type: ignore

        cache_dir.mkdir(parents=True, exist_ok=True)
        model_path = cache_dir / "kokoro-v1.0.onnx"
        voices_path = cache_dir / "voices-v1.0.bin"
        if not model_path.exists():
            print("[VoiceStudio] Downloading Kokoro-82M ONNX weights (Apache 2.0)...")
            urllib.request.urlretrieve(KOKORO_MODEL_URL, model_path)
        if not voices_path.exists():
            print("[VoiceStudio] Downloading Kokoro voice bank...")
            urllib.request.urlretrieve(KOKORO_VOICES_URL, voices_path)
        return Kokoro(str(model_path), str(voices_path))
    except Exception as exc:
        print(f"[VoiceStudio] Kokoro unavailable ({exc}); using single-voice Edge Neural fallback.")
        return None


async def synthesize_edge_tts(text: str, out_mp3: Path, voice: str = "en-US-AndrewNeural") -> None:
    import edge_tts  # type: ignore

    communicate = edge_tts.Communicate(text=text, voice=voice, rate="-2%", pitch="-1Hz")
    await communicate.save(str(out_mp3))


def format_srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    hrs, rem = divmod(ms, 3600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def format_ass_time(seconds: float) -> str:
    cs = int(round(max(0.0, seconds) * 100))
    hrs, rem = divmod(cs, 3600_00)
    mins, rem = divmod(rem, 60_00)
    secs, cs = divmod(rem, 100)
    return f"{hrs:d}:{mins:02d}:{secs:02d}.{cs:02d}"


def clean_subtitle_text(raw: str) -> str:
    """Fix Whisper subword tokenization spacing and domain proper nouns."""
    txt = re.sub(r"\s+([,.;:!?])", r"\1", raw)
    txt = re.sub(r"(\d)\s+,\s*(\d)", r"\1,\2", txt)
    txt = re.sub(r"\s+-\s*", "-", txt)
    txt = re.sub(r"\bchess and go\b", "chess and Go", txt, flags=re.IGNORECASE)
    txt = re.sub(r"\bintelligent explosion\b", "intelligence explosion", txt, flags=re.IGNORECASE)
    return re.sub(r"\s{2,}", " ", txt).strip()


def generate_subtitles_with_whisper(narration_wav: Path, srt_path: Path, ass_path: Path) -> dict[str, Any]:
    """Run faster-whisper for independent speech verification and frame-accurate subtitles."""
    from faster_whisper import WhisperModel  # type: ignore

    model = WhisperModel("base.en", device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(narration_wav), word_timestamps=True, beam_size=5)

    words: list[dict[str, Any]] = []
    full_transcript_parts: list[str] = []
    for seg in segments:
        full_transcript_parts.append(seg.text.strip())
        if seg.words:
            for w in seg.words:
                words.append(
                    {
                        "word": w.word.strip(),
                        "start": float(w.start),
                        "end": float(w.end),
                    }
                )

    # Group words into clean documentary subtitle cues (max ~9 words or ~46 chars or >0.6s pause)
    cues: list[dict[str, Any]] = []
    buf: list[dict[str, Any]] = []
    for w in words:
        if not w["word"]:
            continue
        if buf:
            gap = w["start"] - buf[-1]["end"]
            cur_text = " ".join(x["word"] for x in buf)
            if (
                len(buf) >= 9
                or len(cur_text) + len(w["word"]) + 1 > 48
                or gap > 0.55
                or buf[-1]["word"].endswith((".", "?", "!"))
            ):
                cues.append(
                    {
                        "start": buf[0]["start"],
                        "end": buf[-1]["end"],
                        "text": clean_subtitle_text(cur_text),
                    }
                )
                buf = []
        buf.append(w)
    if buf:
        cues.append(
            {
                "start": buf[0]["start"],
                "end": buf[-1]["end"],
                "text": clean_subtitle_text(" ".join(x["word"] for x in buf)),
            }
        )

    # Write SRT
    srt_lines: list[str] = []
    for idx, cue in enumerate(cues, start=1):
        srt_lines.append(str(idx))
        srt_lines.append(f"{format_srt_time(cue['start'])} --> {format_srt_time(cue['end'])}")
        srt_lines.append(cue["text"])
        srt_lines.append("")
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

    # Write broadcast-styled ASS (1920x1080 safe title area, crisp sans-serif)
    ass_header = """[Script Info]
Title: SAN Digital Documentary Subtitles
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: DocSub,DejaVu Sans,40,&H00F4F8FF,&H0000E5FF,&H00080D18,&H8804070D,1,0,0,0,100,100,0.5,0,1,2.5,1.5,2,120,120,56,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass_lines = [ass_header.rstrip()]
    for cue in cues:
        clean_txt = cue["text"].replace("\n", " ")
        ass_lines.append(
            f"Dialogue: 0,{format_ass_time(cue['start'])},{format_ass_time(cue['end'])},DocSub,,0,0,0,,{clean_txt}"
        )
    ass_path.parent.mkdir(parents=True, exist_ok=True)
    ass_path.write_text("\n".join(ass_lines) + "\n", encoding="utf-8")

    return {
        "language": info.language,
        "language_probability": round(float(info.language_probability), 4),
        "cue_count": len(cues),
        "word_count": len(words),
        "transcript": " ".join(full_transcript_parts),
    }


def main() -> int:
    if len(sys.argv) < 4:
        print("Usage: voice_studio.py <project.csf.json> <build_dir> <deliverables_dir>")
        return 1

    csf_path = Path(sys.argv[1])
    build_dir = Path(sys.argv[2])
    deliverables_dir = Path(sys.argv[3])

    csf = json.loads(csf_path.read_text(encoding="utf-8"))
    audio_dir = build_dir / "audio"
    seg_dir = audio_dir / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    deliverables_dir.mkdir(parents=True, exist_ok=True)

    target_dur = float(csf["output"]["target_duration_seconds"])
    sr = 48000
    total_samples = int(round(target_dur * sr))
    master_mono = np.zeros(total_samples, dtype=np.float32)

    kokoro = try_init_kokoro(build_dir / "models" / "kokoro")
    voice_engine = "Kokoro-82M ONNX (bm_george, Apache 2.0)" if kokoro is not None else "Edge Neural TTS (en-US-AndrewNeural)"

    scene_timings: list[dict[str, Any]] = []
    cursor_s = 0.0

    for sc in csf["scenes"]:
        sid = sc["scene_id"]
        dur_s = float(sc["duration_seconds"])
        text = sc["narration_text"].strip()
        raw_wav = seg_dir / f"{sid}_raw.wav"
        norm_wav = seg_dir / f"{sid}_48k.wav"

        if kokoro is not None:
            samples, k_sr = kokoro.create(text, voice="bm_george", speed=0.96, lang="en-gb")
            samples = np.asarray(samples, dtype=np.float32)
            # Trim leading/trailing near-silence
            peak = float(np.max(np.abs(samples))) if samples.size else 1.0
            if peak > 0:
                samples = samples / max(peak, 1e-6) * 0.88
            wavfile.write(raw_wav, int(k_sr), (samples * 32767.0).astype(np.int16))
        else:
            raw_mp3 = seg_dir / f"{sid}_raw.mp3"
            asyncio.run(synthesize_edge_tts(text, raw_mp3))
            run_cmd(["ffmpeg", "-y", "-i", str(raw_mp3), "-ar", "48000", "-ac", "1", str(raw_wav)])

        raw_dur = probe_duration(raw_wav)
        # Keep natural breathing room inside each scene window
        pad_in = 0.35 if cursor_s == 0.0 else 0.25
        pad_out = 0.35
        avail_s = max(1.0, dur_s - pad_in - pad_out)

        atempo_filters: list[str] = []
        if raw_dur > avail_s:
            ratio = min(1.18, raw_dur / avail_s)
            atempo_filters.append(f"atempo={ratio:.4f}")

        # Documentary vocal chain: highpass, gentle presence boost, light compression
        # (No aggressive silenceremove so soft initial words are never clipped)
        afilter = ",".join(
            atempo_filters
            + [
                "highpass=f=75",
                "equalizer=f=220:t=q:w=1.2:g=-1.5",
                "equalizer=f=3200:t=q:w=1.4:g=2.2",
                "acompressor=threshold=-18dB:ratio=2.8:attack=12:release=120:makeup=2",
                "alimiter=limit=0.92",
            ]
        )
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(raw_wav),
                "-af",
                afilter,
                "-ar",
                str(sr),
                "-ac",
                "1",
                str(norm_wav),
            ]
        )

        seg_sr, seg_data = wavfile.read(norm_wav)
        assert seg_sr == sr
        seg_f32 = seg_data.astype(np.float32) / 32768.0
        start_idx = int(round((cursor_s + pad_in) * sr))
        max_len = min(seg_f32.shape[0], total_samples - start_idx)
        if max_len > 0:
            master_mono[start_idx : start_idx + max_len] += seg_f32[:max_len]

        scene_timings.append(
            {
                "scene_id": sid,
                "scene_start_s": round(cursor_s, 3),
                "scene_end_s": round(cursor_s + dur_s, 3),
                "narration_start_s": round(cursor_s + pad_in, 3),
                "narration_duration_s": round(max_len / sr, 3),
            }
        )
        cursor_s += dur_s

    # Clip safely and export 48 kHz stereo Narration.wav
    master_mono = np.clip(master_mono, -0.95, 0.95)
    stereo = np.stack([master_mono, master_mono], axis=1)
    narration_wav = deliverables_dir / "Narration.wav"
    wavfile.write(narration_wav, sr, (stereo * 32767.0).astype(np.int16))

    # Independent Whisper forced alignment + SRT/ASS generation
    whisper_info = generate_subtitles_with_whisper(
        narration_wav,
        deliverables_dir / "Subtitles.srt",
        audio_dir / "subtitles.ass",
    )

    meta = {
        "voice_engine": voice_engine,
        "sample_rate_hz": sr,
        "channels": 2,
        "duration_s": target_dur,
        "scene_timings": scene_timings,
        "whisper_verification": whisper_info,
    }
    (audio_dir / "voice_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(
        f"[VoiceStudio] Mastered Narration.wav ({voice_engine}) & "
        f"{whisper_info['cue_count']} synchronized subtitle cues."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

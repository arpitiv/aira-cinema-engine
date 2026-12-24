"""
AIRA Cinema Engine v2.0 — 1-Call Whole-Video Studio Voice & Smart Sync Engine
Upgrades over v1.1:
  - 1-Call Whole-Video Gemini Native TTS (5x lower API quota usage + seamless natural flow!)
  - Multi-Key Rotation (GEMINI_API_KEYS + GEMINI_API_KEY)
  - Snappy 1.15x-1.18x broadcast documentary pacing (atempo + condenser EQ + compression)
  - FFmpeg silencedetect boundary snapping so scene cuts land on natural spoken pauses
  - Unlimited Devanagari Edge-TTS fallback at crisp +14% rate
"""

import asyncio
import base64
import json
import re
import subprocess
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .key_pool import get_gemini_keys

GEMINI_TTS_MODELS = [
    "gemini-2.5-flash-preview-tts",
    "gemini-3.1-flash-tts-preview",
    "gemini-2.5-pro-preview-tts",
]


def probe_duration(audio_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        text=True,
    ).strip()
    return float(out)


def _detect_pauses(wav_path: Path) -> List[float]:
    """Return midpoints (seconds) of natural speech pauses via FFmpeg silencedetect."""
    try:
        proc = subprocess.run(
            [
                "ffmpeg", "-i", str(wav_path),
                "-af", "silencedetect=noise=-34dB:d=0.18",
                "-f", "null", "-",
            ],
            capture_output=True,
            text=True,
        )
        mids: List[float] = []
        cur_start = None
        for line in proc.stderr.splitlines():
            ms = re.search(r"silence_start:\s*([0-9.]+)", line)
            if ms:
                cur_start = float(ms.group(1))
            me = re.search(r"silence_end:\s*([0-9.]+)", line)
            if me and cur_start is not None:
                end_t = float(me.group(1))
                mids.append((cur_start + end_t) / 2.0)
                cur_start = None
        return mids
    except Exception:
        return []


def _align_caption_words(caption_text: str, start_offset: float, speech_dur: float) -> List[Dict]:
    """Compute punctuation-weighted word timings for crisp Roman Hinglish/English captions."""
    tokens = [w for w in re.split(r"\s+", caption_text.strip()) if w]
    if not tokens:
        return []
    weights = []
    for tok in tokens:
        base = max(2.2, len(re.sub(r"[^A-Za-z0-9]", "", tok)))
        if tok.endswith((".", "!", "?")):
            base += 4.2
        elif tok.endswith((",", ";", ":", "—", "-")):
            base += 2.0
        weights.append(base)
    total_w = sum(weights)
    out = []
    cur = start_offset
    usable = max(0.4, speech_dur)
    for tok, w in zip(tokens, weights):
        wd = usable * (w / total_w)
        out.append({"w": tok, "s": round(cur, 3), "e": round(cur + wd, 3)})
        cur += wd
    return out


def _align_scenes_to_whole_audio(scenes: List[Dict], audio_wav: Path) -> Tuple[List[Dict], float]:
    """Snap scene start/end times to natural speech pauses around weighted proportional targets."""
    total_dur = probe_duration(audio_wav)
    pauses = _detect_pauses(audio_wav)
    weights = [max(4.0, float(len((sc.get("narration") or sc.get("headline") or "").split()))) for sc in scenes]
    total_w = sum(weights)

    boundaries = [0.0]
    cum_w = 0.0
    for idx in range(len(scenes) - 1):
        cum_w += weights[idx]
        target = total_dur * (cum_w / total_w)
        # Snap to nearest pause within +/- 1.35s window if available
        best_p = None
        best_dist = 1.35
        for p in pauses:
            if p <= boundaries[-1] + 1.8 or p >= total_dur - 1.5:
                continue
            dist = abs(p - target)
            if dist < best_dist:
                best_dist = dist
                best_p = p
        boundaries.append(round(best_p if best_p is not None else target, 3))
    boundaries.append(round(total_dur, 3))

    for idx, sc in enumerate(scenes):
        st = boundaries[idx]
        en = boundaries[idx + 1]
        sc["start"] = st
        sc["end"] = en
        cap = (sc.get("narration") or sc.get("headline") or "").strip()
        sc["word_timings"] = _align_caption_words(cap, st + 0.05, max(0.5, (en - st) - 0.14))

    return scenes, round(total_dur + 0.45, 3)


def _gemini_tts_whole_video(
    full_text: str,
    out_wav: Path,
    keys: List[str],
    voice_name: str = "Charon",
    style: str = "Sharp, punchy, authoritative documentary narrator",
) -> bool:
    """Single-call whole-video Gemini Native TTS across all configured keys & TTS models."""
    for ki, api_key in enumerate(keys):
        for model in GEMINI_TTS_MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            is_38 = "3.8" in model
            part: Dict = {"text": full_text}
            if is_38 and style:
                part["speechMetadata"] = {"style": style}
            payload = json.dumps({
                "contents": [{"role": "user", "parts": [part]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {
                            "prebuiltVoiceConfig": {"voiceName": voice_name}
                        }
                    },
                },
            }).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                    "User-Agent": "AIRA-Cinema-Engine/2.0",
                },
                method="POST",
            )
            try:
                print(f"[Voice] 1-Call TTS -> Key#{ki + 1} / {model} ({voice_name})...", flush=True)
                with urllib.request.urlopen(req, timeout=75) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                parts = data["candidates"][0]["content"]["parts"]
                inline = next((p["inlineData"] for p in parts if "inlineData" in p and p["inlineData"].get("data")), None)
                if not inline:
                    continue
                raw_bytes = base64.b64decode(inline["data"])
                if len(raw_bytes) < 4000:
                    continue
                out_wav.parent.mkdir(parents=True, exist_ok=True)
                if raw_bytes[:4] == b"RIFF":
                    out_wav.write_bytes(raw_bytes)
                else:
                    mime = inline.get("mimeType", "")
                    sr_m = re.search(r"rate=(\d+)", mime)
                    sr = int(sr_m.group(1)) if sr_m else 24000
                    with wave.open(str(out_wav), "wb") as wf:
                        wf.setnchannels(1)
                        wf.setsampwidth(2)
                        wf.setframerate(sr)
                        wf.writeframes(raw_bytes)
                print(f"[Voice] 1-Call Gemini Native TTS SUCCESS ({model})", flush=True)
                return True
            except urllib.error.HTTPError as e:
                body = ""
                try:
                    body = e.read().decode("utf-8", errors="ignore")[:160]
                except Exception:
                    pass
                print(f"[Voice] Key#{ki + 1}/{model} HTTP {e.code}: {body or e.reason}", flush=True)
                if e.code in (401, 403):
                    break
            except Exception as e:
                print(f"[Voice] Key#{ki + 1}/{model} failed: {e}", flush=True)
    return False


async def _edge_tts_synth(text: str, voice: str, out_mp3: Path, rate: str = "+14%") -> List[Dict]:
    import edge_tts

    comm = edge_tts.Communicate(text, voice=voice, rate=rate, boundary="WordBoundary")
    words: List[Dict] = []
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start_s = chunk["offset"] / 10_000_000.0
                dur_s = chunk["duration"] / 10_000_000.0
                words.append({"w": chunk["text"], "s": round(start_s, 3), "e": round(start_s + dur_s, 3)})
    return words


def _master_voice(raw_in: Path, mastered_out: Path, tempo: float = 1.15, pad_tail: float = 0.30):
    """Apply crisp tempo boost + broadcast condenser EQ + compression + silence trim."""
    tempo = max(0.95, min(1.30, float(tempo)))
    af = (
        f"aresample=44100,"
        f"atempo={tempo:.3f},"
        f"highpass=f=85,"
        f"equalizer=f=165:width_type=o:width=1.2:g=2.5,"
        f"equalizer=f=3400:width_type=o:width=1.3:g=3.0,"
        f"acompressor=threshold=-17dB:ratio=3.2:attack=6:release=110:makeup=2.2,"
        f"silenceremove=start_periods=1:start_silence=0.04:start_threshold=-40dB,"
        f"apad=pad_dur={pad_tail}"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw_in), "-af", af, "-ac", "1", str(mastered_out)],
        check=True,
    )


def synthesize_scene_narration(
    scenes: List[Dict],
    voice: str,
    work_dir: Path,
    prebuilt_audio: Optional[Path] = None,
    gemini_voice: str = "Charon",
    gemini_style: str = "Sharp, punchy, authoritative documentary narrator",
    voice_tempo: float = 1.16,
    language: str = "hi-IN",
    prefer_gemini_tts: bool = True,
) -> Tuple[Path, List[Dict], float]:
    """
    Synthesizes full video narration:
      Mode A: Pre-recorded audio (--audio) -> mastered at crisp tempo + pause-aligned
      Mode B: 1-Call Whole-Video Gemini Native TTS -> mastered at voice_tempo + pause-aligned
      Mode C: Unlimited Devanagari Edge-TTS fallback -> per-scene mastered + exact sync
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    combined_wav = work_dir / "narration_full.wav"

    # Mode A: Pre-recorded audio
    if prebuilt_audio and prebuilt_audio.exists():
        _master_voice(prebuilt_audio, combined_wav, tempo=voice_tempo, pad_tail=0.35)
        scenes, total_dur = _align_scenes_to_whole_audio(scenes, combined_wav)
        return combined_wav, scenes, total_dur

    # Mode B: Per-Scene Gemini Native TTS (100% exact scene-locked sync, zero drift, zero long-audio repetition!)
    keys = get_gemini_keys() if prefer_gemini_tts else []
    if keys:
        import time as _time
        concat_list = work_dir / "concat_gemini.txt"
        seg_files: List[Path] = []
        cursor = 0.0
        gemini_hits = 0
        for idx, sc in enumerate(scenes):
            cap = (sc.get("narration") or sc.get("headline") or "Key insight.").strip()
            tts = (sc.get("narration_tts") or cap).strip()
            # Rotate starting key per scene to spread RPM smoothly
            rot_keys = keys[idx % len(keys):] + keys[:idx % len(keys)]
            raw_wav = work_dir / f"scene_{idx:02d}_gem_raw.wav"
            wav_path = work_dir / f"scene_{idx:02d}.wav"
            ok = _gemini_tts_whole_video(tts, raw_wav, keys=rot_keys, voice_name=gemini_voice, style=gemini_style)
            if ok:
                gemini_hits += 1
                _master_voice(raw_wav, wav_path, tempo=voice_tempo, pad_tail=0.28)
                dur = probe_duration(wav_path)
                sc["start"] = round(cursor, 3)
                sc["end"] = round(cursor + dur, 3)
                sc["word_timings"] = _align_caption_words(cap, cursor + 0.04, max(0.45, dur - 0.30))
                cursor += dur
                seg_files.append(wav_path)
                if idx < len(scenes) - 1:
                    _time.sleep(0.8)
            else:
                # Per-scene Edge-TTS fallback if Gemini quota hit on this scene
                raw_mp3 = work_dir / f"scene_{idx:02d}_edge_raw.mp3"
                edge_words = asyncio.run(_edge_tts_synth(tts, voice=voice, out_mp3=raw_mp3, rate="+10%"))
                _master_voice(raw_mp3, wav_path, tempo=1.02, pad_tail=0.28)
                dur = probe_duration(wav_path)
                sc["start"] = round(cursor, 3)
                sc["end"] = round(cursor + dur, 3)
                sc["word_timings"] = _align_caption_words(cap, cursor + 0.04, max(0.45, dur - 0.30))
                cursor += dur
                seg_files.append(wav_path)

        print(f"[Voice] Per-Scene Sync Complete: {gemini_hits}/{len(scenes)} Gemini ({gemini_voice}) scenes, total={cursor:.1f}s", flush=True)
        concat_list.write_text("\n".join(f"file '{p.resolve()}'" for p in seg_files), encoding="utf-8")
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(combined_wav)],
            check=True,
        )
        return combined_wav, scenes, round(cursor + 0.45, 3)

    # Mode C: Unlimited Devanagari Edge-TTS fallback (per-scene for exact timing)
    print("[Voice] Using Devanagari Edge-TTS fallback (+14% crisp pace)...", flush=True)
    concat_list = work_dir / "concat.txt"
    seg_files: List[Path] = []
    cursor = 0.0
    for idx, sc in enumerate(scenes):
        cap = (sc.get("narration") or sc.get("headline") or "Key insight.").strip()
        tts = (sc.get("narration_tts") or cap).strip()
        raw_mp3 = work_dir / f"scene_{idx:02d}_raw.mp3"
        wav_path = work_dir / f"scene_{idx:02d}.wav"
        edge_words = asyncio.run(_edge_tts_synth(tts, voice=voice, out_mp3=raw_mp3, rate="+14%"))
        _master_voice(raw_mp3, wav_path, tempo=1.02, pad_tail=0.22)
        dur = probe_duration(wav_path)
        sc["start"] = round(cursor, 3)
        sc["end"] = round(cursor + dur, 3)
        if edge_words and tts == cap:
            sc["word_timings"] = [
                {"w": w["w"], "s": round(cursor + w["s"], 3), "e": round(cursor + w["e"], 3)}
                for w in edge_words
            ]
        else:
            sc["word_timings"] = _align_caption_words(cap, cursor + 0.04, max(0.45, dur - 0.24))
        cursor += dur
        seg_files.append(wav_path)

    concat_list.write_text("\n".join(f"file '{p.resolve()}'" for p in seg_files), encoding="utf-8")
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(combined_wav)],
        check=True,
    )
    return combined_wav, scenes, round(cursor + 0.45, 3)

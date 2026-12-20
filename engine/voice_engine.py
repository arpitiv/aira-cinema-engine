"""
AIRA Cinema Engine v1.0 — Multi-Backend Voice & Millisecond Word-Sync Engine
Generates clean narration via Edge-TTS (₹0, unlimited) with exact WordBoundary
timestamps, or uses a provided pre-recorded WAV/MP3 audio file seamlessly.
"""

import asyncio
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple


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


async def _edge_tts_synth(text: str, voice: str, out_mp3: Path, rate: str = "+4%") -> List[Dict]:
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


def synthesize_scene_narration(
    scenes: List[Dict],
    voice: str,
    work_dir: Path,
    prebuilt_audio: Optional[Path] = None,
) -> Tuple[Path, List[Dict], float]:
    """
    Synthesizes per-scene voiceover (or aligns to prebuilt_audio), returning:
      (combined_audio_path, updated_scenes_with_exact_start_end_and_captions, total_duration)
    """
    work_dir.mkdir(parents=True, exist_ok=True)

    # Mode A: User supplied a pre-recorded WAV/MP3 (e.g. studio mic or IndicF5/Chatterbox output)
    if prebuilt_audio and prebuilt_audio.exists():
        total_dur = probe_duration(prebuilt_audio) + 0.6
        total_words = sum(max(1, len((sc.get("narration") or "").split())) for sc in scenes)
        cursor = 0.0
        for idx, sc in enumerate(scenes):
            wc = max(1, len((sc.get("narration") or "").split()))
            dur = (total_dur * (wc / total_words)) if idx < len(scenes) - 1 else max(2.0, total_dur - cursor)
            sc["start"] = round(cursor, 3)
            sc["end"] = round(cursor + dur, 3)
            cursor += dur
        return prebuilt_audio, scenes, round(total_dur, 3)

    # Mode B: Per-scene Edge-TTS synthesis -> exact scene timing + millisecond word sync!
    concat_list = work_dir / "concat.txt"
    combined_wav = work_dir / "narration_full.wav"
    seg_files: List[Path] = []
    cursor = 0.0

    for idx, sc in enumerate(scenes):
        nar = (sc.get("narration") or "").strip()
        if not nar:
            nar = sc.get("headline") or "Key insight."
        mp3_path = work_dir / f"scene_{idx:02d}.mp3"
        wav_path = work_dir / f"scene_{idx:02d}.wav"
        words = asyncio.run(_edge_tts_synth(nar, voice=voice, out_mp3=mp3_path))
        # Normalize each segment to 44.1kHz mono WAV with crisp 0.28s breathing pause
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error", "-i", str(mp3_path),
                "-af", "aresample=44100,apad=pad_dur=0.28",
                "-ac", "1", str(wav_path),
            ],
            check=True,
        )
        dur = probe_duration(wav_path)
        sc["start"] = round(cursor, 3)
        sc["end"] = round(cursor + dur, 3)
        if words:
            sc["word_timings"] = [
                {"w": w["w"], "s": round(cursor + w["s"], 3), "e": round(cursor + w["e"], 3)}
                for w in words
            ]
        cursor += dur
        seg_files.append(wav_path)

    concat_list.write_text("\n".join(f"file '{p.resolve()}'" for p in seg_files), encoding="utf-8")
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(combined_wav)],
        check=True,
    )
    return combined_wav, scenes, round(cursor + 0.5, 3)

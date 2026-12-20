"""
AIRA Cinema Engine v2.0 — Real Studio BGM + Foley SFX Soundscape Engine
Mixes real studio MP3 background tracks (assets/bgm/<preset>.mp3) with real studio
WAV sound effects (assets/sfx/boom.wav, whoosh.wav, riser.wav, stamp.wav, ding.wav,
pop.wav, heartbeat.wav, glitch.wav, chime.wav) at exact scene & reveal timestamps.
"""

from pathlib import Path
from typing import List, Optional, Tuple
import subprocess
import wave
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
SFX_DIR = ROOT_DIR / "assets" / "sfx"


def _decode_audio_mono(path: Path, sr: int = 44100, loop_to: Optional[float] = None, lowpass_hz: Optional[int] = None) -> Optional[np.ndarray]:
    if not path or not path.exists():
        return None
    try:
        cmd = ["ffmpeg", "-y", "-v", "error"]
        if loop_to is not None:
            cmd += ["-stream_loop", "-1"]
        cmd += ["-i", str(path)]
        if loop_to is not None:
            cmd += ["-t", f"{loop_to:.3f}"]
        af_parts = [f"aresample={sr}"]
        if lowpass_hz:
            af_parts.append(f"lowpass=f={lowpass_hz}")
        if loop_to is not None:
            fade_out_st = max(0.4, loop_to - 1.4)
            af_parts.append(f"afade=t=in:st=0:d=0.9,afade=t=out:st={fade_out_st:.3f}:d=1.3")
        cmd += ["-af", ",".join(af_parts), "-ac", "1", "-f", "s16le", "pipe:1"]
        raw = subprocess.check_output(cmd)
        if not raw:
            return None
        return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32767.0
    except Exception:
        return None


def _load_sfx(name: str, sr: int = 44100) -> Optional[np.ndarray]:
    p = SFX_DIR / f"{name}.wav"
    if not p.exists():
        return None
    return _decode_audio_mono(p, sr=sr)


def build_soundscape(
    out_wav: Path,
    duration: float,
    chord_freqs: List[float],
    cut_times: List[float],
    sfx_events: List[Tuple[float, str, float]],
    bgm_path: Optional[Path] = None,
    sr: int = 44100,
) -> Path:
    """
    Build the full BGM + SFX bed (ducking under voice is applied in compositor.py).
    sfx_events: list of (timestamp_s, sfx_name, gain)
    """
    n = max(sr, int(duration * sr))
    mix = np.zeros(n, dtype=np.float32)
    sfx_cache: dict = {}

    def add_seg(start_s: float, seg: Optional[np.ndarray], gain: float = 1.0):
        if seg is None or len(seg) == 0:
            return
        i0 = int(max(0.0, start_s) * sr)
        i1 = min(n, i0 + len(seg))
        if i0 < n and i1 > i0:
            mix[i0:i1] += (seg[: i1 - i0] * gain).astype(np.float32)

    def get_sfx(name: str) -> Optional[np.ndarray]:
        if name not in sfx_cache:
            sfx_cache[name] = _load_sfx(name, sr=sr)
        return sfx_cache[name]

    # 1. Real Studio MP3 BGM Track (warmly low-passed slightly so narration cuts through cleanly)
    bgm_pcm = _decode_audio_mono(bgm_path, sr=sr, loop_to=duration, lowpass_hz=6800) if bgm_path else None
    if bgm_pcm is not None and len(bgm_pcm) > sr:
        # Normalize BGM RMS gently to ~0.16 so it feels lush & cinematic before sidechain ducking
        rms = float(np.sqrt(np.mean(bgm_pcm ** 2)) + 1e-6)
        gain = min(0.65, 0.165 / rms)
        add_seg(0.0, bgm_pcm, gain=gain)
    else:
        # Clean dark ambient pad fallback if no BGM MP3 exists
        t = np.linspace(0, duration, n, endpoint=False)
        pad = np.zeros(n, dtype=np.float32)
        for idx, f in enumerate(chord_freqs):
            lfo = 0.7 + 0.3 * np.sin(2 * np.pi * (0.12 + idx * 0.04) * t)
            pad += (0.045 / (idx * 0.5 + 1.0)) * lfo * np.sin(2 * np.pi * f * t)
        add_seg(0.0, pad, gain=1.0)

    # 2. Transition Risers + Whip-Pan Whooshes on every scene cut
    whoosh_s = get_sfx("whoosh")
    riser_s = get_sfx("riser")
    for wt in cut_times:
        if riser_s is not None:
            r_len = len(riser_s) / float(sr)
            add_seg(max(0.0, wt - min(0.75, r_len * 0.7)), riser_s[: int(sr * 0.75)], gain=0.28)
        if whoosh_s is not None:
            add_seg(max(0.0, wt - 0.18), whoosh_s, gain=0.42)

    # 3. Director & Scene-Specific Studio SFX Events (boom, stamp, ding, pop, heartbeat, glitch, chime)
    for ts, sfx_name, gain in sfx_events:
        seg = get_sfx(sfx_name)
        if seg is not None:
            add_seg(ts, seg, gain=gain)

    # Smooth analog-style soft limiter
    mix = np.tanh(mix * 1.08) * 0.92
    pcm = (mix * 32767.0).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav

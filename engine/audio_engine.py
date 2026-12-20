"""
AIRA Cinema Engine v1.0 — Pro Documentary & Thriller Soundscape Engine
Synthesizes zero-copyright studio audio beds + exact-millisecond Foley SFX:
- Theme-matched dark ambient chord pad + rhythmic cinema sub-pulse
- Sub-bass drops (hook + crash impact)
- Filtered-noise whip-pan whooshes at every scene cut
- Crisp mechanical ticks on data/stat reveals
- Warm harmonic chime on closing rule/protocol reveal
"""

from pathlib import Path
import wave
import numpy as np


def build_soundscape(
    out_wav: Path,
    duration: float,
    chord_freqs: list,
    pulse_hz: float,
    cut_times: list,
    impact_times: list,
    tick_times: list,
    chime_time: float,
    sr: int = 44100,
) -> Path:
    n = max(sr, int(duration * sr))
    t = np.linspace(0, duration, n, endpoint=False)
    mix = np.zeros(n, dtype=np.float32)

    # 1. Dark atmospheric chord pad + rhythmic sub-pulse
    pad = np.zeros(n, dtype=np.float32)
    pulse = 0.62 + 0.38 * (0.5 + 0.5 * np.sin(2 * np.pi * pulse_hz * t)) ** 2
    for idx, f in enumerate(chord_freqs):
        lfo = 0.72 + 0.28 * np.sin(2 * np.pi * (0.11 + idx * 0.035) * t)
        amp = 0.025 / (idx * 0.45 + 1.0)
        pad += amp * lfo * (pulse if idx < 2 else 1.0) * np.sin(2 * np.pi * f * t)
    fade = min(int(sr * 1.4), n // 4)
    pad[:fade] *= np.linspace(0, 1, fade)
    pad[-fade:] *= np.linspace(1, 0, fade)
    mix += pad

    def add_seg(start_s: float, seg: np.ndarray):
        i0 = int(max(0.0, start_s) * sr)
        i1 = min(n, i0 + len(seg))
        if i0 < n and i1 > i0:
            mix[i0:i1] += seg[: i1 - i0]

    # 2. Sub-bass booms (hook + crash/impact beats)
    for drop_t, amp in impact_times:
        dn = int(sr * 1.2)
        dt = np.linspace(0, 1.2, dn, endpoint=False)
        f_sw = 125.0 * np.exp(-dt * 3.1) + 34.0
        ph = 2 * np.pi * np.cumsum(f_sw) / sr
        env = np.exp(-dt * 2.8) * np.minimum(1.0, dt * 70.0)
        add_seg(drop_t, (amp * env * np.sin(ph)).astype(np.float32))

    # 3. Whip-pan whooshes at exact scene transitions
    rng = np.random.default_rng(77)
    for wt in cut_times:
        wn = int(sr * 0.48)
        wa = np.linspace(0, 0.48, wn, endpoint=False)
        noise = rng.standard_normal(wn)
        smooth = np.convolve(noise, np.ones(15) / 15.0, mode="same")
        env = np.sin(np.pi * wa / 0.48) ** 2
        add_seg(max(0.0, wt - 0.24), (0.17 * env * smooth).astype(np.float32))

    # 4. Mechanical ticks for stat/math reveals
    for tt in tick_times:
        tn = int(sr * 0.055)
        ta = np.linspace(0, 0.055, tn, endpoint=False)
        tick = 0.085 * np.exp(-ta * 95.0) * np.sin(2 * np.pi * 1450.0 * ta)
        add_seg(tt, tick.astype(np.float32))

    # 5. Harmonic glass chime on closer
    if chime_time and chime_time < duration:
        cn = int(sr * 2.1)
        ct = np.linspace(0, 2.1, cn, endpoint=False)
        chime = (
            0.10 * np.exp(-ct * 1.9) * np.sin(2 * np.pi * 523.25 * ct)
            + 0.065 * np.exp(-ct * 2.3) * np.sin(2 * np.pi * 783.99 * ct)
            + 0.045 * np.exp(-ct * 2.9) * np.sin(2 * np.pi * 1046.50 * ct)
        )
        add_seg(chime_time, chime.astype(np.float32))

    mix = np.clip(mix, -0.95, 0.95)
    pcm = (mix * 32767.0).astype(np.int16)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav

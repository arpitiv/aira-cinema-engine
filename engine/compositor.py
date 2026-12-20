"""
AIRA Cinema Engine v1.0 — Deterministic Chromium CDP + FFmpeg Video Compositor
Reads any storyboard.json -> injects theme preset + parallax backdrops ->
renders exact 24fps 720x1280 frames via Headless Chromium -> mixes broadcast-EQ
narration + Foley SFX -> outputs faststart H.264 MP4.
"""

import asyncio
import base64
import json
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Dict, Optional
import websockets

from .asset_engine import resolve_backdrop
from .audio_engine import build_soundscape
from .presets import get_preset
from .voice_engine import synthesize_scene_narration

ROOT_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_HTML = ROOT_DIR / "templates" / "universal_cinema.html"


def _find_chromium() -> str:
    for name in ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable"]:
        p = shutil.which(name)
        if p:
            return p
    raise RuntimeError("Chromium/Chrome binary not found in PATH")


async def _cdp_render_frames(html_file: Path, total_frames: int, fps: int, ff_stdin, port: int = 9241):
    chrome_bin = _find_chromium()
    chrome = subprocess.Popen(
        [
            chrome_bin,
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu-sandbox",
            "--disable-dev-shm-usage",
            "--allow-file-access-from-files",
            "--hide-scrollbars",
            f"--remote-debugging-port={port}",
            "--window-size=720,1280",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    ws_url = None
    try:
        for _ in range(45):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=1) as resp:
                    for tab in json.loads(resp.read().decode()):
                        if tab.get("type") == "page" and tab.get("webSocketDebuggerUrl"):
                            ws_url = tab["webSocketDebuggerUrl"]
                            break
                if ws_url:
                    break
            except Exception:
                await asyncio.sleep(0.25)

        if not ws_url:
            raise RuntimeError("Chromium CDP failed to initialize")

        msg_id = 0
        async with websockets.connect(ws_url, max_size=25 * 1024 * 1024) as ws:
            async def cdp(method: str, params: Optional[dict] = None):
                nonlocal msg_id
                msg_id += 1
                cid = msg_id
                await ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
                while True:
                    data = json.loads(await ws.recv())
                    if data.get("id") == cid:
                        if "error" in data:
                            raise RuntimeError(f"CDP {method} error: {data['error']}")
                        return data.get("result", {})

            await cdp("Page.enable")
            await cdp("Emulation.setDeviceMetricsOverride", {
                "width": 720, "height": 1280, "deviceScaleFactor": 1, "mobile": False
            })
            await cdp("Page.navigate", {"url": f"file://{html_file.resolve()}"})
            await asyncio.sleep(1.0)

            t0 = time.time()
            for f in range(total_frames):
                t = f / fps
                await cdp("Runtime.evaluate", {"expression": f"window.renderAt({t:.4f});"})
                shot = await cdp("Page.captureScreenshot", {"format": "jpeg", "quality": 90})
                ff_stdin.write(base64.b64decode(shot["data"]))
                if (f + 1) % 240 == 0:
                    print(f"[Compositor] {f+1}/{total_frames} frames ({time.time()-t0:.1f}s)", flush=True)
    finally:
        chrome.terminate()
        try:
            chrome.wait(timeout=5)
        except Exception:
            chrome.kill()


def render_storyboard(
    storyboard: Dict,
    out_mp4: Path,
    work_dir: Optional[Path] = None,
    prebuilt_audio: Optional[Path] = None,
    fps: int = 24,
) -> Path:
    preset = get_preset(storyboard.get("preset", "finance_noir"))
    lang = (storyboard.get("language") or "hi-IN").strip()
    voice = preset["voice_en"] if lang.lower().startswith("en") else preset["voice_hi"]

    wdir = work_dir or (out_mp4.parent / f".work_{out_mp4.stem}")
    wdir.mkdir(parents=True, exist_ok=True)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    scenes = storyboard.get("scenes") or []
    if not scenes:
        raise ValueError("Storyboard has no scenes")

    # 1. Resolve backdrop URIs
    for idx, sc in enumerate(scenes):
        sc["_backdrop_uri"] = resolve_backdrop(sc.get("backdrop", ""), preset["default_backdrops"], idx)

    # 2. Synthesize narration + exact WordBoundary timestamps
    vo_path, scenes, total_dur = synthesize_scene_narration(
        scenes=scenes, voice=voice, work_dir=wdir / "audio", prebuilt_audio=prebuilt_audio
    )

    # 3. Synthesize theme-matched Foley SFX + dark documentary soundscape
    cut_times = [sc["start"] for sc in scenes[1:]]
    impact_times = [(0.05, 0.28)]
    tick_times = []
    chime_time = 0.0
    for sc in scenes:
        dur = sc["end"] - sc["start"]
        if sc.get("type") == "chart_crash":
            impact_times.append((sc["start"] + dur * 0.48, 0.34))
        elif sc.get("type") == "math_terminal":
            for ri in range(len(sc.get("rows") or [])):
                tick_times.append(sc["start"] + dur * (0.14 + ri * 0.18))
        elif sc.get("type") == "golden_rule":
            chime_time = sc["start"] + dur * 0.44

    sfx_wav = build_soundscape(
        out_wav=wdir / "sfx_bed.wav",
        duration=total_dur,
        chord_freqs=preset["chord_freqs"],
        pulse_hz=preset["pulse_hz"],
        cut_times=cut_times,
        impact_times=impact_times,
        tick_times=tick_times,
        chime_time=chime_time,
    )

    # 4. Inject payload into universal_cinema.html
    payload = dict(storyboard)
    payload["_preset"] = preset
    payload["_total_duration"] = total_dur
    payload["scenes"] = scenes

    compiled_html = wdir / "compiled_scene.html"
    tpl = TEMPLATE_HTML.read_text(encoding="utf-8")
    compiled_html.write_text(tpl.replace("__STORYBOARD_PAYLOAD__", json.dumps(payload, ensure_ascii=False)), encoding="utf-8")

    # 5. Render deterministic frames -> FFmpeg H.264 + Broadcast EQ audio
    total_frames = max(fps, int(round(total_dur * fps)))
    ff = subprocess.Popen(
        [
            "ffmpeg", "-y",
            "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(fps), "-i", "pipe:0",
            "-i", str(vo_path),
            "-i", str(sfx_wav),
            "-filter_complex",
            f"[1:a]aresample=44100,highpass=f=75,acompressor=threshold=-16dB:ratio=3:attack=5:release=60,volume=1.26,apad=whole_dur={total_dur:.2f}[vo];"
            "[2:a]aresample=44100,volume=0.86[sfx];"
            "[vo][sfx]amix=inputs=2:duration=first:dropout_transition=2[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
            str(out_mp4),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    asyncio.run(_cdp_render_frames(compiled_html, total_frames, fps, ff.stdin))
    ff.stdin.close()
    rc = ff.wait()
    err = ff.stderr.read().decode(errors="ignore")
    if rc != 0:
        raise RuntimeError(f"FFmpeg failed: {err[-600:]}")

    # Save finalized storyboard + written analysis alongside MP4
    (out_mp4.with_suffix(".json")).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return out_mp4

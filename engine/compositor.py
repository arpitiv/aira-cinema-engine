"""
AIRA Cinema Engine v2.2 — Multi-World Chromium CDP + FFmpeg Cinema Compositor
Supports:
  - 5 visual worlds + 13 scene types (including Cinetic-native word_jump, word_morph, tri_strip)
  - Moving MP4 AI Video B-Roll loops from HuggingFace Media Vault (deterministic 24fps frame extraction)
  - Original ACE-Step BGM from HuggingFace Media Vault (or 6 bundled studio MP3s)
  - Calibrated 1.04x-1.07x Gemini Native TTS + sidechain auto-ducking + -14 LUFS broadcast loudnorm
  - Automated post-export Pace & Integrity Audit
"""

import asyncio
import base64
import json
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
import websockets

from .asset_engine import resolve_scene_media, resolve_vault_bgm
from .audio_engine import build_soundscape
from .director import sanitize_storyboard
from .pace_audit import audit_render, format_audit_summary
from .presets import get_preset
from .voice_engine import synthesize_scene_narration

ROOT_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_HTML = ROOT_DIR / "templates" / "universal_cinema.html"
BGM_DIR = ROOT_DIR / "assets" / "bgm"



def _notify_telegram_render(title: str, preset_id: str, out_mp4: Path, duration: float, scene_count: int, fps: int = 24) -> None:
    """Send optional Telegram render progress alert if TELEGRAM_BOT_TOKEN & TELEGRAM_CHAT_ID are set."""
    import os
    tok = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not tok or not chat:
        return
    try:
        mb = out_mp4.stat().st_size / (1024 * 1024)
        msg = (
            f"🎬 *AIRA Cinema Core — Render Ready*\n"
            f"• Title: {title}\n"
            f"• Preset: `{preset_id}` ({scene_count} scenes)\n"
            f"• Specs: {duration:.1f}s | {mb:.2f} MB | {fps}fps"
        )
        payload = json.dumps({"chat_id": chat, "text": msg, "parse_mode": "Markdown"}).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=10).read()
    except Exception as e:
        print(f"[Telegram] Notification skipped ({e})", flush=True)


def _find_chromium() -> str:
    for name in ["chromium", "chromium-browser", "google-chrome", "google-chrome-stable"]:
        p = shutil.which(name)
        if p:
            return p
    raise RuntimeError("Chromium/Chrome binary not found in PATH")


def _find_preset_bgm(preset_id: str, custom_bgm: Optional[Path]) -> Optional[Path]:
    if custom_bgm and custom_bgm.exists():
        return custom_bgm
    vault_bgm = resolve_vault_bgm(preset_id)
    if vault_bgm and vault_bgm.exists():
        return vault_bgm
    if BGM_DIR.exists():
        for ext in (".mp3", ".wav", ".m4a"):
            cand = BGM_DIR / f"{preset_id}{ext}"
            if cand.exists():
                return cand
        any_mp3 = sorted(BGM_DIR.glob("*.mp3"))
        if any_mp3:
            return any_mp3[0]
    return None


def _extract_broll_frames(mp4_path: Path, out_dir: Path, fps: int = 30, max_sec: float = 6.0) -> List[str]:
    """Extract deterministic 720x1280 JPEG frames from a HuggingFace Vault MP4 B-roll loop."""
    out_dir.mkdir(parents=True, exist_ok=True)
    pattern = out_dir / "f_%04d.jpg"
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(mp4_path),
                "-t", f"{max_sec:.1f}",
                "-vf", f"fps={fps},scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280",
                "-q:v", "4",
                str(pattern),
            ],
            check=True,
            capture_output=True,
        )
        frames = sorted(out_dir.glob("f_*.jpg"))
        return [f"file://{f.resolve()}" for f in frames]
    except Exception as e:
        print(f"[Compositor] B-roll frame extract skipped ({e})", flush=True)
        return []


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

        async with websockets.connect(ws_url, max_size=25 * 1024 * 1024) as ws:
            mid = 0

            async def call(method: str, params: Optional[dict] = None):
                nonlocal mid
                mid += 1
                await ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
                while True:
                    msg = json.loads(await ws.recv())
                    if msg.get("id") == mid:
                        return msg.get("result", {})

            await call("Page.enable")
            await call(
                "Emulation.setDeviceMetricsOverride",
                {"width": 720, "height": 1280, "deviceScaleFactor": 1, "mobile": True},
            )
            await call("Page.navigate", {"url": f"file://{html_file.resolve()}"})
            await asyncio.sleep(1.5)
            await call(
                "Runtime.evaluate",
                {"expression": "document.fonts ? document.fonts.ready : Promise.resolve()", "awaitPromise": True},
            )
            await asyncio.sleep(0.3)

            t0 = time.time()
            for f in range(total_frames):
                ts = f / float(fps)
                await call("Runtime.evaluate", {"expression": f"window.renderAt({ts:.4f})"})
                res = await call("Page.captureScreenshot", {"format": "jpeg", "quality": 88})
                try:
                    ff_stdin.write(base64.b64decode(res["data"]))
                except BrokenPipeError:
                    break
                if f > 0 and f % 240 == 0:
                    print(f"[Compositor] {f}/{total_frames} frames ({time.time()-t0:.1f}s)", flush=True)
    finally:
        chrome.terminate()
        try:
            chrome.wait(timeout=5)
        except Exception:
            chrome.kill()


def render_storyboard(
    storyboard: Dict,
    out_mp4: Path,
    prebuilt_audio: Optional[Path] = None,
    bgm_path: Optional[Path] = None,
    allow_dynamic_art: bool = True,
    fps: int = 30,
) -> Path:
    """Full end-to-end AIRA Cinema v2.2 render from a storyboard dictionary to MP4."""
    out_mp4 = Path(out_mp4).resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    work_dir = out_mp4.parent / f".work_{out_mp4.stem}"
    work_dir.mkdir(parents=True, exist_ok=True)

    storyboard = sanitize_storyboard(dict(storyboard))
    preset = get_preset(storyboard.get("preset", "finance_noir"))
    if storyboard.get("visual_world"):
        preset["visual_world"] = storyboard["visual_world"]
    if storyboard.get("atmosphere"):
        preset["atmosphere"] = storyboard["atmosphere"]
    brand_override = storyboard.get("brand_override")
    if isinstance(brand_override, dict):
        for k in (
            "brand_label",
            "accent_primary",
            "accent_secondary",
            "accent_danger",
            "bg_tint",
            "aurora_colors",
            "title_font",
            "body_font",
            "caption_active",
            "caption_glow",
            "gemini_voice",
            "gemini_style",
            "voice_tempo",
        ):
            if brand_override.get(k) is not None:
                preset[k] = brand_override[k]

    lang = storyboard.get("language", "hi-IN")
    voice_name = preset["voice_hi"] if lang.lower().startswith("hi") else preset["voice_en"]

    scenes = storyboard.get("scenes") or []
    if not scenes:
        raise ValueError("Storyboard contains no scenes")

    # 1. Resolve per-scene visual media (HF Vault MP4 B-roll -> Flux JPG -> Pexels -> Dynamic AI Art -> Bundled)
    used_vault_ids: Set[str] = set()
    for idx, sc in enumerate(scenes):
        media = resolve_scene_media(
            sc.get("backdrop", ""),
            preset["default_backdrops"],
            idx,
            bg_prompt=sc.get("bg_prompt", ""),
            preset_id=preset["id"],
            visual_world=preset.get("visual_world", "noir_glass"),
            allow_dynamic_art=allow_dynamic_art,
            used_vault_ids=used_vault_ids,
        )
        if media.get("kind") == "video" and media.get("path"):
            frames = _extract_broll_frames(media["path"], work_dir / "bg_frames" / f"s{idx}", fps=fps)
            if frames:
                sc["_bg_frames"] = frames
                sc["_backdrop_uri"] = frames[0]
            else:
                sc["_backdrop_uri"] = ""
        else:
            sc["_backdrop_uri"] = media.get("uri", "")

    # 2. Synthesize 1-Call Calibrated Studio Voiceover (1.04x-1.07x tempo + pause-aligned cuts)
    voice_wav, scenes, total_dur = synthesize_scene_narration(
        scenes=scenes,
        voice=voice_name,
        work_dir=work_dir / "voice",
        prebuilt_audio=prebuilt_audio,
        gemini_voice=preset.get("gemini_voice", "Charon"),
        gemini_style=preset.get("gemini_style", "Sharp, confident documentary narrator"),
        voice_tempo=preset.get("voice_tempo", 1.05),
        language=lang,
        strict_gemini_only=(preset.get("id") == "butterfly_academy" or bool(storyboard.get("strict_gemini_only"))),
    )

    # 3. Build Real Studio / HF Vault ACE-Step BGM + Real Studio SFX Soundscape
    cut_times = [sc["start"] for sc in scenes[1:]]
    sfx_events: List[Tuple[float, str, float]] = [(0.08, "boom", 0.44)]
    for idx, sc in enumerate(scenes):
        st = sc["start"]
        dur = sc["end"] - st
        stype = sc.get("type", "")
        custom_sfx = (sc.get("sfx") or "").strip().lower()
        if custom_sfx in ("boom", "heartbeat", "stamp", "ding", "pop", "glitch", "chime") and idx > 0:
            sfx_events.append((st + 0.12, custom_sfx, 0.34))
        if stype == "word_jump":
            sfx_events.append((st + dur * 0.55, "boom", 0.48))
            sfx_events.append((st + dur * 0.57, "pop", 0.32))
        elif stype == "word_morph":
            mw = sc.get("morph_words") or []
            steps = max(1, len(mw) - 1)
            for si in range(steps):
                sfx_events.append((st + dur * (0.28 + si * (0.48 / steps)), "pop", 0.28))
            sfx_events.append((st + dur * 0.78, "ding", 0.30))
        elif stype == "tri_strip":
            sfx_events.append((st + dur * 0.14, "stamp", 0.30))
            sfx_events.append((st + dur * 0.30, "stamp", 0.30))
            sfx_events.append((st + dur * 0.46, "stamp", 0.34))
        elif stype == "orb_reveal":
            sfx_events.append((st + 0.08, "riser", 0.34))
            sfx_events.append((st + dur * 0.38, "chime", 0.36))
        elif stype == "ui_walkthrough":
            sfx_events.append((st + dur * 0.25, "pop", 0.24))
            sfx_events.append((st + dur * 0.77, "pop", 0.38))
        elif stype == "stat_counter":
            sfx_events.append((st + 0.12, "riser", 0.32))
            sfx_events.append((st + dur * 0.56, "boom", 0.44))
        elif stype == "visual_metaphor":
            sfx_events.append((st + dur * 0.20, "whoosh", 0.30))
            sfx_events.append((st + dur * 0.52, "chime", 0.30))
        elif stype == "chapter_intro":
            sfx_events.append((st + 0.10, "chime", 0.36))
        elif stype == "lesson_outro":
            sfx_events.append((st + 0.16, "chime", 0.38))
            sfx_events.append((st + dur * 0.42, "ding", 0.28))
        elif stype == "lesson_chapter":
            sfx_events.append((st + 0.14, "chime", 0.30))
        elif stype == "candle_replay":
            sfx_events.append((st + dur * 0.25, "pop", 0.24))
            sfx_events.append((st + dur * 0.72, "ding", 0.30))
        elif stype == "brain_trap":
            sfx_events.append((st + dur * 0.12, "heartbeat", 0.34))
            sfx_events.append((st + dur * 0.42, "stamp", 0.34))
        elif stype == "checklist_steps":
            for si in range(min(4, len(sc.get("items") or [1, 2, 3]))):
                sfx_events.append((st + dur * (0.14 + si * 0.18), "pop", 0.26))
        elif stype == "chart_crash":
            sfx_events.append((st + dur * 0.48, "boom", 0.52))
        elif stype == "kinetic_slam":
            sfx_events.append((st + 0.15, "stamp", 0.36))
            if dur > 2.2:
                sfx_events.append((st + dur * 0.42, "stamp", 0.30))
        elif stype == "story_shot" and idx == 0:
            sfx_events.append((st + 1.2, "heartbeat", 0.28))
        elif stype in ("math_terminal", "dossier_bars", "custom_svg", "split_vs", "newspaper_cutout"):
            sfx_events.append((st + 0.45, "pop", 0.26))
            if dur > 2.5:
                sfx_events.append((st + dur * 0.55, "ding", 0.24))
        elif stype == "golden_rule":
            sfx_events.append((st + dur * 0.45, "chime", 0.40))

    resolved_bgm = _find_preset_bgm(preset["id"], bgm_path)
    sfx_wav = build_soundscape(
        out_wav=work_dir / "soundscape.wav",
        duration=total_dur,
        chord_freqs=preset["chord_freqs"],
        cut_times=cut_times,
        sfx_events=sfx_events,
        bgm_path=resolved_bgm,
    )

    # 4. Inject payload into Multi-World HTML5 Cinema Engine
    payload_sb = dict(storyboard)
    payload_sb["scenes"] = scenes
    payload_sb["_preset"] = preset
    payload_sb["_total_duration"] = total_dur
    payload_sb["_fps"] = fps
    html_text = TEMPLATE_HTML.read_text(encoding="utf-8").replace(
        "__STORYBOARD_PAYLOAD__",
        json.dumps(payload_sb, ensure_ascii=False),
    )
    render_html = work_dir / "render_stage.html"
    render_html.write_text(html_text, encoding="utf-8")

    # 5. Stream deterministic 24fps frames into FFmpeg with Sidechain Auto-Ducking + -14 LUFS Broadcast Mastering
    total_frames = int(total_dur * fps)
    filter_complex = (
        "[1:a]aresample=44100,asplit=2[v_mix][v_sc];"
        "[2:a]aresample=44100,volume=0.86[bed];"
        "[bed][v_sc]sidechaincompress=threshold=0.04:ratio=4.8:attack=16:release=240:makeup=1.0[bed_duck];"
        "[v_mix][bed_duck]amix=inputs=2:duration=longest:normalize=0,"
        "loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
    )
    ff_log = work_dir / "ffmpeg_mux.log"
    with open(ff_log, "wb") as err_fh:
        ff = subprocess.Popen(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(fps), "-i", "pipe:0",
                "-i", str(voice_wav),
                "-i", str(sfx_wav),
                "-filter_complex", filter_complex,
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest",
                str(out_mp4),
            ],
            stdin=subprocess.PIPE,
            stderr=err_fh,
        )
        asyncio.run(_cdp_render_frames(render_html, total_frames=total_frames, fps=fps, ff_stdin=ff.stdin))
        try:
            ff.stdin.close()
        except BrokenPipeError:
            pass
        rc = ff.wait()
    err = ff_log.read_text(encoding="utf-8", errors="ignore")
    if rc != 0:
        raise RuntimeError(f"FFmpeg mux failed ({rc}): {err}")

    # 6. Automated Pace, Blank-Scene & Export Integrity Audit
    audit_rep = audit_render(payload_sb, out_mp4)
    payload_sb["_audit"] = audit_rep
    print(format_audit_summary(audit_rep), flush=True)

    meta_out = out_mp4.with_suffix(".json")
    meta_out.write_text(json.dumps(payload_sb, indent=2, ensure_ascii=False), encoding="utf-8")
    _notify_telegram_render(storyboard.get('title', out_mp4.stem), preset['id'], out_mp4, total_dur, len(scenes), fps=fps)
    return out_mp4

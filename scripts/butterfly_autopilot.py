#!/usr/bin/env python3
"""
AIRA Cinema Engine v2.6.2 — Butterfly Academy 135-Lesson + 60-Shorts Autopilot
Renders paid-grade 30fps HD Lesson Videos & Evergreen Shorts directly into
HuggingFace Dataset `airastudieo/butterfly-academy-cdn` and updates `butterfly_videos.json`
with live Telegram progress notifications.
"""

import argparse
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.compositor import render_storyboard
from engine.director import generate_storyboard
from engine.topic_forge import build_creative_dna

CDN_REPO = os.getenv("BUTTERFLY_CDN_REPO", "airastudieo/butterfly-academy-cdn")
CDN_JSON_URL = f"https://huggingface.co/datasets/{CDN_REPO}/resolve/main/butterfly_videos.json"
LESSONS_CAT = ROOT / "data" / "butterfly_120_catalog.json"
SHORTS_CAT = ROOT / "data" / "butterfly_60_shorts.json"


def _send_telegram(text: str) -> None:
    tok = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not tok or not chat:
        return
    try:
        payload = json.dumps({"chat_id": chat, "text": text, "parse_mode": "Markdown"}).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=12).read()
    except Exception as e:
        print(f"[Telegram] Skipped ({e})", flush=True)


def _load_manifest() -> dict:
    try:
        req = urllib.request.Request(
            CDN_JSON_URL + f"?_t={int(datetime.now().timestamp())}",
            headers={"User-Agent": "AIRA-Cinema-Engine/2.6.2"},
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.loads(r.read().decode("utf-8"))
            if isinstance(d, dict):
                d.setdefault("lessons", {})
                d.setdefault("shorts", [])
                return d
    except Exception as e:
        print(f"[CDN] Starting fresh manifest ({e})", flush=True)
    return {
        "version": "2.0",
        "engine": "AIRA Cinema Engine v2.6.2",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "lessons": {},
        "shorts": [],
    }


def _upload_to_hf(local_path: Path, path_in_repo: str, commit_msg: str) -> str:
    token = os.getenv("HF_TOKEN", "").strip()
    if not token:
        raise RuntimeError("HF_TOKEN secret is required to upload to HuggingFace CDN")
    from huggingface_hub import HfApi
    api = HfApi(token=token)
    api.upload_file(
        path_or_fileobj=str(local_path),
        path_in_repo=path_in_repo,
        repo_id=CDN_REPO,
        repo_type="dataset",
        commit_message=commit_msg,
    )
    return f"https://huggingface.co/datasets/{CDN_REPO}/resolve/main/{path_in_repo}"


def _save_manifest(manifest: dict, work_dir: Path, msg: str) -> None:
    manifest["version"] = "2.0"
    manifest["engine"] = "AIRA Cinema Engine v2.6.2"
    manifest["updated_at"] = datetime.now(timezone.utc).isoformat()
    tmp = work_dir / "butterfly_videos.json"
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    _upload_to_hf(tmp, "butterfly_videos.json", msg)


def run_reset_legacy(work_dir: Path) -> None:
    clean = {
        "version": "2.0",
        "engine": "AIRA Cinema Engine v2.6.2",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "lessons": {},
        "shorts": [],
    }
    _save_manifest(clean, work_dir, "Reset legacy test videos for AIRA Cinema Engine v2.6.2")
    _send_telegram("🧹 *Butterfly CDN Reset Complete*\nLegacy test videos removed. Ready for 135 HD Lessons + 60 Shorts!")
    print("[Autopilot] Legacy CDN reset complete!", flush=True)


def run_lessons_batch(batch: int, lang: str, work_dir: Path) -> None:
    cat = json.loads(LESSONS_CAT.read_text(encoding="utf-8"))["lessons"]
    manifest = _load_manifest()
    done_lessons = manifest.setdefault("lessons", {})

    pending = [ls for ls in cat if ls["id"] not in done_lessons]
    if not pending:
        print("[Autopilot] All 120 Butterfly lessons already rendered!", flush=True)
        return

    rendered = 0
    for ls in pending[:batch]:
        lid = ls["id"]
        pts_txt = " | ".join(ls.get("pts") or [])
        topic_prompt = (
            f"Butterfly Market Academy Lesson {lid} (Module {ls['module_num']}: {ls['module_title']}): "
            f"{ls['title']}. Key teaching points: {pts_txt}. "
            f"Include a crisp Butterfly Academy chapter intro and clear takeaway outro. Strictly educational, India-first."
        )
        print(f"\n[Autopilot] Rendering Lesson {lid}: {ls['title']}...", flush=True)
        try:
            dna = build_creative_dna(topic=ls["title"], preset="butterfly_academy", category="finance")
            sb = generate_storyboard(topic=topic_prompt, preset="butterfly_academy", language=lang, dna=dna)
            out_mp4 = work_dir / f"lesson_{lid}.mp4"
            render_storyboard(storyboard=sb, out_mp4=out_mp4, fps=30)
            url = _upload_to_hf(out_mp4, f"lessons/{lid}.mp4", f"Add Butterfly HD Lesson {lid}")
            dur = round(float(sb.get("_total_duration", 45.0)), 1)
            done_lessons[lid] = {
                "id": lid,
                "title": ls["title"],
                "module": ls["module_num"],
                "video_url": url,
                "duration": dur,
                "engine": "v2.6.2",
                "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            }
            _save_manifest(manifest, work_dir, f"Update manifest with Lesson {lid}")
            rendered += 1
        except Exception as e:
            print(f"[Autopilot] Lesson {lid} failed: {e}", flush=True)

    _send_telegram(
        f"🦋 *Butterfly Lesson Batch Complete*\n"
        f"• Rendered now: *{rendered}* HD 30fps lessons\n"
        f"• Total CDN Lessons: *{len(done_lessons)} / 120*"
    )


def run_shorts_batch(batch: int, lang: str, work_dir: Path) -> None:
    cat = json.loads(SHORTS_CAT.read_text(encoding="utf-8"))["shorts"]
    manifest = _load_manifest()
    shorts_list = manifest.setdefault("shorts", [])
    done_ids = {s.get("id") for s in shorts_list if isinstance(s, dict)}

    pending = [s for s in cat if s["id"] not in done_ids]
    if not pending:
        print("[Autopilot] All 60 Butterfly Evergreen Shorts already rendered!", flush=True)
        return

    rendered = 0
    for s in pending[:batch]:
        sid = s["id"]
        preset = s.get("preset", "book_wisdom")
        print(f"\n[Autopilot] Rendering Short {sid} ({preset}): {s['title']}...", flush=True)
        try:
            dna = build_creative_dna(topic=s["title"], preset=preset, category="psychology")
            sb = generate_storyboard(topic=s["title"], preset=preset, language=lang, dna=dna)
            out_mp4 = work_dir / f"short_{sid}.mp4"
            render_storyboard(storyboard=sb, out_mp4=out_mp4, fps=30)
            url = _upload_to_hf(out_mp4, f"shorts/{sid}.mp4", f"Add Butterfly Short {sid}")
            shorts_list.append({
                "id": sid,
                "type": "short",
                "tag": preset.replace("_", " ").upper(),
                "title": s["title"],
                "video_url": url,
                "engine": "v2.6.2",
                "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            })
            _save_manifest(manifest, work_dir, f"Update manifest with Short {sid}")
            rendered += 1
        except Exception as e:
            print(f"[Autopilot] Short {sid} failed: {e}", flush=True)

    _send_telegram(
        f"🎬 *Butterfly Evergreen Shorts Batch Complete*\n"
        f"• Rendered now: *{rendered}* HD 30fps shorts\n"
        f"• Total CDN Shorts: *{len(shorts_list)} / 60*"
    )


def main():
    p = argparse.ArgumentParser(description="Butterfly Academy 135-Lesson + 60-Shorts Autopilot")
    p.add_argument("--mode", choices=["lessons", "shorts", "both", "reset-legacy"], default="both")
    p.add_argument("--lesson-batch", type=int, default=6)
    p.add_argument("--short-batch", type=int, default=2)
    p.add_argument("--lang", type=str, default="hi-IN")
    args = p.parse_args()

    work_dir = ROOT / "output" / "autopilot"
    work_dir.mkdir(parents=True, exist_ok=True)

    if args.mode == "reset-legacy":
        run_reset_legacy(work_dir)
    elif args.mode == "lessons":
        run_lessons_batch(args.lesson_batch, args.lang, work_dir)
    elif args.mode == "shorts":
        run_shorts_batch(args.short_batch, args.lang, work_dir)
    else:
        run_lessons_batch(args.lesson_batch, args.lang, work_dir)
        run_shorts_batch(args.short_batch, args.lang, work_dir)


if __name__ == "__main__":
    main()

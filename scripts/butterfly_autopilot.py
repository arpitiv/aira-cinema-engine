#!/usr/bin/env python3
"""
AIRA Cinema Engine v2.7.1 — Butterfly Academy 121-Chapter (~185-Video) + 60-Shorts Autopilot
- Renders paid-grade 30fps HD Lesson Videos directly into HuggingFace Dataset
  `airastudieo/butterfly-academy-cdn` and updates `butterfly_videos.json` (auto-detected by Butterfly v50.2).
- Optional dedicated Butterfly YouTube Channel auto-upload when BUTTERFLY_YT_* secrets are set.
- Writes `data/autopilot_heartbeat.json` so GitHub Actions stays active all year without 60-day pause.
"""

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Engine modules are lazy-imported inside render functions so --mode reset-legacy needs only huggingface_hub.

CDN_REPO = os.getenv("BUTTERFLY_CDN_REPO", "airastudieo/butterfly-academy-cdn")
CDN_JSON_URL = f"https://huggingface.co/datasets/{CDN_REPO}/resolve/main/butterfly_videos.json"
LESSONS_CAT = ROOT / "data" / "butterfly_121_catalog.json"
SHORTS_CAT = ROOT / "data" / "butterfly_60_shorts.json"
HEARTBEAT_FILE = ROOT / "data" / "autopilot_heartbeat.json"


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
            headers={"User-Agent": "AIRA-Cinema-Engine/2.6.4"},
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
        "version": "2.7.1",
        "engine": "AIRA Cinema Engine v2.7.1",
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
    manifest["version"] = "2.7.1"
    manifest["engine"] = "AIRA Cinema Engine v2.7.1"
    manifest["updated_at"] = datetime.now(timezone.utc).isoformat()
    tmp = work_dir / "butterfly_videos.json"
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    _upload_to_hf(tmp, "butterfly_videos.json", msg)


def _maybe_upload_butterfly_yt(mp4_path: Path, title: str, description: str) -> str:
    """Optional zero-crash upload to dedicated Butterfly YouTube channel if secrets exist."""
    cid = os.getenv("BUTTERFLY_YT_CLIENT_ID", "").strip()
    csec = os.getenv("BUTTERFLY_YT_CLIENT_SECRET", "").strip()
    rtok = os.getenv("BUTTERFLY_YT_REFRESH_TOKEN", "").strip()
    if not (cid and csec and rtok):
        return ""
    try:
        tok_data = urllib.parse.urlencode({
            "client_id": cid,
            "client_secret": csec,
            "refresh_token": rtok,
            "grant_type": "refresh_token",
        }).encode("utf-8")
        req = urllib.request.Request("https://oauth2.googleapis.com/token", data=tok_data, method="POST")
        access_token = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))["access_token"]

        meta = {
            "snippet": {
                "title": (title[:92] + " #shorts") if "#shorts" not in title.lower() else title[:100],
                "description": description + "\n\nLearn & Practice Free (Zero Ads): https://butterfly-apk.pages.dev/\n#ButterflyAcademy #StockMarketIndia #TradingEducation #Shorts",
                "categoryId": "27",
            },
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
        }
        init_req = urllib.request.Request(
            "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
            data=json.dumps(meta).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Type": "video/mp4",
                "X-Upload-Content-Length": str(mp4_path.stat().st_size),
            },
            method="POST",
        )
        with urllib.request.urlopen(init_req, timeout=20) as resp:
            upload_url = resp.headers["Location"]

        up_req = urllib.request.Request(
            upload_url,
            data=mp4_path.read_bytes(),
            headers={"Content-Type": "video/mp4"},
            method="PUT",
        )
        res = json.loads(urllib.request.urlopen(up_req, timeout=180).read().decode("utf-8"))
        vid_id = res.get("id", "")
        if vid_id:
            print(f"[Butterfly YT] Uploaded -> https://youtube.com/shorts/{vid_id}", flush=True)
        return vid_id
    except Exception as e:
        print(f"[Butterfly YT] Upload skipped ({e})", flush=True)
        return ""


def _write_heartbeat(total_lessons: int, total_catalog: int, total_shorts: int) -> None:
    HEARTBEAT_FILE.write_text(
        json.dumps({
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "engine": "AIRA Cinema Engine v2.7.1",
            "lessons_done": total_lessons,
            "lessons_total": total_catalog,
            "shorts_done": total_shorts,
        }, indent=2),
        encoding="utf-8",
    )


def run_reset_legacy(work_dir: Path) -> None:
    clean = {
        "version": "2.7.1",
        "engine": "AIRA Cinema Engine v2.7.1",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "lessons": {},
        "shorts": [],
    }
    _save_manifest(clean, work_dir, "Reset legacy test videos for AIRA Cinema Engine v2.7.1")
    _send_telegram("🧹 *Butterfly CDN Reset Complete*\nReady for 121-Chapter HD Lesson Library + 60 Shorts!")


def run_lessons_batch(batch: int, lang: str, work_dir: Path, yt_limit: int = 4) -> None:
    cat_doc = json.loads(LESSONS_CAT.read_text(encoding="utf-8"))
    cat = cat_doc["lessons"]
    total_cat = len(cat)
    manifest = _load_manifest()
    done_lessons = manifest.setdefault("lessons", {})

    pending = [ls for ls in cat if ls["id"] not in done_lessons]
    if not pending:
        print(f"[Autopilot] All {total_cat} Butterfly lessons already rendered!", flush=True)
        _write_heartbeat(len(done_lessons), total_cat, len(manifest.get("shorts", [])))
        return

    rendered = 0
    yt_uploaded = 0
    for ls in pending[:batch]:
        lid = ls["id"]
        pts_txt = " | ".join([p for p in (ls.get("pts") or []) if p])
        topic_prompt = (
            f"Butterfly Market Academy Chapter {ls.get('chapter_num', '')} (Module {ls['module_num']}: {ls['module_title']}): "
            f"{ls['title']}. Key teaching points: {pts_txt}. "
            f"Explain from absolute zero with 1 crystal-clear Indian ₹ example, clean closing takeaway mentioning Butterfly app (link in bio) — NEVER speak or display any .pages.dev URL. "
            f"Strictly SEBI-safe educational content."
        )
        print(f"\n[Autopilot] Rendering Lesson {lid}: {ls['title']}...", flush=True)
        try:
            from engine.compositor import render_storyboard
            from engine.director import generate_storyboard
            from engine.topic_forge import build_creative_dna
            dna = build_creative_dna(topic=ls["title"], preset="butterfly_academy", category="finance")
            sb = generate_storyboard(topic=topic_prompt, preset="butterfly_academy", language=lang, dna=dna)
            out_mp4 = work_dir / f"lesson_{lid}.mp4"
            render_storyboard(storyboard=sb, out_mp4=out_mp4, fps=24, allow_dynamic_art=False)
            url = _upload_to_hf(out_mp4, f"lessons/{lid}.mp4", f"Add Butterfly HD Lesson {lid}")
            dur = round(float(sb.get("_total_duration", 48.0)), 1)

            yt_id = ""
            if yt_uploaded < yt_limit:
                yt_id = _maybe_upload_butterfly_yt(
                    out_mp4,
                    title=f"{ls['title']} | Butterfly Academy",
                    description=f"Chapter {ls.get('chapter_num','')} — {ls.get('hook','')}",
                )
                if yt_id:
                    yt_uploaded += 1

            done_lessons[lid] = {
                "id": lid,
                "chapter_id": ls.get("chapter_id", lid),
                "chapter_num": ls.get("chapter_num", ""),
                "part": ls.get("part", 1),
                "part_label": ls.get("part_label", "Watch Video Lesson"),
                "title": ls["title"],
                "module": ls["module_num"],
                "video_url": url,
                "yt_id": yt_id,
                "duration": dur,
                "engine": "v2.7.1",
                "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            }
            _save_manifest(manifest, work_dir, f"Update manifest with Lesson {lid}")
            rendered += 1
        except Exception as e:
            print(f"[Autopilot] Lesson {lid} failed: {e}", flush=True)

    _write_heartbeat(len(done_lessons), total_cat, len(manifest.get("shorts", [])))
    _send_telegram(
        f"🦋 *Butterfly Lesson Batch Complete (v2.7.1)*\n"
        f"• Rendered now: *{rendered}* Apple Editorial HD 24fps masterclasses (YT uploaded: {yt_uploaded})\n"
        f"• Total CDN Lessons: *{len(done_lessons)} / {total_cat}*"
    )


def run_shorts_batch(batch: int, lang: str, work_dir: Path, yt_limit: int = 1) -> None:
    cat = json.loads(SHORTS_CAT.read_text(encoding="utf-8"))["shorts"]
    manifest = _load_manifest()
    shorts_list = manifest.setdefault("shorts", [])
    done_ids = {s.get("id") for s in shorts_list if isinstance(s, dict)}

    pending = [s for s in cat if s["id"] not in done_ids]
    if not pending:
        print("[Autopilot] All 60 Butterfly Evergreen Shorts already rendered!", flush=True)
        return

    rendered = 0
    yt_uploaded = 0
    for s in pending[:batch]:
        sid = s["id"]
        preset = s.get("preset", "book_wisdom")
        print(f"\n[Autopilot] Rendering Short {sid} ({preset}): {s['title']}...", flush=True)
        try:
            from engine.compositor import render_storyboard
            from engine.director import generate_storyboard
            from engine.topic_forge import build_creative_dna
            dna = build_creative_dna(topic=s["title"], preset=preset, category="psychology")
            sb = generate_storyboard(topic=s["title"], preset=preset, language=lang, dna=dna)
            out_mp4 = work_dir / f"short_{sid}.mp4"
            render_storyboard(storyboard=sb, out_mp4=out_mp4, fps=24, allow_dynamic_art=False)
            url = _upload_to_hf(out_mp4, f"shorts/{sid}.mp4", f"Add Butterfly Short {sid}")
            dur = round(float(sb.get("_total_duration", 45.0)), 1)
            yt_id = ""
            if yt_uploaded < yt_limit:
                yt_id = _maybe_upload_butterfly_yt(out_mp4, title=s["title"], description=s["title"])
                if yt_id:
                    yt_uploaded += 1
            shorts_list.append({
                "id": sid,
                "title": s["title"],
                "preset": preset,
                "video_url": url,
                "yt_id": yt_id,
                "duration": dur,
                "engine": "v2.7.1",
                "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            })
            _save_manifest(manifest, work_dir, f"Update manifest with Short {sid}")
            rendered += 1
        except Exception as e:
            print(f"[Autopilot] Short {sid} failed: {e}", flush=True)

    _send_telegram(
        f"🎬 *Butterfly Evergreen Shorts Batch Complete*\n"
        f"• Rendered now: *{rendered}* HD 24fps shorts (YT uploaded: {yt_uploaded})\n"
        f"• Total CDN Shorts: *{len(shorts_list)} / 60*"
    )


def main():
    p = argparse.ArgumentParser(description="Butterfly Academy 121-Chapter Autopilot v2.7.1")
    p.add_argument("--mode", choices=["lessons", "shorts", "both", "reset-legacy"], default="both")
    p.add_argument("--lesson-batch", type=int, default=6)
    p.add_argument("--short-batch", type=int, default=1)
    p.add_argument("--lang", type=str, default="hi-IN")
    args = p.parse_args()

    work_dir = ROOT / "output" / "autopilot"
    work_dir.mkdir(parents=True, exist_ok=True)

    if args.mode == "reset-legacy":
        run_reset_legacy(work_dir)
        sys.exit(0)
    elif args.mode == "lessons":
        run_lessons_batch(args.lesson_batch, args.lang, work_dir)
    elif args.mode == "shorts":
        run_shorts_batch(args.short_batch, args.lang, work_dir)
    else:
        run_lessons_batch(args.lesson_batch, args.lang, work_dir)
        run_shorts_batch(args.short_batch, args.lang, work_dir)


if __name__ == "__main__":
    main()

"""
Butterfly Academy Autonomous Masterclass & Shorts Autopilot v2.8.0
- Dual-Language (English Primary + Hindi/Hinglish Secondary) for all 121 lessons
- Zero text overlap, 100% consistent natural female voice (Aoede / AvaMultilingual / Swara)
- Real ffprobe MP4 duration (no hardcoded 48s)
- Dedicated Butterfly Academy YouTube Channel auto-upload (English) with 3x retry + auto catch-up
- Auto-stops cleanly with 0 renders / 0 uploads once all 121 lessons & YT uploads are complete
"""

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.voice_engine import probe_duration

HF_REPO = os.getenv("HF_BUTTERFLY_REPO", "airastudieo/butterfly-academy-cdn").strip()
HF_TOKEN = os.getenv("HF_TOKEN", "").strip()
LESSONS_CAT = ROOT / "data" / "butterfly_121_catalog.json"
SHORTS_CAT = ROOT / "data" / "butterfly_60_shorts.json"
HEARTBEAT_FILE = ROOT / "data" / "autopilot_heartbeat.json"
ENGINE_VER = "2.8.0"


def _send_telegram(text: str) -> None:
    tok = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not (tok and chat):
        return
    try:
        payload = json.dumps({"chat_id": chat, "text": text, "parse_mode": "Markdown"}).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{tok}/sendMessage",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=12)
    except Exception:
        pass


def _load_manifest() -> dict:
    url = f"https://huggingface.co/datasets/{HF_REPO}/resolve/main/butterfly_videos.json?t={int(time.time())}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AIRA-Cinema-Engine/2.8"})
        if HF_TOKEN:
            req.add_header("Authorization", f"Bearer {HF_TOKEN}")
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode("utf-8"))
        if isinstance(data, dict):
            return data
    except Exception as e:
        print(f"[CDN] Starting fresh manifest ({e})", flush=True)
    return {
        "version": ENGINE_VER,
        "engine": f"AIRA Cinema Engine v{ENGINE_VER}",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "lessons": {},
        "shorts": [],
    }


def _upload_to_hf(local_path: Path, path_in_repo: str, commit_msg: str) -> str:
    if not HF_TOKEN:
        raise RuntimeError("HF_TOKEN secret is required to upload to HuggingFace CDN")
    from huggingface_hub import HfApi
    api = HfApi(token=HF_TOKEN)
    api.upload_file(
        path_or_fileobj=str(local_path),
        path_in_repo=path_in_repo,
        repo_id=HF_REPO,
        repo_type="dataset",
        commit_message=commit_msg,
    )
    return f"https://huggingface.co/datasets/{HF_REPO}/resolve/main/{path_in_repo}"


def _save_manifest(manifest: dict, work_dir: Path, msg: str) -> None:
    manifest["version"] = ENGINE_VER
    manifest["engine"] = f"AIRA Cinema Engine v{ENGINE_VER}"
    manifest["updated_at"] = datetime.now(timezone.utc).isoformat()
    tmp = work_dir / "butterfly_videos.json"
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    _upload_to_hf(tmp, "butterfly_videos.json", msg)


def _maybe_upload_butterfly_yt(mp4_path: Path, title: str, description: str, retries: int = 3) -> str:
    """Zero-crash upload to dedicated Butterfly YouTube channel with 3x retry."""
    cid = os.getenv("BUTTERFLY_YT_CLIENT_ID", "").strip()
    csec = os.getenv("BUTTERFLY_YT_CLIENT_SECRET", "").strip()
    rtok = os.getenv("BUTTERFLY_YT_REFRESH_TOKEN", "").strip()
    if not (cid and csec and rtok):
        return ""
    for attempt in range(1, retries + 1):
        try:
            tok_data = urllib.parse.urlencode({
                "client_id": cid,
                "client_secret": csec,
                "refresh_token": rtok,
                "grant_type": "refresh_token",
            }).encode("utf-8")
            req = urllib.request.Request("https://oauth2.googleapis.com/token", data=tok_data, method="POST")
            access_token = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))["access_token"]

            clean_title = title.strip()[:92]
            if "#shorts" not in clean_title.lower():
                clean_title = f"{clean_title} #shorts"

            meta = {
                "snippet": {
                    "title": clean_title[:100],
                    "description": (
                        description.strip()
                        + "\n\nWatch in English & Hindi and practice live free on Butterfly: https://butterfly-apk.pages.dev/"
                        + "\n#ButterflyAcademy #StockMarket #Investing #TradingEducation #Shorts"
                    ),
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
            with urllib.request.urlopen(init_req, timeout=25) as resp:
                upload_url = resp.headers["Location"]

            up_req = urllib.request.Request(
                upload_url,
                data=mp4_path.read_bytes(),
                headers={"Content-Type": "video/mp4"},
                method="PUT",
            )
            res = json.loads(urllib.request.urlopen(up_req, timeout=240).read().decode("utf-8"))
            vid_id = res.get("id", "")
            if vid_id:
                print(f"[Butterfly YT] Uploaded (attempt {attempt}) -> https://youtube.com/shorts/{vid_id}", flush=True)
                return vid_id
        except Exception as e:
            print(f"[Butterfly YT] Attempt {attempt}/{retries} failed ({e})", flush=True)
            if attempt < retries:
                time.sleep(6 * attempt)
    return ""


def _write_heartbeat(total_lessons: int, total_catalog: int, total_shorts: int) -> None:
    HEARTBEAT_FILE.parent.mkdir(parents=True, exist_ok=True)
    HEARTBEAT_FILE.write_text(
        json.dumps({
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "engine": f"AIRA Cinema Engine v{ENGINE_VER}",
            "lessons_done": total_lessons,
            "lessons_total": total_catalog,
            "shorts_done": total_shorts,
        }, indent=2),
        encoding="utf-8",
    )


def run_reset_legacy(work_dir: Path) -> None:
    clean = {
        "version": ENGINE_VER,
        "engine": f"AIRA Cinema Engine v{ENGINE_VER}",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "lessons": {},
        "shorts": [],
    }
    _save_manifest(clean, work_dir, f"Reset legacy videos for AIRA Cinema Engine v{ENGINE_VER} (Dual EN+HI)")
    _send_telegram(f"🧹 *Butterfly CDN Reset Complete (v{ENGINE_VER})*\nReady for 121 Dual-Language (EN+HI) Lessons + 60 Shorts!")


def _catchup_missed_yt_uploads(manifest: dict, work_dir: Path, max_catchup: int = 2) -> int:
    """Auto catch-up any already-rendered lesson whose YouTube upload previously failed."""
    done_lessons = manifest.get("lessons", {})
    missing = [v for v in done_lessons.values() if isinstance(v, dict) and v.get("video_url") and not v.get("yt_id")]
    if not missing:
        return 0
    uploaded = 0
    for item in missing[:max_catchup]:
        lid = item.get("id", "lesson")
        src_url = item.get("video_url_en") or item.get("video_url")
        tmp_mp4 = work_dir / f"catchup_{lid}.mp4"
        try:
            print(f"[YT Catch-Up] Downloading {lid} for YouTube upload...", flush=True)
            req = urllib.request.Request(src_url, headers={"User-Agent": "AIRA-Cinema-Engine/2.8"})
            if HF_TOKEN:
                req.add_header("Authorization", f"Bearer {HF_TOKEN}")
            with urllib.request.urlopen(req, timeout=90) as r:
                tmp_mp4.write_bytes(r.read())
            yt_id = _maybe_upload_butterfly_yt(
                tmp_mp4,
                title=f"{item.get('title', lid)} | Butterfly Academy",
                description=f"Chapter {item.get('chapter_num', '')} — {item.get('title', '')}",
            )
            if yt_id:
                item["yt_id"] = yt_id
                uploaded += 1
                _save_manifest(manifest, work_dir, f"YT catch-up upload for Lesson {lid}")
        except Exception as e:
            print(f"[YT Catch-Up] Skipped {lid}: {e}", flush=True)
    return uploaded


def run_lessons_batch(batch: int, lang: str, work_dir: Path, yt_limit: int = 4) -> None:
    cat_doc = json.loads(LESSONS_CAT.read_text(encoding="utf-8"))
    cat = cat_doc["lessons"]
    total_cat = len(cat)
    manifest = _load_manifest()
    done_lessons = manifest.setdefault("lessons", {})

    yt_uploaded = _catchup_missed_yt_uploads(manifest, work_dir, max_catchup=max(1, yt_limit - batch + 2))

    pending = [ls for ls in cat if ls["id"] not in done_lessons]
    if not pending:
        print(f"[Autopilot v{ENGINE_VER}] All {total_cat} Butterfly lessons (EN + HI) complete — auto-stopping cleanly!", flush=True)
        _write_heartbeat(len(done_lessons), total_cat, len(manifest.get("shorts", [])))
        return

    from engine.compositor import render_storyboard
    from engine.director import generate_storyboard
    from engine.topic_forge import build_creative_dna

    rendered = 0
    for ls in pending[:batch]:
        lid = ls["id"]
        pts_txt = " | ".join([p for p in (ls.get("pts") or []) if p])

        prompt_en = (
            f"Butterfly Market Academy Chapter {ls.get('chapter_num', '')} (Module {ls['module_num']}: {ls['module_title']}): "
            f"{ls['title']}. Key teaching points: {pts_txt}. "
            f"Explain clearly in crisp, natural English from first principles with 1 concrete ₹ example. "
            f"End with this exact calm closing line: 'Learn this in English or Hindi, and practice live, free on Butterfly.' "
            f"NEVER speak or display any .pages.dev URL. Strictly SEBI-safe educational content."
        )
        prompt_hi = (
            f"Butterfly Market Academy Chapter {ls.get('chapter_num', '')} (Module {ls['module_num']}: {ls['module_title']}): "
            f"{ls['title']}. Key teaching points: {pts_txt}. "
            f"Explain clearly in natural, conversational Indian Hinglish from absolute zero with 1 concrete ₹ example. "
            f"End with this calm closing line: 'Ye lesson English aur Hindi dono me, aur live practice ke saath, free on Butterfly.' "
            f"NEVER speak or display any .pages.dev URL. Strictly SEBI-safe educational content."
        )

        print(f"\n[Autopilot v{ENGINE_VER}] Rendering Dual-Language Lesson {lid}: {ls['title']}...", flush=True)
        try:
            dna = build_creative_dna(topic=ls["title"], preset="butterfly_academy", category="finance")

            sb_en = generate_storyboard(topic=prompt_en, preset="butterfly_academy", language="en-US", dna=dna)
            out_en = work_dir / f"lesson_{lid}_en.mp4"
            render_storyboard(storyboard=sb_en, out_mp4=out_en, fps=24, allow_dynamic_art=False)
            dur_en = round(probe_duration(out_en), 1)
            url_en = _upload_to_hf(out_en, f"lessons/{lid}_en.mp4", f"Add Butterfly EN Lesson {lid} (v{ENGINE_VER})")

            sb_hi = generate_storyboard(topic=prompt_hi, preset="butterfly_academy", language="hi-IN", dna=dna)
            out_hi = work_dir / f"lesson_{lid}_hi.mp4"
            render_storyboard(storyboard=sb_hi, out_mp4=out_hi, fps=24, allow_dynamic_art=False)
            dur_hi = round(probe_duration(out_hi), 1)
            url_hi = _upload_to_hf(out_hi, f"lessons/{lid}_hi.mp4", f"Add Butterfly HI Lesson {lid} (v{ENGINE_VER})")

            yt_id = ""
            if yt_uploaded < yt_limit:
                yt_id = _maybe_upload_butterfly_yt(
                    out_en,
                    title=f"{ls['title']} | Butterfly Academy",
                    description=f"Chapter {ls.get('chapter_num', '')} — {ls.get('hook', '')}",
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
                "video_url": url_en,
                "video_url_en": url_en,
                "video_url_hi": url_hi,
                "yt_id": yt_id,
                "duration": dur_en,
                "duration_en": dur_en,
                "duration_hi": dur_hi,
                "engine": f"v{ENGINE_VER}",
                "approved": True,
                "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            }
            _save_manifest(manifest, work_dir, f"Update manifest with Dual EN+HI Lesson {lid}")
            rendered += 1
        except Exception as e:
            print(f"[Autopilot] Lesson {lid} failed: {e}", flush=True)

    _write_heartbeat(len(done_lessons), total_cat, len(manifest.get("shorts", [])))
    _send_telegram(
        f"🦋 *Butterfly Lesson Batch Complete (v{ENGINE_VER})*\n"
        f"• Rendered now: *{rendered}* Dual-Language (EN + HI) lessons (YT English uploaded: {yt_uploaded})\n"
        f"• Total CDN Lessons: *{len(done_lessons)} / {total_cat}*"
    )


def run_shorts_batch(batch: int, lang: str, work_dir: Path, yt_limit: int = 1) -> None:
    manifest = _load_manifest()
    shorts_list = manifest.setdefault("shorts", [])
    done_ids = {s.get("id") for s in shorts_list if isinstance(s, dict)}
    cat = json.loads(SHORTS_CAT.read_text(encoding="utf-8"))
    pending = [s for s in cat if s["id"] not in done_ids]
    if not pending:
        print(f"[Autopilot v{ENGINE_VER}] All {len(cat)} Evergreen Shorts complete — auto-stopping!", flush=True)
        return

    from engine.compositor import render_storyboard
    from engine.director import generate_storyboard
    from engine.topic_forge import build_creative_dna

    rendered = 0
    yt_uploaded = 0
    for s in pending[:batch]:
        sid = s["id"]
        preset = s.get("preset", "butterfly_academy")
        try:
            dna = build_creative_dna(topic=s["title"], preset=preset, category="finance")
            sb = generate_storyboard(topic=s["title"], preset=preset, language="en-US", dna=dna)
            out_mp4 = work_dir / f"short_{sid}.mp4"
            render_storyboard(storyboard=sb, out_mp4=out_mp4, fps=24, allow_dynamic_art=False)
            dur = round(probe_duration(out_mp4), 1)
            url = _upload_to_hf(out_mp4, f"shorts/{sid}.mp4", f"Add Butterfly Short {sid} (v{ENGINE_VER})")
            yt_id = ""
            if yt_uploaded < yt_limit:
                yt_id = _maybe_upload_butterfly_yt(out_mp4, title=s["title"], description=s["title"])
                if yt_id:
                    yt_uploaded += 1
            shorts_list.append({
                "id": sid,
                "title": s["title"],
                "video_url": url,
                "yt_id": yt_id,
                "duration": dur,
                "engine": f"v{ENGINE_VER}",
                "approved": True,
                "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            })
            _save_manifest(manifest, work_dir, f"Update manifest with Short {sid}")
            rendered += 1
        except Exception as e:
            print(f"[Autopilot] Short {sid} failed: {e}", flush=True)

    _send_telegram(
        f"⚡ *Butterfly Evergreen Shorts Batch (v{ENGINE_VER})*\n"
        f"• Rendered now: *{rendered}* HD 24fps shorts (YT uploaded: {yt_uploaded})\n"
        f"• Total Shorts: *{len(shorts_list)} / {len(cat)}*"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["daily_batch", "both", "lessons", "shorts", "reset_legacy", "reset-legacy"], default="daily_batch")
    p.add_argument("--lesson-batch", type=int, default=4)
    p.add_argument("--short-batch", type=int, default=1)
    p.add_argument("--lang", type=str, default="en-US")
    args = p.parse_args()

    work_dir = ROOT / "_work_autopilot"
    work_dir.mkdir(parents=True, exist_ok=True)

    if args.mode in ("reset_legacy", "reset-legacy"):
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

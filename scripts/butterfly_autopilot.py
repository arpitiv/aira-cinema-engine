import re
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
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.voice_engine import probe_duration, QuotaPauseError

HF_REPO = os.getenv("HF_BUTTERFLY_REPO", "airastudieo/butterfly-academy-cdn").strip()
HF_TOKEN = os.getenv("HF_TOKEN", "").strip()
LESSONS_CAT = ROOT / "data" / "butterfly_121_catalog.json"
SHORTS_CAT = ROOT / "data" / "butterfly_60_shorts.json"
DEEP_DIVES_CAT = ROOT / "data" / "butterfly_deep_dives_catalog.json"
LOCAL_MANIFEST_MIRROR = ROOT / "data" / "butterfly_videos.json"
HEARTBEAT_FILE = ROOT / "data" / "autopilot_heartbeat.json"
ENGINE_VER = "2.9.12"
GH_MIRROR_TAG = "butterfly-vault-mp4"
GH_REPO = os.getenv("GITHUB_REPOSITORY", "arpitiv/aira-cinema-engine").strip()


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
        "shorts": [], "deep_dives": [],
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



def _delete_from_hf(path_in_repo: str, commit_msg: str) -> bool:
    if not HF_TOKEN:
        return False
    try:
        from huggingface_hub import HfApi
        api = HfApi(token=HF_TOKEN)
        api.delete_file(
            path_in_repo=path_in_repo,
            repo_id=HF_REPO,
            repo_type="dataset",
            commit_message=commit_msg,
        )
        print(f"[HF] Deleted {path_in_repo}", flush=True)
        return True
    except Exception as e:
        msg = str(e)
        if "404" in msg or "Not Found" in msg or "does not exist" in msg.lower():
            print(f"[HF] Already absent: {path_in_repo}", flush=True)
            return True
        print(f"[HF] Delete warning ({path_in_repo}): {e}", flush=True)
        return False


def _ensure_gh_release() -> bool:
    if not (shutil.which("gh") and (os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN"))):
        return False
    chk = subprocess.run(
        ["gh", "release", "view", GH_MIRROR_TAG, "--repo", GH_REPO],
        capture_output=True, text=True,
    )
    if chk.returncode == 0:
        return True
    crt = subprocess.run(
        [
            "gh", "release", "create", GH_MIRROR_TAG,
            "--repo", GH_REPO,
            "--title", "Butterfly Vault MP4 Mirror",
            "--notes", "Jio-proof direct MP4 download mirror for AIRA Studio OS CH-07 & CH-08.",
        ],
        capture_output=True, text=True,
    )
    return crt.returncode == 0


def _upload_to_gh_release(local_path: Path, asset_name: str) -> str:
    """Uploads MP4 to GitHub Release for instant, Jio-proof direct Android downloads."""
    if not _ensure_gh_release():
        return ""
    res = subprocess.run(
        ["gh", "release", "upload", GH_MIRROR_TAG, f"{local_path}#{asset_name}", "--repo", GH_REPO, "--clobber"],
        capture_output=True, text=True,
    )
    if res.returncode == 0:
        url = f"https://github.com/{GH_REPO}/releases/download/{GH_MIRROR_TAG}/{asset_name}"
        print(f"[GH Mirror] Uploaded -> {url}", flush=True)
        return url
    print(f"[GH Mirror] Upload skipped ({asset_name}): {res.stderr.strip()[:200]}", flush=True)
    return ""


def _delete_from_gh_release(asset_name: str) -> bool:
    if not (shutil.which("gh") and (os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN"))):
        return False
    res = subprocess.run(
        ["gh", "release", "delete-asset", GH_MIRROR_TAG, asset_name, "--repo", GH_REPO, "--yes"],
        capture_output=True, text=True,
    )
    return res.returncode == 0


def _delete_butterfly_yt(video_id: str, channel: str = "main") -> bool:
    """Deletes a specific video from Butterfly Official YouTube using OAuth refresh token."""
    vid = (video_id or "").strip()
    if not vid:
        return True
    if channel == "main":
        cid = (os.getenv("BUTTERFLY_MAIN_YT_CLIENT_ID") or os.getenv("BUTTERFLY_YT_CLIENT_ID") or "").strip()
        csec = (os.getenv("BUTTERFLY_MAIN_YT_CLIENT_SECRET") or os.getenv("BUTTERFLY_YT_CLIENT_SECRET") or "").strip()
        rtok = os.getenv("BUTTERFLY_MAIN_YT_REFRESH_TOKEN", "").strip()
    else:
        cid = os.getenv("BUTTERFLY_YT_CLIENT_ID", "").strip()
        csec = os.getenv("BUTTERFLY_YT_CLIENT_SECRET", "").strip()
        rtok = os.getenv("BUTTERFLY_YT_REFRESH_TOKEN", "").strip()
    if not (cid and csec and rtok):
        print("[Butterfly YT] Missing OAuth secrets for delete.", flush=True)
        return False
    try:
        tok_data = urllib.parse.urlencode({
            "client_id": cid,
            "client_secret": csec,
            "refresh_token": rtok,
            "grant_type": "refresh_token",
        }).encode("utf-8")
        req = urllib.request.Request("https://oauth2.googleapis.com/token", data=tok_data, method="POST")
        access_token = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))["access_token"]
        del_req = urllib.request.Request(
            f"https://www.googleapis.com/youtube/v3/videos?id={urllib.parse.quote(vid)}",
            headers={"Authorization": f"Bearer {access_token}"},
            method="DELETE",
        )
        with urllib.request.urlopen(del_req, timeout=20) as resp:
            print(f"[Butterfly YT] Deleted video {vid} (HTTP {resp.status})", flush=True)
            return True
    except urllib.error.HTTPError as e:
        if e.code == 404:
            print(f"[Butterfly YT] Video {vid} already deleted on YouTube (404).", flush=True)
            return True
        body = ""
        try:
            body = e.read().decode("utf-8", errors="ignore")[:300]
        except Exception:
            pass
        print(f"[Butterfly YT] Delete HTTP {e.code}: {body or e.reason}", flush=True)
        return False
    except Exception as e:
        print(f"[Butterfly YT] Delete error ({vid}): {e}", flush=True)
        return False


def _save_manifest(manifest: dict, work_dir: Path, msg: str) -> None:
    manifest["version"] = ENGINE_VER
    manifest["engine"] = f"AIRA Cinema Engine v{ENGINE_VER}"
    manifest["updated_at"] = datetime.now(timezone.utc).isoformat()
    tmp = work_dir / "butterfly_videos.json"
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        LOCAL_MANIFEST_MIRROR.parent.mkdir(parents=True, exist_ok=True)
        LOCAL_MANIFEST_MIRROR.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    _upload_to_hf(tmp, "butterfly_videos.json", msg)


def _maybe_upload_butterfly_yt(mp4_path: Path, title: str, description: str, retries: int = 3, channel: str = "academy") -> str:
    """Zero-crash upload to dedicated Butterfly YouTube channel with 3x retry."""
    if channel == "main":
        cid = (os.getenv("BUTTERFLY_MAIN_YT_CLIENT_ID") or os.getenv("BUTTERFLY_YT_CLIENT_ID") or "").strip()
        csec = (os.getenv("BUTTERFLY_MAIN_YT_CLIENT_SECRET") or os.getenv("BUTTERFLY_YT_CLIENT_SECRET") or "").strip()
        rtok = os.getenv("BUTTERFLY_MAIN_YT_REFRESH_TOKEN", "").strip()
        if not (cid and csec and rtok):
            print("[Butterfly Main YT] BUTTERFLY_MAIN_YT_REFRESH_TOKEN not set — skipping YT upload (never touches @ButterflyAcademyin).", flush=True)
            return ""
    else:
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

            clean_title = re.sub(r"[<>\r\n]+", " ", title).strip()[:88]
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
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="ignore")[:360]
            except Exception:
                pass
            print(f"[Butterfly YT] Attempt {attempt}/{retries} HTTP {e.code}: {err_body or e.reason}", flush=True)
            if "invalid_grant" in err_body.lower():
                _send_telegram("⚠️ *Butterfly YT OAuth Expired (`invalid_grant`)* — Publish OAuth App in Google Cloud & update `BUTTERFLY_YT_REFRESH_TOKEN`.")
                return ""
            if attempt < retries:
                time.sleep(6 * attempt)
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
        "shorts": [], "deep_dives": [],
    }
    _save_manifest(clean, work_dir, f"Reset legacy videos for AIRA Cinema Engine v{ENGINE_VER} (Dual EN+HI)")
    _send_telegram(f"🧹 *Butterfly CDN Reset Complete (v{ENGINE_VER})*\nReady for 121 Dual-Language (EN+HI) Lessons + 60 Shorts!")


def _sync_yt_in_order(manifest: dict, cat: list, work_dir: Path, max_uploads: int = 4, yt_lang: str = "en") -> int:
    """Strict In-Order YouTube Upload Gate: walks 0.1 -> 14.x in exact catalog order.
    If Chapter N fails to upload, IMMEDIATELY stops so Chapter N+1 NEVER jumps ahead!
    Supports yt_lang='en' (primary) and future yt_lang='hi' (Hindi playlist from saved HF videos)."""
    done_lessons = manifest.get("lessons", {})
    id_field = "yt_id_hi" if yt_lang == "hi" else "yt_id"
    url_field = "video_url_hi" if yt_lang == "hi" else "video_url_en"
    uploaded = 0

    for ls in cat:
        if uploaded >= max_uploads:
            break
        lid = ls["id"]
        item = done_lessons.get(lid)
        if not isinstance(item, dict):
            # Strict order: stop at first unrendered chapter so later chapters never jump ahead
            break
        if item.get(id_field):
            continue  # Already uploaded in order

        src_url = item.get(url_field) or (item.get("video_url") if yt_lang == "en" else "")
        if not src_url:
            print(f"[YT In-Order] Stopping at {lid}: missing {url_field} in HF manifest.", flush=True)
            break

        local_mp4 = work_dir / f"lesson_{lid}_{yt_lang}.mp4"
        if not local_mp4.exists():
            try:
                print(f"[YT In-Order] Pulling saved {yt_lang.upper()} video for {lid} from HF CDN...", flush=True)
                req = urllib.request.Request(src_url, headers={"User-Agent": f"AIRA-Cinema-Engine/{ENGINE_VER}"})
                if HF_TOKEN:
                    req.add_header("Authorization", f"Bearer {HF_TOKEN}")
                with urllib.request.urlopen(req, timeout=120) as r:
                    local_mp4.write_bytes(r.read())
            except Exception as e:
                print(f"[YT In-Order] Download failed for {lid} ({e}) — holding queue in strict order.", flush=True)
                break

        ch_num = item.get("chapter_num") or ls.get("chapter_num") or ""
        prefix = f"Ch {ch_num}: " if ch_num else ""
        suffix = " (Hindi) | Butterfly Academy" if yt_lang == "hi" else " | Butterfly Academy"
        yt_title = f"{prefix}{item.get('title', ls.get('title', lid))}{suffix}"
        yt_desc = f"Chapter {ch_num} — {ls.get('hook') or item.get('title', '')}"

        yt_id = _maybe_upload_butterfly_yt(local_mp4, title=yt_title, description=yt_desc)
        if yt_id:
            item[id_field] = yt_id
            uploaded += 1
            _save_manifest(manifest, work_dir, f"YT {yt_lang.upper()} in-order upload for Lesson {lid}")
            if uploaded < max_uploads: time.sleep(25)
        else:
            print(f"[YT In-Order] Upload failed for {lid} — STRICT STOP (Chapter N+1 will NOT skip ahead).", flush=True)
            break
    return uploaded


def run_yt_sync(work_dir: Path, yt_lang: str = "en", max_uploads: int = 4) -> None:
    """Lightweight Afternoon/Evening Auto-Crawler (zero renders, strict in-order YT sync)."""
    cat_doc = json.loads(LESSONS_CAT.read_text(encoding="utf-8"))
    cat = cat_doc["lessons"]
    manifest = _load_manifest()
    done_lessons = manifest.get("lessons", {})
    id_field = "yt_id_hi" if yt_lang == "hi" else "yt_id"

    pending_yt = [ls["id"] for ls in cat if isinstance(done_lessons.get(ls["id"]), dict) and not done_lessons[ls["id"]].get(id_field)]
    if not pending_yt:
        print(f"[YT Auto-Crawl v{ENGINE_VER}] All rendered {yt_lang.upper()} lessons are already synced on YouTube. Exiting cleanly!", flush=True)
        return

    print(f"[YT Auto-Crawl v{ENGINE_VER}] Found {len(pending_yt)} pending {yt_lang.upper()} YT upload(s), starting from {pending_yt[0]}...", flush=True)
    uploaded = _sync_yt_in_order(manifest, cat, work_dir, max_uploads=max_uploads, yt_lang=yt_lang)
    if uploaded > 0:
        _send_telegram(
            f"🔄 *Butterfly YT Auto-Crawl ({yt_lang.upper()} · v{ENGINE_VER})*\n"
            f"• Uploaded *{uploaded}* pending lesson(s) in strict chapter order!\n"
            f"• Remaining pending YT queue: *{max(0, len(pending_yt) - uploaded)}*"
        )


def run_lessons_batch(batch: int, lang: str, work_dir: Path, yt_limit: int = 4) -> None:
    cat_doc = json.loads(LESSONS_CAT.read_text(encoding="utf-8"))
    cat = cat_doc["lessons"]
    total_cat = len(cat)
    manifest = _load_manifest()
    done_lessons = manifest.setdefault("lessons", {})

    yt_uploaded = 0
    pending = [ls for ls in cat if ls["id"] not in done_lessons]
    if not pending:
        yt_uploaded = _sync_yt_in_order(manifest, cat, work_dir, max_uploads=yt_limit, yt_lang="en")
        print(f"[Autopilot v{ENGINE_VER}] All {total_cat} Butterfly lessons (EN + HI) complete (YT synced: {yt_uploaded}) — auto-stopping cleanly!", flush=True)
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
            render_storyboard(storyboard=sb_en, out_mp4=out_en, fps=30, allow_dynamic_art=False)
            dur_en = round(probe_duration(out_en), 1)
            url_en = _upload_to_hf(out_en, f"lessons/{lid}_en.mp4", f"Add Butterfly EN Lesson {lid} (v{ENGINE_VER})")
            dl_en = _upload_to_gh_release(out_en, f"lesson_{lid}_en.mp4")

            sb_hi = generate_storyboard(topic=prompt_hi, preset="butterfly_academy", language="hi-IN", dna=dna)
            out_hi = work_dir / f"lesson_{lid}_hi.mp4"
            render_storyboard(storyboard=sb_hi, out_mp4=out_hi, fps=30, allow_dynamic_art=False)
            dur_hi = round(probe_duration(out_hi), 1)
            url_hi = _upload_to_hf(out_hi, f"lessons/{lid}_hi.mp4", f"Add Butterfly HI Lesson {lid} (v{ENGINE_VER})")
            dl_hi = _upload_to_gh_release(out_hi, f"lesson_{lid}_hi.mp4")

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
                "dl_url_en": dl_en,
                "dl_url_hi": dl_hi,
                "yt_id": "",
                "yt_id_hi": "",
                "duration": dur_en,
                "duration_en": dur_en,
                "duration_hi": dur_hi,
                "engine": f"v{ENGINE_VER}",
                "approved": True,
                "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            }
            _save_manifest(manifest, work_dir, f"Update manifest with Dual EN+HI Lesson {lid}")
            rendered += 1
        except QuotaPauseError as qe:
            print(f"[Autopilot v{ENGINE_VER}] PAUSED cleanly at Lesson {lid}: {qe}", flush=True)
            _send_telegram(
                f"⏸️ *Butterfly Batch Paused Cleanly (v{ENGINE_VER})*\n"
                f"• Stopped at Chapter {ls.get('chapter_num', lid)} because Gemini TTS quota hit (no robotic Edge-TTS fallback).\n"
                f"• Saved cleanly so far: *{rendered}* lessons today | Total CDN: *{len(done_lessons)} / {total_cat}*\n"
                f"• Next scheduled batch will auto-resume from Chapter {ls.get('chapter_num', lid)}."
            )
            break
        except Exception as e:
            print(f"[Autopilot] Lesson {lid} failed: {e}", flush=True)

    # Strict In-Order YouTube Upload Gate (never skips Chapter N to upload Chapter N+1)
    yt_uploaded = _sync_yt_in_order(manifest, cat, work_dir, max_uploads=yt_limit, yt_lang="en")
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
    raw_cat = json.loads(SHORTS_CAT.read_text(encoding="utf-8"))
    cat = raw_cat.get("shorts", []) if isinstance(raw_cat, dict) else raw_cat
    pending = [s for s in cat if isinstance(s, dict) and s.get("id") and s["id"] not in done_ids]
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
            render_storyboard(storyboard=sb, out_mp4=out_mp4, fps=30, allow_dynamic_art=False)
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
        f"• Rendered now: *{rendered}* HD 30fps shorts (YT uploaded: {yt_uploaded})\n"
        f"• Total Shorts: *{len(shorts_list)} / {len(cat)}*"
    )



def run_sync_mirrors(work_dir: Path) -> None:
    """Backfills Jio-proof GitHub Release MP4 download mirrors for all existing lessons & deep-dives."""
    manifest = _load_manifest()
    changed = 0

    def _mirror_url(src_url: str, asset_name: str) -> str:
        if not src_url:
            return ""
        tmp = work_dir / asset_name
        try:
            req = urllib.request.Request(src_url, headers={"User-Agent": "AIRA-Cinema-Engine/2.9.9"})
            if HF_TOKEN and "huggingface.co" in src_url:
                req.add_header("Authorization", f"Bearer {HF_TOKEN}")
            with urllib.request.urlopen(req, timeout=180) as r:
                tmp.write_bytes(r.read())
            return _upload_to_gh_release(tmp, asset_name)
        except Exception as e:
            print(f"[GH Mirror] Failed downloading {src_url}: {e}", flush=True)
            return ""
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except Exception:
                    pass

    for cid, ls in (manifest.get("lessons") or {}).items():
        if not isinstance(ls, dict):
            continue
        if not ls.get("dl_url_en") and (ls.get("video_url_en") or ls.get("video_url")):
            u = _mirror_url(ls.get("video_url_en") or ls.get("video_url"), f"lesson_{cid}_en.mp4")
            if u:
                ls["dl_url_en"] = u
                changed += 1
        if not ls.get("dl_url_hi") and ls.get("video_url_hi"):
            u = _mirror_url(ls.get("video_url_hi"), f"lesson_{cid}_hi.mp4")
            if u:
                ls["dl_url_hi"] = u
                changed += 1

    for it in (manifest.get("deep_dives") or []):
        if not isinstance(it, dict):
            continue
        did = it.get("id", "item")
        if not it.get("dl_url_en") and (it.get("video_url_en") or it.get("video_url")):
            u = _mirror_url(it.get("video_url_en") or it.get("video_url"), f"deepdive_{did}_en.mp4")
            if u:
                it["dl_url_en"] = u
                changed += 1
        if not it.get("dl_url_hi") and it.get("video_url_hi"):
            u = _mirror_url(it.get("video_url_hi"), f"deepdive_{did}_hi.mp4")
            if u:
                it["dl_url_hi"] = u
                changed += 1

    if changed:
        _save_manifest(manifest, work_dir, f"Sync {changed} Jio-proof GitHub Release MP4 mirrors (v{ENGINE_VER})")
        print(f"[GH Mirror] Synced {changed} MP4 mirrors cleanly.", flush=True)
    else:
        print("[GH Mirror] All existing videos already have direct mirrors.", flush=True)


def run_delete_deep_dive(target_id: str, work_dir: Path) -> None:
    """Deletes a specific Deep-Dive from Butterfly App/Manifest, HuggingFace CDN, GitHub Mirror, AND YouTube."""
    tid = (target_id or "").strip()
    if not tid:
        raise ValueError("--target-id is required for delete_deep_dive")
    manifest = _load_manifest()
    done_list = manifest.setdefault("deep_dives", [])
    match = next((d for d in done_list if isinstance(d, dict) and d.get("id") == tid), None)

    yt_id = (match or {}).get("yt_id", "")
    title = (match or {}).get("short_title") or (match or {}).get("title") or tid

    yt_ok = _delete_butterfly_yt(yt_id, channel="main") if yt_id else True
    hf_en_ok = _delete_from_hf(f"deep_dives/{tid}_en.mp4", f"Delete Butterfly EN Deep-Dive {tid}")
    hf_hi_ok = _delete_from_hf(f"deep_dives/{tid}_hi.mp4", f"Delete Butterfly HI Deep-Dive {tid}")
    _delete_from_gh_release(f"deepdive_{tid}_en.mp4")
    _delete_from_gh_release(f"deepdive_{tid}_hi.mp4")

    new_list = [d for d in done_list if not (isinstance(d, dict) and d.get("id") == tid)]
    manifest["deep_dives"] = new_list
    _save_manifest(manifest, work_dir, f"Delete Deep-Dive {tid} from Butterfly App & CDN (v{ENGINE_VER})")

    print(f"[Delete Deep-Dive] Removed {tid} | YT={yt_ok} | HF_EN={hf_en_ok} | HF_HI={hf_hi_ok}", flush=True)
    _send_telegram(
        f"🗑️ *Butterfly Deep-Dive Deleted (v{ENGINE_VER})*\n"
        f"• Item: *{title}* (`{tid}`)\n"
        f"• YouTube: {'Deleted' if (yt_id and yt_ok) else ('Not on YT' if not yt_id else 'Delete failed')}\n"
        f"• Butterfly App & HF CDN: Removed cleanly"
    )


def run_deep_dives_batch(
    batch: int,
    work_dir: Path,
    yt_limit: int = 1,
    target_id: str = "",
    custom_title: str = "",
    custom_focus: str = "",
    custom_type: str = "crash",
) -> None:
    """Phase 2 Daily Deep-Dives (2:30-3:00 min): 10 Crash Reports first -> then 25 Giant Company Analyses.
    Supports: (1) Daily auto next-in-queue, (2) Specific catalog target_id, (3) Special-case custom topic.
    Dual-language EN + HI on HF CDN + GitHub Release Mirror (Butterfly App + CH-08 Vault), EN auto-uploaded to Butterfly Official YT.
    """
    from engine.compositor import render_storyboard
    from engine.director import generate_storyboard
    from engine.topic_forge import build_creative_dna

    catalog = json.loads(DEEP_DIVES_CAT.read_text(encoding="utf-8"))
    manifest = _load_manifest()
    done_list = manifest.setdefault("deep_dives", [])
    done_ids = {d.get("id") for d in done_list if isinstance(d, dict)}

    selected_items = []
    if (custom_title or "").strip():
        ctitle = custom_title.strip()
        ctype = "company" if (custom_type or "").strip().lower() == "company" else "crash"
        slug = re.sub(r"[^a-z0-9]+", "_", ctitle.lower()).strip("_")[:36] or "special"
        cid = (target_id or "").strip() or f"custom_{ctype}_{slug}"
        cfocus = (custom_focus or "").strip() or (
            f"Cover the complete rise, peak, turning point, exact numbers, real-world impact, and lasting investor lessons of {ctitle}."
        )
        selected_items = [{
            "id": cid,
            "type": ctype,
            "order": 99,
            "year": str(datetime.now(timezone.utc).year),
            "title": ctitle,
            "short_title": ctitle[:48],
            "focus": cfocus,
        }]
    elif (target_id or "").strip():
        tid = target_id.strip()
        found = next((c for c in catalog if c.get("id") == tid), None)
        if not found:
            raise ValueError(f"Unknown target_id '{tid}' in deep_dives catalog")
        selected_items = [found]
    else:
        pending = [item for item in catalog if item["id"] not in done_ids]
        selected_items = pending[:batch]

    print(f"[Deep-Dives v{ENGINE_VER}] Done: {len(done_ids)}/{len(catalog)} | Selected now: {len(selected_items)}", flush=True)

    rendered = 0
    yt_uploaded = 0
    last_err = ""
    paused_quota = False
    for item in selected_items:
        did = item["id"]
        dtype = item.get("type", "crash")
        badge = "Historical Market Crash Report" if dtype == "crash" else "Company Rise & Business Model Analysis"
        prompt_en = (
            f"Butterfly {badge} Deep-Dive (2:30 to 3:00 minutes, 9 to 11 crisp kinetic scenes, 340 to 420 words total): "
            f"{item['title']}. Core analytical arc to cover from start to finish: {item['focus']} "
            f"Explain clearly in sharp, engaging English like an elite Apple-editorial finance documentary — cover euphoria, exact trigger dates, peak crash/growth numbers, real fallout/bank failures, survivors, and lasting investor rule. Populate `steps` on `lesson_chapter`, `rows` + `formula_big` on `math_terminal`, `bars` + `callout` on `dossier_bars`, and set `next_title` on `lesson_outro` to the next Crash/Company report (NEVER Lesson 02). "
            f"For the final 2 scenes (clean Butterfly App detailing outro), calmly explain: "
            f"'You can explore this full interactive report, 121 free market chapters in English and Hindi, and daily AI News Ripple analysis inside Butterfly — 100% free with zero login or paywall. Link is in the description.' "
            f"NEVER speak any raw .pages.dev URL aloud. Strictly SEBI-safe educational content."
        )
        prompt_hi = (
            f"Butterfly {badge} Deep-Dive (2:30 to 3:00 minutes, 9 to 11 crisp kinetic scenes, 340 to 420 words total): "
            f"{item['title']}. Core analytical arc to cover from start to finish: {item['focus']} "
            f"Explain clearly in natural, conversational Indian Hinglish like an elite finance documentary — cover euphoria, exact trigger dates, peak crash/growth numbers, real fallout/bank failures, survivors, and lasting investor rule. Populate `steps` on `lesson_chapter`, `rows` + `formula_big` on `math_terminal`, `bars` + `callout` on `dossier_bars`, and set `next_title` on `lesson_outro` to the next Crash/Company report (NEVER Lesson 02). "
            f"For the final 2 scenes (clean Butterfly App detailing outro), calmly explain: "
            f"'Iska poora interactive report, 121 free stock market chapters English aur Hindi dono me, aur daily AI News Ripple analysis aapko Butterfly app pe mil jayega — 100% free, bina login aur bina paywall. Link bio ya description me hai.' "
            f"NEVER speak any raw .pages.dev URL aloud. Strictly SEBI-safe educational content."
        )

        print(f"\n[Deep-Dives v{ENGINE_VER}] Rendering Dual-Language Deep-Dive {did}: {item['title']}...", flush=True)
        try:
            dna = build_creative_dna(topic=item["title"], preset="butterfly_academy", category="finance")

            sb_en = generate_storyboard(topic=prompt_en, preset="butterfly_academy", language="en-US", dna=dna)
            out_en = work_dir / f"deepdive_{did}_en.mp4"
            render_storyboard(storyboard=sb_en, out_mp4=out_en, fps=30, allow_dynamic_art=False)
            dur_en = round(probe_duration(out_en), 1)
            url_en = _upload_to_hf(out_en, f"deep_dives/{did}_en.mp4", f"Add Butterfly EN Deep-Dive {did} (v{ENGINE_VER})")
            dl_en = _upload_to_gh_release(out_en, f"deepdive_{did}_en.mp4")

            sb_hi = generate_storyboard(topic=prompt_hi, preset="butterfly_academy", language="hi-IN", dna=dna)
            out_hi = work_dir / f"deepdive_{did}_hi.mp4"
            render_storyboard(storyboard=sb_hi, out_mp4=out_hi, fps=30, allow_dynamic_art=False)
            dur_hi = round(probe_duration(out_hi), 1)
            url_hi = _upload_to_hf(out_hi, f"deep_dives/{did}_hi.mp4", f"Add Butterfly HI Deep-Dive {did} (v{ENGINE_VER})")
            dl_hi = _upload_to_gh_release(out_hi, f"deepdive_{did}_hi.mp4")

            yt_id = ""
            if yt_uploaded < yt_limit:
                yt_title = f"{item['title']}"[:95]
                yt_desc = (
                    f"{item['title']}\n\n"
                    f"Learn the stock market from zero with 121 free chapters (English & Hindi), Historical Crash Replays, Company Analysis, and AI News Ripple — 100% free, zero login, zero paywall.\n\n"
                    f"Open Butterfly App: https://butterfly-apk.pages.dev/\n"
                    f"Open 121-Chapter Syllabus: https://arpitiv.github.io/butterfly-free-stock-market-course/\n\n"
                    f"Educational content only. Not SEBI-registered investment advice.\n"
                    f"#Butterfly #StockMarket #Finance #MarketCrash #CompanyAnalysis"
                )
                yt_id = _maybe_upload_butterfly_yt(out_en, yt_title, yt_desc, channel="main")
                if yt_id:
                    yt_uploaded += 1

            # Replace existing entry if re-rendering same ID
            manifest["deep_dives"] = [d for d in manifest.get("deep_dives", []) if not (isinstance(d, dict) and d.get("id") == did)]
            manifest["deep_dives"].append({
                "id": did,
                "type": dtype,
                "order": item.get("order", len(manifest["deep_dives"]) + 1),
                "year": item.get("year", ""),
                "title": item["title"],
                "short_title": item.get("short_title", item["title"]),
                "video_url": url_en,
                "video_url_en": url_en,
                "video_url_hi": url_hi,
                "dl_url_en": dl_en,
                "dl_url_hi": dl_hi,
                "yt_id": yt_id,
                "duration": dur_en,
                "duration_en": dur_en,
                "duration_hi": dur_hi,
                "engine": f"v{ENGINE_VER}",
                "approved": True,
                "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            })
            _save_manifest(manifest, work_dir, f"Update manifest with Dual EN+HI Deep-Dive {did}")
            rendered += 1
        except QuotaPauseError as qe:
            paused_quota = True
            print(f"[Deep-Dives v{ENGINE_VER}] PAUSED cleanly at {did}: {qe}", flush=True)
            _send_telegram(
                f"⏸️ *Butterfly Deep-Dive Paused Cleanly (v{ENGINE_VER})*\n"
                f"• Stopped at {item['short_title']} due to Gemini TTS quota (zero robotic fallback).\n"
                f"• Will auto-resume cleanly on next run."
            )
            break
        except Exception as e:
            import traceback
            last_err = str(e)[:260]
            print(f"[Deep-Dives] {did} failed: {e}", flush=True)
            traceback.print_exc()

    if rendered == 0 and selected_items and not paused_quota:
        _send_telegram(
            f"❌ *Butterfly Deep-Dive Failed (v{ENGINE_VER})*\n"
            f"• Reason: `{last_err or 'Unknown render error'}`\n"
            f"• Total Deep-Dives Archive: *{len(manifest.get('deep_dives', []))} / {len(catalog)}*"
        )
        sys.exit(1)

    _send_telegram(
        f"📊 *Butterfly Deep-Dive Complete (v{ENGINE_VER})*\n"
        f"• Rendered now: *{rendered}* Dual-Language (EN + HI) Deep-Dive (YT English uploaded: {yt_uploaded})\n"
        f"• Total Deep-Dives Archive: *{len(manifest.get('deep_dives', []))} / {len(catalog)}* (CH-08 Vault + App Ready)"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--mode",
        choices=[
            "daily_batch", "both", "lessons", "deep_dives", "delete_deep_dive",
            "sync_mirrors", "shorts", "yt_sync", "yt_sync_hi", "reset_legacy", "reset-legacy",
        ],
        default="daily_batch",
    )
    p.add_argument("--lesson-batch", type=int, default=4)
    p.add_argument("--short-batch", type=int, default=1)
    p.add_argument("--lang", type=str, default="en-US")
    p.add_argument("--target-id", type=str, default="")
    p.add_argument("--custom-title", type=str, default="")
    p.add_argument("--custom-focus", type=str, default="")
    p.add_argument("--custom-type", type=str, default="crash")
    args = p.parse_args()

    work_dir = ROOT / "_work_autopilot"
    work_dir.mkdir(parents=True, exist_ok=True)

    if args.mode in ("reset_legacy", "reset-legacy"):
        run_reset_legacy(work_dir)
    elif args.mode == "sync_mirrors":
        run_sync_mirrors(work_dir)
    elif args.mode == "delete_deep_dive":
        run_delete_deep_dive(args.target_id, work_dir)
    elif args.mode == "yt_sync":
        run_yt_sync(work_dir, yt_lang="en", max_uploads=args.lesson_batch)
    elif args.mode == "yt_sync_hi":
        run_yt_sync(work_dir, yt_lang="hi", max_uploads=args.lesson_batch)
    elif args.mode == "lessons":
        run_lessons_batch(args.lesson_batch, args.lang, work_dir)
    elif args.mode == "deep_dives":
        run_deep_dives_batch(
            args.short_batch,
            work_dir,
            yt_limit=max(1, args.short_batch),
            target_id=args.target_id,
            custom_title=args.custom_title,
            custom_focus=args.custom_focus,
            custom_type=args.custom_type,
        )
    elif args.mode == "shorts":
        run_shorts_batch(args.short_batch, args.lang, work_dir)
    else:
        run_lessons_batch(args.lesson_batch, args.lang, work_dir)
        print(f"[Autopilot v{ENGINE_VER}] Skipping generic book shorts — Butterfly Official YT is reserved for 121 Academy Lessons & Phase-2 Crash/Company Deep-Dives.", flush=True)


if __name__ == "__main__":
    main()

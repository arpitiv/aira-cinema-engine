"""
AIRA Cinema Engine v2.2 — Universal Dynamic & HuggingFace Vault Asset Harvester
Resolution priority:
  1. HuggingFace AI Media Asset Vault (HF_ASSET_VAULT_REPO -> vault_manifest.json):
     - Queries tagged AI Video B-Roll (.mp4 from Kaggle LTX-Video), Flux Backdrops (.jpg),
       and Original Royalty-Free BGM (.mp3 from Kaggle ACE-Step).
     - Semantic keyword + niche matching with per-video deduplication!
  2. Pexels 4K Portrait Stock API (if PEXELS_API_KEY env is set)
  3. ₹0 Dynamic AI Scene Art (Pollinations vertical 720x1280 dark cinematic artwork from bg_prompt)
  4. Bundled high-res dark cinema backdrops in assets/backdrops/ (guaranteed offline fallback)
"""

import hashlib
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Set

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKDROPS_DIR = ROOT_DIR / "assets" / "backdrops"
CACHE_DIR = ROOT_DIR / ".cache" / "assets"

_VAULT_MANIFEST_CACHE: Optional[Dict] = None


def _hf_headers() -> Dict[str, str]:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; AIRA-Cinema-Engine/2.2)"}
    tok = os.getenv("HF_TOKEN", "").strip()
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    return headers


def _is_valid_image(data: bytes) -> bool:
    if len(data) < 10000:
        return False
    return data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n" or data[:4] == b"RIFF"


def _is_valid_mp4(data: bytes) -> bool:
    return len(data) > 25000 and (b"ftyp" in data[:32])


def _is_valid_audio(data: bytes) -> bool:
    return len(data) > 20000 and (
        data[:3] == b"ID3" or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2") or data[:4] == b"RIFF"
    )


def _download_file(url: str, dest: Path, validator, headers: Optional[dict] = None, timeout: int = 24) -> bool:
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(
            url,
            headers=headers or {"User-Agent": "Mozilla/5.0 (compatible; AIRA-Cinema-Engine/2.2)"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        if not validator(data):
            return False
        dest.write_bytes(data)
        return True
    except Exception:
        return False


def load_hf_vault_manifest() -> Optional[Dict]:
    """Fetch and cache vault_manifest.json from HF_ASSET_VAULT_REPO if configured."""
    global _VAULT_MANIFEST_CACHE
    if _VAULT_MANIFEST_CACHE is not None:
        return _VAULT_MANIFEST_CACHE

    repo = os.getenv("HF_ASSET_VAULT_REPO", "").strip()
    if not repo:
        return None

    manifest_url = f"https://huggingface.co/datasets/{repo}/resolve/main/vault_manifest.json"
    try:
        req = urllib.request.Request(manifest_url, headers=_hf_headers())
        with urllib.request.urlopen(req, timeout=14) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            _VAULT_MANIFEST_CACHE = data
            print(f"[HF Vault] Loaded manifest: {len(data['items'])} total assets from {repo}", flush=True)
            return data
    except Exception as e:
        print(f"[HF Vault] Manifest not ready/reachable ({e}); using fallbacks", flush=True)
    return None


def _tokenize(text: str) -> Set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) >= 3}


def _score_vault_item(item: Dict, preset_id: str, prompt_tokens: Set[str], prefer_video: bool = True) -> float:
    score = 0.0
    if (item.get("niche") or "").lower() == preset_id.lower():
        score += 5.0
    item_tokens = _tokenize(" ".join(item.get("tags") or []) + " " + (item.get("prompt") or "") + " " + (item.get("mood") or ""))
    overlap = len(prompt_tokens & item_tokens)
    score += overlap * 2.2
    if prefer_video and item.get("type") == "video":
        score += 3.5
    return score


def fetch_hf_vault_media(
    preset_id: str,
    scene_idx: int,
    bg_prompt: str = "",
    used_ids: Optional[Set[str]] = None,
) -> Optional[Dict]:
    """Select and download the highest-scoring unused video or image from HF_ASSET_VAULT_REPO."""
    repo = os.getenv("HF_ASSET_VAULT_REPO", "").strip()
    if not repo:
        return None
    manifest = load_hf_vault_manifest()
    if not manifest:
        return None

    used = used_ids if used_ids is not None else set()
    allow_video = os.getenv("ALLOW_VAULT_VIDEO", "0").strip() == "1"
    allowed_types = ("video", "image") if allow_video else ("image",)
    candidates = [
        it for it in manifest.get("items", [])
        if it.get("type") in allowed_types and it.get("path") and it.get("id") not in used
    ]
    if not candidates:
        return None

    ptoks = _tokenize(bg_prompt)
    candidates.sort(key=lambda it: _score_vault_item(it, preset_id, ptoks, prefer_video=True), reverse=True)
    top = candidates[0]
    if _score_vault_item(top, preset_id, ptoks, prefer_video=False) < 2.0:
        # Still allow niche match or clean fallback if vault is young
        niche_matches = [c for c in candidates if (c.get("niche") or "").lower() == preset_id.lower()]
        if niche_matches:
            top = niche_matches[scene_idx % len(niche_matches)]
        else:
            return None

    rel_path = str(top["path"]).lstrip("/")
    url = f"https://huggingface.co/datasets/{repo}/resolve/main/{urllib.parse.quote(rel_path)}"
    ext = Path(rel_path).suffix or (".mp4" if top["type"] == "video" else ".jpg")
    slug = hashlib.sha1(rel_path.encode()).hexdigest()[:12]
    cached = CACHE_DIR / f"vault_{top['type']}_{slug}{ext}"

    validator = _is_valid_mp4 if top["type"] == "video" else _is_valid_image
    if cached.exists() and validator(cached.read_bytes()):
        used.add(top["id"])
        print(f"[HF Vault] Cache hit ({top['type']}): {top['id']} for scene {scene_idx + 1}", flush=True)
        return {"kind": top["type"], "path": cached, "uri": f"file://{cached.resolve()}", "vault_id": top["id"]}

    if _download_file(url, cached, validator=validator, headers=_hf_headers(), timeout=28):
        used.add(top["id"])
        print(f"[HF Vault] Pulled {top['type']}: {top['id']} for scene {scene_idx + 1}", flush=True)
        return {"kind": top["type"], "path": cached, "uri": f"file://{cached.resolve()}", "vault_id": top["id"]}
    return None


def resolve_vault_bgm(preset_id: str) -> Optional[Path]:
    """Pull an original ACE-Step royalty-free BGM track from HF Vault matching preset_id."""
    repo = os.getenv("HF_ASSET_VAULT_REPO", "").strip()
    if not repo:
        return None
    manifest = load_hf_vault_manifest()
    if not manifest:
        return None
    bgm_items = [
        it for it in manifest.get("items", [])
        if it.get("type") == "bgm" and it.get("path") and (it.get("niche") or "").lower() == preset_id.lower()
    ]
    if not bgm_items:
        return None
    chosen = bgm_items[0]
    rel_path = str(chosen["path"]).lstrip("/")
    url = f"https://huggingface.co/datasets/{repo}/resolve/main/{urllib.parse.quote(rel_path)}"
    slug = hashlib.sha1(rel_path.encode()).hexdigest()[:10]
    cached = CACHE_DIR / f"vault_bgm_{preset_id}_{slug}.mp3"
    if cached.exists() and cached.stat().st_size > 20000:
        return cached
    if _download_file(url, cached, validator=_is_valid_audio, headers=_hf_headers(), timeout=24):
        print(f"[HF Vault] Pulled original ACE-Step BGM: {chosen.get('id')}", flush=True)
        return cached
    return None


def fetch_pexels_backdrop(query: str) -> Optional[Path]:
    api_key = os.getenv("PEXELS_API_KEY", "").strip()
    if not api_key or not query:
        return None
    slug = hashlib.sha1(query.lower().encode()).hexdigest()[:12]
    cached = CACHE_DIR / f"pexels_{slug}.jpg"
    if cached.exists() and cached.stat().st_size > 10000:
        return cached
    try:
        q = urllib.parse.quote(f"{query} dark moody")
        url = f"https://api.pexels.com/v1/search?query={q}&orientation=portrait&per_page=3"
        req = urllib.request.Request(url, headers={"Authorization": api_key, "User-Agent": "AIRA-Cinema-Engine/2.2"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode())
        photos = data.get("photos") or []
        if not photos:
            return None
        img_url = photos[0].get("src", {}).get("large2x") or photos[0].get("src", {}).get("portrait")
        if img_url and _download_file(img_url, cached, validator=_is_valid_image):
            return cached
    except Exception:
        return None
    return None


def fetch_dynamic_ai_backdrop(prompt: str, scene_idx: int, visual_world: str = "noir_glass") -> Optional[Path]:
    """Generate a unique 720x1280 portrait backdrop via Pollinations (₹0, no API key)."""
    if not prompt or os.getenv("AIRA_DISABLE_DYNAMIC_ART", "").strip() == "1":
        return None
    if visual_world == "vox_paper":
        style_tail = "editorial vintage documentary photography, subtle grain, no text, no watermark, 9:16 vertical"
    elif visual_world == "visual_story":
        style_tail = "cinematic dark movie still, dramatic volumetric lighting, ultra detailed, no text, no watermark, 9:16 vertical"
    else:
        style_tail = "ultra dark moody cinema photography, dramatic rim lighting, no text, no watermark, 9:16 vertical"

    styled = f"{prompt}, {style_tail}"
    slug = hashlib.sha1(styled.lower().encode()).hexdigest()[:12]
    cached = CACHE_DIR / f"ai_{slug}.jpg"
    if cached.exists() and cached.stat().st_size > 10000:
        return cached
    seed = int(slug[:6], 16) % 99999 + scene_idx * 23
    enc = urllib.parse.quote(styled, safe="")
    url = f"https://image.pollinations.ai/prompt/{enc}?width=720&height=1280&nologo=true&seed={seed}&enhance=false"
    if _download_file(url, cached, validator=_is_valid_image, timeout=22):
        print(f"[Assets] Fresh AI scene art ready (scene {scene_idx + 1})", flush=True)
        return cached
    return None


def resolve_scene_media(
    scene_backdrop: str,
    default_list: list,
    scene_idx: int,
    bg_prompt: str = "",
    preset_id: str = "finance_noir",
    visual_world: str = "noir_glass",
    allow_dynamic_art: bool = True,
    used_vault_ids: Optional[Set[str]] = None,
) -> Dict:
    """Return {'kind': 'video'|'image', 'path': Path, 'uri': 'file://...'} for a scene."""
    # 1. HuggingFace Kaggle GPU AI Media Vault (moving MP4 B-roll or Flux JPG)
    hf = fetch_hf_vault_media(preset_id, scene_idx, bg_prompt=bg_prompt, used_ids=used_vault_ids)
    if hf:
        return hf

    # 2. Pexels stock API (if key set)
    query_text = bg_prompt or (scene_backdrop if scene_backdrop and not scene_backdrop.endswith((".jpg", ".png")) else "")
    if query_text:
        px = fetch_pexels_backdrop(query_text)
        if px:
            return {"kind": "image", "path": px, "uri": f"file://{px.resolve()}"}

    # 3. Fresh ₹0 Dynamic AI Scene Art
    if allow_dynamic_art and bg_prompt:
        ai_img = fetch_dynamic_ai_backdrop(bg_prompt, scene_idx, visual_world=visual_world)
        if ai_img:
            return {"kind": "image", "path": ai_img, "uri": f"file://{ai_img.resolve()}"}

    # 4. Exact bundled fallback
    if scene_backdrop:
        candidate = BACKDROPS_DIR / scene_backdrop
        if candidate.exists():
            return {"kind": "image", "path": candidate, "uri": f"file://{candidate.resolve()}"}
        candidate_jpg = BACKDROPS_DIR / f"{scene_backdrop}.jpg"
        if candidate_jpg.exists():
            return {"kind": "image", "path": candidate_jpg, "uri": f"file://{candidate_jpg.resolve()}"}

    fallback_name = default_list[scene_idx % len(default_list)] if default_list else "city_noir.jpg"
    fb = BACKDROPS_DIR / fallback_name
    if fb.exists():
        return {"kind": "image", "path": fb, "uri": f"file://{fb.resolve()}"}
    any_jpg = sorted(BACKDROPS_DIR.glob("*.jpg"))
    if any_jpg:
        return {"kind": "image", "path": any_jpg[0], "uri": f"file://{any_jpg[0].resolve()}"}
    return {"kind": "image", "path": None, "uri": ""}


def resolve_backdrop(*args, **kwargs) -> str:
    """Backward-compatible wrapper returning file:// URI."""
    return resolve_scene_media(*args, **kwargs).get("uri", "")

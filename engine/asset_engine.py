"""
AIRA Cinema Engine v2.0 — Universal Dynamic Visual Asset Harvester
Resolution priority:
  1. HuggingFace AI-Cinema Vault (HF_ASSET_VAULT_REPO env — ready for Kaggle T4 Flux/LTX-Video assets!)
  2. Pexels 4K Portrait Stock API (if PEXELS_API_KEY env is set)
  3. ₹0 Dynamic AI Scene Art (Pollinations vertical 720x1280 dark cinematic artwork from bg_prompt)
  4. Bundled high-res dark cinema backdrops in assets/backdrops/ (guaranteed offline fallback)
"""

import hashlib
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKDROPS_DIR = ROOT_DIR / "assets" / "backdrops"
CACHE_DIR = ROOT_DIR / ".cache" / "assets"


def _is_valid_image(data: bytes) -> bool:
    if len(data) < 10000:
        return False
    return data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n" or data[:4] == b"RIFF"


def _download_image(url: str, dest: Path, headers: Optional[dict] = None, timeout: int = 18) -> bool:
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(
            url,
            headers=headers or {"User-Agent": "Mozilla/5.0 (compatible; AIRA-Cinema-Engine/2.0)"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        if not _is_valid_image(data):
            return False
        dest.write_bytes(data)
        return True
    except Exception:
        return False


def fetch_hf_vault_backdrop(preset_id: str, scene_idx: int) -> Optional[Path]:
    """Pull pre-rendered Kaggle GPU artwork from HuggingFace Vault if HF_ASSET_VAULT_REPO is configured."""
    repo = os.getenv("HF_ASSET_VAULT_REPO", "").strip()
    if not repo:
        return None
    cached = CACHE_DIR / f"hf_{preset_id}_{scene_idx}.jpg"
    if cached.exists() and cached.stat().st_size > 10000:
        return cached
    url = f"https://huggingface.co/datasets/{repo}/resolve/main/backdrops/{preset_id}_{scene_idx % 6}.jpg"
    if _download_image(url, cached, timeout=14):
        print(f"[Assets] Loaded HF Vault backdrop for scene {scene_idx + 1}", flush=True)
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
        req = urllib.request.Request(url, headers={"Authorization": api_key, "User-Agent": "AIRA-Cinema-Engine/2.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode())
        photos = data.get("photos") or []
        if not photos:
            return None
        img_url = photos[0].get("src", {}).get("large2x") or photos[0].get("src", {}).get("portrait")
        if img_url and _download_image(img_url, cached):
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
    if _download_image(url, cached, timeout=22):
        print(f"[Assets] Fresh AI scene art ready (scene {scene_idx + 1})", flush=True)
        return cached
    return None


def resolve_backdrop(
    scene_backdrop: str,
    default_list: list,
    scene_idx: int,
    bg_prompt: str = "",
    preset_id: str = "finance_noir",
    visual_world: str = "noir_glass",
    allow_dynamic_art: bool = True,
) -> str:
    """Return an absolute file:// URI for a scene backdrop."""
    # 1. HuggingFace Kaggle GPU Asset Vault (if configured)
    hf = fetch_hf_vault_backdrop(preset_id, scene_idx)
    if hf:
        return f"file://{hf.resolve()}"

    # 2. Pexels stock API (if key set)
    query_text = bg_prompt or (scene_backdrop if scene_backdrop and not scene_backdrop.endswith((".jpg", ".png")) else "")
    if query_text:
        px = fetch_pexels_backdrop(query_text)
        if px:
            return f"file://{px.resolve()}"

    # 3. Fresh ₹0 Dynamic AI Scene Art
    if allow_dynamic_art and bg_prompt:
        ai_img = fetch_dynamic_ai_backdrop(bg_prompt, scene_idx, visual_world=visual_world)
        if ai_img:
            return f"file://{ai_img.resolve()}"

    # 4. Exact bundled fallback
    if scene_backdrop:
        candidate = BACKDROPS_DIR / scene_backdrop
        if candidate.exists():
            return f"file://{candidate.resolve()}"
        candidate_jpg = BACKDROPS_DIR / f"{scene_backdrop}.jpg"
        if candidate_jpg.exists():
            return f"file://{candidate_jpg.resolve()}"

    fallback_name = default_list[scene_idx % len(default_list)] if default_list else "city_noir.jpg"
    fb = BACKDROPS_DIR / fallback_name
    if fb.exists():
        return f"file://{fb.resolve()}"
    any_jpg = sorted(BACKDROPS_DIR.glob("*.jpg"))
    return f"file://{any_jpg[0].resolve()}" if any_jpg else ""

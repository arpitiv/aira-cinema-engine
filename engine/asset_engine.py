"""
AIRA Cinema Engine v1.0 — Hybrid Visual Asset Harvester
Resolution priority:
1. Bundled cinematic backdrops in assets/backdrops/ (guaranteed zero-latency offline fallback)
2. Optional Pexels API (PEXELS_API_KEY env) for fresh 4K vertical stock imagery
3. Optional HuggingFace AI-Cinema Asset Vault (HF_ASSET_VAULT_REPO env)
"""

import hashlib
import os
from pathlib import Path
from typing import Optional
import urllib.request
import json

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKDROPS_DIR = ROOT_DIR / "assets" / "backdrops"
CACHE_DIR = ROOT_DIR / ".cache" / "assets"


def _download(url: str, dest: Path, headers: Optional[dict] = None) -> bool:
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers=headers or {"User-Agent": "AIRA-Cinema-Engine/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            dest.write_bytes(resp.read())
        return dest.exists() and dest.stat().st_size > 8000
    except Exception:
        return False


def fetch_pexels_backdrop(query: str) -> Optional[Path]:
    api_key = os.getenv("PEXELS_API_KEY", "").strip()
    if not api_key or not query:
        return None
    slug = hashlib.sha1(query.lower().encode()).hexdigest()[:12]
    cached = CACHE_DIR / f"pexels_{slug}.jpg"
    if cached.exists() and cached.stat().st_size > 8000:
        return cached
    try:
        q = urllib.request.quote(f"{query} dark moody")
        url = f"https://api.pexels.com/v1/search?query={q}&orientation=portrait&per_page=3"
        req = urllib.request.Request(url, headers={"Authorization": api_key, "User-Agent": "AIRA-Cinema-Engine/1.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode())
        photos = data.get("photos") or []
        if not photos:
            return None
        img_url = photos[0].get("src", {}).get("large2x") or photos[0].get("src", {}).get("portrait")
        if img_url and _download(img_url, cached):
            return cached
    except Exception:
        return None
    return None


def resolve_backdrop(scene_backdrop: str, default_list: list, scene_idx: int) -> str:
    """Return an absolute file:// URI for a scene backdrop."""
    # 1. Exact bundled filename
    if scene_backdrop:
        candidate = BACKDROPS_DIR / scene_backdrop
        if candidate.exists():
            return f"file://{candidate.resolve()}"
        candidate_jpg = BACKDROPS_DIR / f"{scene_backdrop}.jpg"
        if candidate_jpg.exists():
            return f"file://{candidate_jpg.resolve()}"
        # 2. Try Pexels if query string and key available
        if " " in scene_backdrop or not scene_backdrop.endswith((".jpg", ".png")):
            px = fetch_pexels_backdrop(scene_backdrop)
            if px:
                return f"file://{px.resolve()}"

    # 3. Deterministic preset fallback rotation
    fallback_name = default_list[scene_idx % len(default_list)] if default_list else "city_noir.jpg"
    fb = BACKDROPS_DIR / fallback_name
    if fb.exists():
        return f"file://{fb.resolve()}"
    any_jpg = sorted(BACKDROPS_DIR.glob("*.jpg"))
    return f"file://{any_jpg[0].resolve()}" if any_jpg else ""

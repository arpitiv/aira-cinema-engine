"""
AIRA Cinema Engine v2.0 — Dual-Core Art Director & Generative Scene Coder
Turns ANY random topic (Finance, Psychology, Startup, History, News, JEE, Horror/Mythology Story)
into a fast-paced 5-6 scene storyboard with:
  - Auto-selected visual world (noir_glass, vox_paper, kinetic_bold, blueprint_grid, visual_story)
  - Auto-selected atmosphere FX (rain, embers, fog, gold_dust, grid_sparks, none)
  - 10 modular + generative scene types (story_shot, kinetic_slam, newspaper_cutout, split_vs,
    custom_svg, hook_3d, math_terminal, book_reveal, chart_crash, dossier_bars, golden_rule)
  - Dual-script narration (Roman Hinglish captions + pure Devanagari TTS for native pronunciation)
  - Multi-key GEMINI_API_KEYS rotation + automatic live model discovery
"""

import json
import re
import urllib.error
import urllib.request
from typing import Dict, List, Optional

from .key_pool import get_gemini_keys

MODELS = [
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
]

SYSTEM_PROMPT = """You are an award-winning Creative Director & Motion-Graphics Designer (Vox / MagnatesMedia / Johnny Harris / Netflix Shorts).
You NEVER make two videos look like the same template. You choose the best visual world, atmosphere, and scene mix for the exact topic.
Return ONLY valid raw JSON (no markdown fences, no commentary) matching this schema:

{
  "title": "Short punchy title",
  "preset": "finance_noir|dark_psych|startup_vox|cine_decode|exam_mastery|visual_story",
  "visual_world": "noir_glass|vox_paper|kinetic_bold|blueprint_grid|visual_story",
  "atmosphere": "gold_dust|rain|embers|fog|grid_sparks|none",
  "tag": "SHORT UPPERCASE HUD TAG",
  "language": "hi-IN|en-US",
  "written_analysis": {
    "summary": "3-4 sentence deep breakdown or story moral",
    "what_if_scenarios": [
      {"scenario": "What if X?", "outcome": "Exact consequence & insight"}
    ],
    "golden_rule": "1 crisp memorable takeaway",
    "cheat_sheet": ["Point 1", "Point 2", "Point 3"]
  },
  "scenes": [
    // ALWAYS generate 5 to 6 FAST-PACED scenes (~5-7 seconds each, 16-24 words per scene!).
    // Choose a VARIED mix from these scene types so the video NEVER feels repetitive:

    // 1. "story_shot" — Card-less full-screen AI cinema shot (BEST for stories, horror, mythology, cinema hooks!)
    {
      "type": "story_shot",
      "tag": "SCENE 01",
      "bg_prompt": "vivid 7-12 word cinematic 9:16 vertical scene description, dramatic lighting, no text",
      "backdrop": "thriller_corridor.jpg",
      "kicker": "MIDNIGHT • 1998",
      "headline": "HE OPENED THE LOCKED DOOR",
      "sfx": "boom|heartbeat|whoosh",
      "narration": "Crisp 1-2 sentence Roman Hinglish or English narration for captions.",
      "narration_tts": "If hi-IN: pure Devanagari phonetic script (e.g. रात के बारह बजे उसने दरवाज़ा खोला). If en-US: same as narration."
    },

    // 2. "kinetic_slam" — Card-less GIANT 3D typography slamming over full-screen dark B-roll (viral Reels style!)
    {
      "type": "kinetic_slam",
      "tag": "REALITY CHECK",
      "bg_prompt": "dark moody abstract cinematic shot",
      "backdrop": "city_noir.jpg",
      "kicker": "THE BRUTAL TRUTH",
      "big_words": ["90%", "LOSE", "HERE"],
      "sub_line": "Not because of strategy — because of size.",
      "sfx": "stamp",
      "narration": "...",
      "narration_tts": "..."
    },

    // 3. "newspaper_cutout" — Vox / Johnny Harris editorial clipping with animated yellow highlighter marker!
    {
      "type": "newspaper_cutout",
      "tag": "CASEFILE",
      "bg_prompt": "vintage archive desk spotlight moody",
      "backdrop": "noir_table.jpg",
      "paper_source": "THE DAILY ARCHIVE • VERIFIED",
      "headline": "THE HIDDEN CLAUSE NOBODY READ",
      "highlight_quote": "One single mistake doubled the loss overnight.",
      "body_note": "Data across 10,000 retail accounts confirms the exact same trap.",
      "sfx": "pop",
      "narration": "...",
      "narration_tts": "..."
    },

    // 4. "split_vs" — Dynamic Top vs Bottom live contrast screen
    {
      "type": "split_vs",
      "tag": "VS COMPARISON",
      "bg_prompt": "dramatic split light shadow contrast minimal",
      "backdrop": "cyan_cube.jpg",
      "top_label": "AMATEUR MOVE",
      "top_value": "50% RISK",
      "top_sub": "One bad day wipes months of profit",
      "bottom_label": "PRO SYSTEM",
      "bottom_value": "1% RISK",
      "bottom_sub": "Survives 10 losses in a row easily",
      "sfx": "ding",
      "narration": "...",
      "narration_tts": "..."
    },

    // 5. "custom_svg" — Bespoke topic-specific animated inline SVG diagram (draw-line stroke animation!)
    {
      "type": "custom_svg",
      "tag": "MECHANISM",
      "bg_prompt": "dark studio spotlight minimal",
      "backdrop": "trading_desk.jpg",
      "title": "THE EXPONENTIAL TRAP",
      "subtitle": "TOPIC-SPECIFIC DIAGRAM",
      "svg_markup": "<svg viewBox='0 0 560 320' xmlns='http://www.w3.org/2000/svg'>...clean animated <path class='draw-line'> + labels >= 14px...</svg>",
      "callout": "1 punchy takeaway line.",
      "sfx": "ding",
      "narration": "...",
      "narration_tts": "..."
    },

    // 6. Also available when relevant: "hook_3d", "math_terminal", "book_reveal", "chart_crash", "dossier_bars", "golden_rule"
  ]
}

STRICT RULES:
1. ROUTING:
   - If the topic is a STORY, HORROR, MYTHOLOGY, TRUE CRIME, MOTIVATION, or FICTION: set preset="visual_story", visual_world="visual_story", atmosphere="rain" (or "embers"/"fog"), and use mostly "story_shot" + "kinetic_slam" scenes (NO math tables or glass cards!).
   - If the topic is STARTUP, HISTORY, NEWS, or CASE STUDY: prefer visual_world="vox_paper" or "kinetic_bold" using "newspaper_cutout", "split_vs", "kinetic_slam", and "custom_svg".
   - If the topic is JEE, SCIENCE, TECH, or STUDY: prefer visual_world="blueprint_grid" using "custom_svg", "math_terminal", "split_vs", and "golden_rule".
   - If the topic is FINANCE, TRADING, or DARK PSYCHOLOGY: mix "kinetic_slam", "math_terminal", "custom_svg", "split_vs", "chart_crash", and "golden_rule" (NEVER repeat the same layout twice in one video!).
2. PACING: Generate 5 to 6 fast scenes. Total narration across ALL scenes MUST be 95–135 words (~34–45 seconds at brisk 1.16x delivery).
3. DUAL SCRIPT: ALWAYS provide BOTH "narration" (Roman Hinglish/English for screen captions) AND "narration_tts" (for hi-IN, write 100% pure Devanagari script including phonetic English words like पोर्टफोलियो, स्टॉप लॉस, मिस्ट्री — NEVER leave Latin words in hi-IN narration_tts).
4. UNIQUE VISUALS: Every single scene MUST have a unique, vivid "bg_prompt" (7-12 words, vertical cinema photography/art, no text).
5. SAFE SVG: In "custom_svg", never include <script> or external URLs; use clean dark-friendly high-contrast colors and class="draw-line" on main paths.
"""


def _extract_json(raw: str) -> Dict:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE | re.MULTILINE)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("No JSON object found in Gemini output")
    return json.loads(cleaned[start : end + 1])


def _discover_available_models(key: str) -> List[str]:
    url = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=50"
    req = urllib.request.Request(
        url,
        headers={"x-goog-api-key": key, "User-Agent": "AIRA-Cinema-Engine/2.0"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        found = []
        for m in data.get("models", []):
            name = m.get("name", "").replace("models/", "")
            if "generateContent" not in m.get("supportedGenerationMethods", []):
                continue
            low = name.lower()
            if any(skip in low for skip in ("image", "tts", "live", "audio", "transcribe", "embedding", "aqa", "robotics", "computer-use")):
                continue
            if "flash" in low or "hydrogen" in low or "helium" in low or "gemini" in low:
                found.append(name)
        found.sort(key=lambda n: (0 if "flash" in n.lower() else 1, n))
        return found[:6]
    except Exception:
        return []


def _call_gemini(model: str, key: str, payload: bytes) -> Dict:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": key,
            "User-Agent": "AIRA-Cinema-Engine/2.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=55) as resp:
        return json.loads(resp.read().decode("utf-8"))


def generate_storyboard(
    topic: str,
    preset: str = "auto",
    language: str = "hi-IN",
    api_key: Optional[str] = None,
) -> Dict:
    keys = get_gemini_keys(api_key)
    if not keys:
        raise RuntimeError("GEMINI_API_KEY (or GEMINI_API_KEYS) is required for live storyboard generation")

    preset_hint = (
        "AUTO-SELECT the best preset & visual_world for this exact topic!"
        if (not preset or preset.lower() == "auto")
        else f"Preferred preset: {preset} (you may still vary scene types and visual world creatively)."
    )

    user_prompt = (
        f"Topic: {topic}\n"
        f"{preset_hint}\n"
        f"Language: {language}\n"
        f"Create 5-6 fast-paced, high-retention scenes (95-135 total words). "
        f"Make this video visually unique and tailored to the topic — never repeat the same layout twice!"
    )

    payload = json.dumps({
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.72, "responseMimeType": "application/json"},
    }).encode("utf-8")

    errors: List[str] = []

    for ki, key in enumerate(keys):
        tried = set()

        def _try_list(model_list: List[str]) -> Optional[Dict]:
            for model in model_list:
                if model in tried:
                    continue
                tried.add(model)
                try:
                    print(f"[Director] Key#{ki + 1} trying {model}...", flush=True)
                    data = _call_gemini(model, key, payload)
                    text = data["candidates"][0]["content"]["parts"][0]["text"]
                    sb = _extract_json(text)
                    if preset and preset.lower() != "auto":
                        sb.setdefault("preset", preset)
                    else:
                        sb.setdefault("preset", "finance_noir")
                    sb.setdefault("language", language)
                    if not sb.get("scenes"):
                        raise ValueError("Storyboard returned 0 scenes")
                    print(
                        f"[Director] OK ({model} | world={sb.get('visual_world', 'auto')} | "
                        f"atmo={sb.get('atmosphere', 'auto')} | {len(sb['scenes'])} scenes)",
                        flush=True,
                    )
                    return sb
                except urllib.error.HTTPError as e:
                    body = ""
                    try:
                        body = e.read().decode("utf-8", errors="ignore")[:200]
                    except Exception:
                        pass
                    msg = f"Key#{ki + 1}/{model} -> HTTP {e.code}: {body or e.reason}"
                    print(f"[Director] {msg}", flush=True)
                    errors.append(msg)
                    if e.code in (401, 403):
                        break  # bad key, rotate immediately
                except Exception as e:
                    msg = f"Key#{ki + 1}/{model} -> {e}"
                    print(f"[Director] {msg}", flush=True)
                    errors.append(msg)
            return None

        res = _try_list(MODELS)
        if res is not None:
            return res

        discovered = _discover_available_models(key)
        if discovered:
            res = _try_list(discovered)
            if res is not None:
                return res

    raise RuntimeError("All Gemini keys/models failed:\n  " + "\n  ".join(errors))

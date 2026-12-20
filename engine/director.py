"""
AIRA Cinema Engine v2.1 — Dual-Core Art Director & Generative Scene Coder
Turns ANY random topic (Finance, Psychology, Startup, History, News, JEE, Horror/Mythology Story)
into a fast-paced 5-6 scene storyboard with:
  - Auto-selected visual world (noir_glass, vox_paper, kinetic_bold, blueprint_grid, visual_story)
  - Auto-selected atmosphere FX (rain, embers, fog, gold_dust, grid_sparks, none)
  - 13 modular + generative + Cinetic-native scene types (word_jump, word_morph, tri_strip,
    story_shot, kinetic_slam, newspaper_cutout, split_vs, custom_svg, hook_3d, math_terminal,
    book_reveal, chart_crash, dossier_bars, golden_rule)
  - Frame-accurate mask match-cut transitions (iris_wipe, ink_sweep, split_curtain, zoom_punch, ribbon_reveal, cut)
  - Post-generation sanitizer that prevents blank closer quotes & unwanted default trading chips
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

TRANSITION_CYCLE = ["cut", "ink_sweep", "split_curtain", "iris_wipe", "zoom_punch", "ribbon_reveal"]

SYSTEM_PROMPT = """You are an award-winning Creative Director & Motion-Graphics Designer (Cinetic / Apple Launch / Vox / MagnatesMedia / Johnny Harris).
You NEVER make two videos look like the same template. You choose the best visual world, atmosphere, transitions, and scene mix for the exact topic.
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
    // Every scene MUST include "transition_in": "cut|iris_wipe|ink_sweep|split_curtain|zoom_punch|ribbon_reveal".
    // Choose a VARIED mix from these scene types so the video NEVER feels repetitive:

    // 1. "word_jump" — Typewriter -> Spring Word Jump + Multi-Color Ink Splash Burst (HIGH-RETENTION HOOK!)
    {
      "type": "word_jump",
      "transition_in": "cut",
      "tag": "HOOK",
      "bg_prompt": "minimalist editorial studio light paper texture clean",
      "backdrop": "noir_table.jpg",
      "kicker": "THE SECRET MECHANISM",
      "prefix_text": "One rule makes profits",
      "jump_word": "EXPLODE",
      "sub_line": "And 90% of people miss it completely.",
      "ink_colors": ["#2563EB", "#F97316"],
      "sfx": "boom",
      "narration": "Crisp 1-2 sentence Roman Hinglish or English narration for captions.",
      "narration_tts": "If hi-IN: pure Devanagari phonetic script. If en-US: same as narration."
    },

    // 2. "word_morph" — Pinned-Baseline Slot Morph (anchor text stays fixed while accent word swaps with motion blur!)
    {
      "type": "word_morph",
      "transition_in": "split_curtain",
      "tag": "REFRAME",
      "bg_prompt": "sleek dark gradient abstract studio lighting minimal",
      "backdrop": "cyan_cube.jpg",
      "kicker": "SHIFT YOUR LENS",
      "pinned_prefix": "Success is not",
      "morph_words": ["LUCK", "HYPE", "SYSTEMS"],
      "pinned_suffix": "",
      "sub_line": "Repeatable systems beat one-time luck every single time.",
      "sfx": "pop",
      "narration": "...",
      "narration_tts": "..."
    },

    // 3. "tri_strip" — 3-Panel Beat-Synced Vertical Split Strip + Live Audio Waveform Bar
    {
      "type": "tri_strip",
      "transition_in": "ribbon_reveal",
      "tag": "3 PILLARS",
      "bg_prompt": "cinematic wide dark studio bokeh lights",
      "backdrop": "city_noir.jpg",
      "kicker": "THE 3 REVENUE ENGINES",
      "headline": "HOW THE MACHINE PRINTS CASH",
      "panels": [
        {"label": "COMMISSION", "stat": "25%", "sub": "From every restaurant order", "tone": "accent"},
        {"label": "ADS", "stat": "₹1,200Cr", "sub": "Sponsored top listings", "tone": "secondary"},
        {"label": "PLATFORM FEE", "stat": "₹10", "sub": "Pure high-margin cash", "tone": "danger"}
      ],
      "show_waveform": true,
      "sfx": "stamp",
      "narration": "...",
      "narration_tts": "..."
    },

    // 4. "story_shot" — Card-less full-screen AI cinema shot (BEST for stories, horror, mythology, cinema hooks!)
    {
      "type": "story_shot",
      "transition_in": "iris_wipe",
      "tag": "SCENE 01",
      "bg_prompt": "vivid 7-12 word cinematic 9:16 vertical scene description, dramatic lighting, no text",
      "backdrop": "thriller_corridor.jpg",
      "kicker": "MIDNIGHT • 1998",
      "headline": "HE OPENED THE LOCKED DOOR",
      "sfx": "boom",
      "narration": "...",
      "narration_tts": "..."
    },

    // 5. "kinetic_slam" — Card-less GIANT 3D typography slamming over full-screen B-roll
    {
      "type": "kinetic_slam",
      "transition_in": "zoom_punch",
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

    // 6. "newspaper_cutout" — Vox / Johnny Harris editorial clipping with animated yellow highlighter marker!
    {
      "type": "newspaper_cutout",
      "transition_in": "ink_sweep",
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

    // 7. "split_vs" — Dynamic Top vs Bottom live contrast screen
    {
      "type": "split_vs",
      "transition_in": "split_curtain",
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

    // 8. "custom_svg" — Bespoke topic-specific animated inline SVG diagram (orbits, cash flows, physics curves, draw-line stroke!)
    {
      "type": "custom_svg",
      "transition_in": "iris_wipe",
      "tag": "MECHANISM",
      "bg_prompt": "dark studio spotlight minimal",
      "backdrop": "trading_desk.jpg",
      "title": "THE TILTED ORBIT MECHANISM",
      "subtitle": "TOPIC-SPECIFIC ANIMATED DIAGRAM",
      "svg_markup": "<svg viewBox='0 0 560 320' xmlns='http://www.w3.org/2000/svg'>...clean bright strokes on dark canvas, class='draw-line' on main paths, crisp labels >= 15px, #F8FAFC / #38BDF8 / #FACC15 colors...</svg>",
      "callout": "1 punchy takeaway line.",
      "sfx": "ding",
      "narration": "...",
      "narration_tts": "..."
    },

    // 9. "golden_rule" — Clean high-impact closer (ALWAYS include rule_quote! ONLY include prob_chips for trading/probability topics!)
    {
      "type": "golden_rule",
      "transition_in": "iris_wipe",
      "tag": "TAKEAWAY",
      "bg_prompt": "minimalist dark luxury spotlight clean",
      "backdrop": "noir_table.jpg",
      "banner_head": "KEY INSIGHT",
      "banner_text": "Short 1-line summary of the core edge.",
      "rule_kicker": "★ GOLDEN RULE",
      "rule_quote": "Never confuse high revenue with real unit profitability.",
      "cta_pill": "Save & Share ↓",
      "sfx": "chime",
      "narration": "...",
      "narration_tts": "..."
    }
    // Also available when relevant: "hook_3d", "math_terminal", "book_reveal", "chart_crash", "dossier_bars"
  ]
}

STRICT RULES:
1. ROUTING:
   - STORY / HORROR / MYTHOLOGY / TRUE CRIME / FICTION: preset="visual_story", visual_world="visual_story", atmosphere="rain" (or "embers"/"fog"), use mostly "story_shot", "word_jump", "kinetic_slam".
   - STARTUP / BUSINESS / HISTORY / NEWS / CASE STUDY: prefer visual_world="vox_paper" or "kinetic_bold", mixing "word_jump", "newspaper_cutout", "tri_strip", "word_morph", "split_vs", "custom_svg", and "golden_rule".
   - JEE / SCIENCE / TECH / EXPLAINER: prefer visual_world="blueprint_grid" or "noir_glass", using "word_jump", "custom_svg" (with clean orbits/curves/vectors), "word_morph", "tri_strip", and "golden_rule".
   - FINANCE / TRADING / PSYCHOLOGY: mix "word_jump", "word_morph", "math_terminal", "custom_svg", "split_vs", "chart_crash", "tri_strip", and "golden_rule".
2. VARIETY: NEVER repeat the same scene type back-to-back, and vary "transition_in" across scenes.
3. PACING: Generate 5 to 6 fast scenes. Total narration across ALL scenes MUST be 95–135 words (~34–45 seconds at brisk 1.16x delivery).
4. DUAL SCRIPT: ALWAYS provide BOTH "narration" (Roman Hinglish/English for screen captions) AND "narration_tts" (for hi-IN, write 100% pure Devanagari script including phonetic English words — NEVER leave Latin words in hi-IN narration_tts).
5. GOLDEN RULE INTEGRITY: If using "golden_rule", ALWAYS populate "rule_quote" with a crisp non-empty sentence. Omit "prob_chips" unless the topic is specifically about trading win/loss probabilities.
6. SAFE HIGH-CONTRAST SVG: In "custom_svg", never include <script> or external URLs; always draw on dark-card-friendly bright colors (#F8FAFC, #FACC15, #38BDF8, #10B981, #F97316) with class="draw-line" on primary paths and readable labels (>= 15px).
"""


def _extract_json(raw: str) -> Dict:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE | re.MULTILINE)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("No JSON object found in Gemini output")
    return json.loads(cleaned[start : end + 1])


def sanitize_storyboard(sb: Dict) -> Dict:
    """Guarantees zero blank golden_rule boxes, valid transitions, and safe defaults."""
    scenes = sb.get("scenes") or []
    wa_rule = (sb.get("written_analysis") or {}).get("golden_rule", "")
    title = sb.get("title", "AIRA Cinema")

    for idx, sc in enumerate(scenes):
        if not sc.get("transition_in"):
            sc["transition_in"] = "cut" if idx == 0 else TRANSITION_CYCLE[idx % len(TRANSITION_CYCLE)]
        stype = sc.get("type", "")
        if stype == "golden_rule":
            if not str(sc.get("rule_quote") or "").strip():
                sc["rule_quote"] = (
                    sc.get("headline")
                    or sc.get("callout")
                    or sc.get("banner_text")
                    or wa_rule
                    or title
                )
        elif stype == "word_jump":
            if not str(sc.get("jump_word") or "").strip():
                words = str(sc.get("headline") or title).split()
                sc["jump_word"] = words[-1].upper() if words else "IMPACT"
                if not sc.get("prefix_text") and len(words) > 1:
                    sc["prefix_text"] = " ".join(words[:-1])
        elif stype == "word_morph":
            if not sc.get("morph_words"):
                sc["morph_words"] = ["MYTH", "REALITY"]
    return sb


def _discover_available_models(key: str) -> List[str]:
    url = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=50"
    req = urllib.request.Request(
        url,
        headers={"x-goog-api-key": key, "User-Agent": "AIRA-Cinema-Engine/2.1"},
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
            "User-Agent": "AIRA-Cinema-Engine/2.1",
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
        f"Use varied transition_in mask match-cuts and include Cinetic-style motion scenes "
        f"(like word_jump, word_morph, or tri_strip) where they elevate the story."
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
                    sb = sanitize_storyboard(sb)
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
                        break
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

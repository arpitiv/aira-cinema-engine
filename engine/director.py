"""
AIRA Cinema Engine v2.6.1 — Universal Art Director & Random-Topic Creative DNA Engine
Turns ANY random topic (Finance, Psychology, Startup, History, Science, Books, India Stories, Dark Facts)
into a unique, non-repetitive 5-6 scene 30fps motion-graphics video using:
  - 8 distinct visual worlds (noir_glass, vox_paper, kinetic_bold, blueprint_grid,
    visual_story, aurora_launch, academy_dark, book_library)
  - 24 paid-grade modular + generative scene types (including orb_reveal, stat_counter,
    visual_metaphor, brain_trap, checklist_steps, book_reveal, candle_replay, word_jump,
    word_morph, tri_strip, story_shot, kinetic_slam, newspaper_cutout, split_vs, custom_svg, golden_rule)
  - Anti-Repetition Creative DNA injection (from engine/topic_forge.py) so NO TWO videos ever look the same
  - Frame-accurate mask match-cut transitions + post-generation sanitizer
  - Dual-script narration (Roman Hinglish captions + pure Devanagari TTS for native pronunciation)
  - Multi-key GEMINI_API_KEYS rotation + automatic live model discovery
"""

import json
import re
import urllib.error
import urllib.request
from typing import Dict, List, Optional

from .key_pool import get_gemini_keys
from .topic_forge import apply_dna_to_storyboard, build_creative_dna

MODELS = [
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
]

TRANSITION_CYCLE = ["cut", "ink_sweep", "split_curtain", "iris_wipe", "zoom_punch", "ribbon_reveal"]

SYSTEM_PROMPT = """You are an award-winning Creative Director & Motion-Graphics Designer (Apple Launch / Cinetic / Vox / MagnatesMedia / Johnny Harris).
You NEVER make two videos look like the same template. You follow the exact Creative DNA Mandate provided in the user prompt (visual world, scene archetype sequence, atmosphere, and transitions) while crafting razor-sharp, high-retention visual storytelling.
Return ONLY valid raw JSON (no markdown fences, no commentary) matching this schema:

{
  "title": "Short punchy title",
  "preset": "finance_noir|dark_psych|startup_vox|cine_decode|exam_mastery|silicon_launch|butterfly_academy|book_wisdom|psych_trap|sebi_reality|visual_story",
  "visual_world": "noir_glass|vox_paper|kinetic_bold|blueprint_grid|visual_story|aurora_launch|academy_dark|book_library",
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
    // ALWAYS generate 5 to 6 FAST-PACED scenes (~5-7 seconds each, 16-24 words per scene).
    // Follow the Creative DNA scene_sequence strictly when provided!
    // Every scene MUST include: "type", "transition_in", "tag", "bg_prompt", "backdrop", "sfx", "narration", "narration_tts".

    // 1. "word_jump" — Typewriter -> Spring Word Jump + Multi-Color Ink Splash Burst
    {
      "type": "word_jump", "transition_in": "cut", "tag": "HOOK",
      "bg_prompt": "minimalist editorial studio light texture clean", "backdrop": "noir_table.jpg",
      "kicker": "THE SECRET MECHANISM", "prefix_text": "One rule makes profits",
      "jump_word": "EXPLODE", "sub_line": "And 90% of people miss it completely.",
      "ink_colors": ["#2563EB", "#F97316"], "sfx": "boom",
      "narration": "...", "narration_tts": "..."
    },

    // 2. "word_morph" — Pinned-Baseline Slot Morph
    {
      "type": "word_morph", "transition_in": "split_curtain", "tag": "REFRAME",
      "bg_prompt": "sleek dark gradient abstract studio lighting minimal", "backdrop": "cyan_cube.jpg",
      "kicker": "SHIFT YOUR LENS", "pinned_prefix": "Success is not",
      "morph_words": ["LUCK", "HYPE", "SYSTEMS"], "pinned_suffix": "",
      "sub_line": "Repeatable systems beat one-time luck every single time.", "sfx": "pop",
      "narration": "...", "narration_tts": "..."
    },

    // 3. "tri_strip" — 3-Panel Beat-Synced Vertical Split Strip
    {
      "type": "tri_strip", "transition_in": "ribbon_reveal", "tag": "3 PILLARS",
      "bg_prompt": "cinematic wide dark studio bokeh lights", "backdrop": "city_noir.jpg",
      "kicker": "THE 3 ENGINES", "headline": "HOW THE MACHINE WORKS",
      "panels": [
        {"label": "PILLAR 1", "stat": "25%", "sub": "Short crisp caption", "tone": "accent"},
        {"label": "PILLAR 2", "stat": "10X", "sub": "Short crisp caption", "tone": "secondary"},
        {"label": "PILLAR 3", "stat": "₹0", "sub": "Short crisp caption", "tone": "danger"}
      ],
      "show_waveform": true, "sfx": "stamp",
      "narration": "...", "narration_tts": "..."
    },

    // 4. "orb_reveal" — Apple-Style Glowing Gradient Orb + Minimal Statement
    {
      "type": "orb_reveal", "transition_in": "cut", "tag": "REVEAL",
      "bg_prompt": "deep midnight minimal aurora backdrop", "backdrop": "cyan_cube.jpg",
      "kicker": "INTRODUCING THE TRUTH", "orb_symbol": "◈", "headline": "WHY YOUR BRAIN",
      "accent_word": "LIES", "subtitle": "One hidden bias runs 80% of daily choices.",
      "sfx": "chime", "narration": "...", "narration_tts": "..."
    },

    // 5. "stat_counter" — Giant Animated Ring + Number Roll-Up
    {
      "type": "stat_counter", "transition_in": "zoom_punch", "tag": "HARD DATA",
      "bg_prompt": "dark studio data spotlight minimal", "backdrop": "trading_desk.jpg",
      "kicker": "VERIFIED STATISTIC", "prefix": "", "start_val": 0, "end_val": 87.7, "suffix": "%",
      "ring_pct": 88, "tone": "danger", "title": "PEOPLE FALL FOR THIS TRAP",
      "subtitle": "Measured across millions of real decisions.", "sfx": "boom",
      "narration": "...", "narration_tts": "..."
    },

    // 6. "visual_metaphor" — Animated SVG Visual Metaphor ("pie_split"|"loss_scale"|"compounding_curve"|"risk_shield")
    {
      "type": "visual_metaphor", "transition_in": "iris_wipe", "tag": "VISUAL MODEL",
      "bg_prompt": "clean minimal dark studio surface", "backdrop": "obsidian_chess.jpg",
      "metaphor": "compounding_curve", "kicker": "THE HIDDEN CURVE",
      "headline": "SILENT FOR YEARS, THEN VERTICAL",
      "callout": "Most people quit 3 months before the curve bends.", "sfx": "chime",
      "narration": "...", "narration_tts": "..."
    },

    // 7. "brain_trap" — Psychology Trap Card (What Brain Feels vs What Reality Says)
    {
      "type": "brain_trap", "transition_in": "ink_sweep", "tag": "MIND TRAP",
      "bg_prompt": "moody psychological shadow studio", "backdrop": "thriller_corridor.jpg",
      "bias_badge": "COGNITIVE BIAS", "headline": "THE SUNK COST LOOP",
      "feel_label": "WHAT YOUR BRAIN FEELS", "feel_text": "I already invested too much to stop now.",
      "feel_sub": "Emotional attachment blinds rational exits.",
      "math_label": "WHAT REALITY SAYS", "math_text": "Past costs are gone forever. Only future odds count.",
      "math_sub": "Ask: Would I start this fresh today?", "sfx": "heartbeat",
      "narration": "...", "narration_tts": "..."
    },

    // 8. "checklist_steps" — Crisp Animated 3-Step Action Playbook
    {
      "type": "checklist_steps", "transition_in": "ribbon_reveal", "tag": "PLAYBOOK",
      "bg_prompt": "clean minimal dark desk aesthetic", "backdrop": "noir_table.jpg",
      "title": "HOW TO BEAT IT TODAY", "subtitle": "3-STEP DAILY PROTOCOL",
      "items": [
        {"title": "Step 1 Action", "sub": "Crisp 1-line execution rule"},
        {"title": "Step 2 Action", "sub": "Crisp 1-line execution rule"},
        {"title": "Step 3 Action", "sub": "Crisp 1-line execution rule"}
      ],
      "sfx": "pop", "narration": "...", "narration_tts": "..."
    },

    // 9. "book_reveal" — Timeless Book / Masterclass Principle Card
    {
      "type": "book_reveal", "transition_in": "cut", "tag": "BOOK WISDOM",
      "bg_prompt": "warm library dark wood spotlight", "backdrop": "obsidian_chess.jpg",
      "kicker": "BOOK BREAKDOWN", "book_title": "ATOMIC HABITS", "author": "JAMES CLEAR",
      "concept_label": "CORE PRINCIPLE",
      "concept_text": "You do not rise to the level of your goals; you fall to the level of your systems.",
      "sfx": "chime", "narration": "...", "narration_tts": "..."
    },

    // 10. "story_shot" — Card-less Full-Screen Cinema Shot
    {
      "type": "story_shot", "transition_in": "iris_wipe", "tag": "SCENE 01",
      "bg_prompt": "vivid 7-12 word cinematic 9:16 vertical scene description, dramatic lighting, no text",
      "backdrop": "thriller_corridor.jpg", "kicker": "MIDNIGHT • 1998",
      "headline": "ONE TINY ERROR CHANGED EVERYTHING", "sfx": "boom",
      "narration": "...", "narration_tts": "..."
    },

    // 11. "kinetic_slam" — Card-less GIANT 3D Typography Slam
    {
      "type": "kinetic_slam", "transition_in": "zoom_punch", "tag": "REALITY CHECK",
      "bg_prompt": "dark moody abstract cinematic shot", "backdrop": "city_noir.jpg",
      "kicker": "THE BRUTAL TRUTH", "big_words": ["ZERO", "MERCY", "MATH"],
      "sub_line": "Systems always beat raw willpower.", "sfx": "stamp",
      "narration": "...", "narration_tts": "..."
    },

    // 12. "newspaper_cutout" — Vox / Johnny Harris Editorial Clipping + Highlighter
    {
      "type": "newspaper_cutout", "transition_in": "ink_sweep", "tag": "CASEFILE",
      "bg_prompt": "vintage archive desk spotlight moody", "backdrop": "noir_table.jpg",
      "paper_source": "THE DAILY ARCHIVE • VERIFIED",
      "headline": "THE HIDDEN CLAUSE NOBODY READ",
      "highlight_quote": "One single line quietly doubled the cost overnight.",
      "body_note": "Verified records confirm how the mechanism works.", "sfx": "pop",
      "narration": "...", "narration_tts": "..."
    },

    // 13. "split_vs" — Dynamic Top vs Bottom Contrast Screen
    {
      "type": "split_vs", "transition_in": "split_curtain", "tag": "VS CONTRAST",
      "bg_prompt": "dramatic split light shadow contrast minimal", "backdrop": "cyan_cube.jpg",
      "top_label": "WHAT MOST DO", "top_value": "REACT", "top_sub": "Driven by impulse and noise",
      "bottom_label": "WHAT PROS DO", "bottom_value": "DESIGN", "bottom_sub": "Driven by repeatable rules",
      "sfx": "ding", "narration": "...", "narration_tts": "..."
    },

    // 14. "custom_svg" — Bespoke Topic-Specific Animated Inline SVG Diagram
    {
      "type": "custom_svg", "transition_in": "iris_wipe", "tag": "MECHANISM",
      "bg_prompt": "dark studio spotlight minimal", "backdrop": "trading_desk.jpg",
      "title": "HOW THE ENGINE WORKS", "subtitle": "TOPIC-SPECIFIC DIAGRAM",
      "svg_markup": "<svg viewBox='0 0 560 320' xmlns='http://www.w3.org/2000/svg'>...clean bright strokes (#F8FAFC, #38BDF8, #FACC15, #10B981), class='draw-line' on primary paths, labels >= 15px...</svg>",
      "callout": "1 punchy takeaway line.", "sfx": "ding",
      "narration": "...", "narration_tts": "..."
    },

    // 15. "golden_rule" — Clean High-Impact Closer
    {
      "type": "golden_rule", "transition_in": "iris_wipe", "tag": "TAKEAWAY",
      "bg_prompt": "minimalist dark luxury spotlight clean", "backdrop": "noir_table.jpg",
      "banner_head": "KEY INSIGHT", "banner_text": "Short 1-line summary of the core edge.",
      "rule_kicker": "★ GOLDEN RULE", "rule_quote": "Crisp memorable final rule.",
      "cta_pill": "Save & Share ↓", "sfx": "chime",
      "narration": "...", "narration_tts": "..."
    }
    // Also available when specifically relevant: "candle_replay", "lesson_chapter", "hook_3d", "math_terminal", "chart_crash", "dossier_bars"
  ]
}

STRICT RULES:
1. FOLLOW CREATIVE DNA: When the user prompt gives a Creative DNA Mandate (visual_world, atmosphere, scene_sequence, metaphor_variant), follow that EXACT scene_sequence so consecutive videos are 100% visually unique.
2. VARIETY: NEVER repeat the same scene type back-to-back, and vary "transition_in" across scenes.
3. ZERO-JARGON MATH CLARITY (MANDATORY FOR FINANCE/TRADING): Whenever a topic involves math, ratios, percentages, Greeks, tax, or charts, explain it from ABSOLUTE ZERO like teaching a smart Class 10 student — use ONE concrete small Indian ₹ example (like ₹10,000 capital or ₹100 chai-shop sales), show MAX 1 simple equation per scene, and clearly contrast the right habit vs the #1 beginner trap.
4. PACING: Generate 5 to 6 fast scenes. Total narration across ALL scenes MUST be 95-135 words (~34-46 seconds at brisk documentary delivery).
4. DUAL SCRIPT: ALWAYS provide BOTH "narration" (Roman Hinglish/English for screen captions) AND "narration_tts" (for hi-IN, write 100% pure Devanagari script including phonetic English words — NEVER leave Latin words in hi-IN narration_tts).
5. INTEGRITY: Never leave headlines, rule_quote, stat_value, or checklist items blank. Omit "prob_chips" unless the topic is specifically about trading win/loss probabilities.
6. SAFE HIGH-CONTRAST SVG: In "custom_svg", never include <script> or external URLs; use bright high-contrast strokes (#F8FAFC, #FACC15, #38BDF8, #10B981, #F97316) with class="draw-line" and readable labels (>= 15px).
"""


def _extract_json(raw: str) -> Dict:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE | re.MULTILINE)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("No JSON object found in Gemini output")
    return json.loads(cleaned[start : end + 1])


def sanitize_storyboard(sb: Dict) -> Dict:
    """Guarantees zero blank boxes, valid transitions, and safe defaults across all 24 scene types."""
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
        elif stype == "stat_counter":
            if sc.get("end_val") is None:
                raw_v = str(sc.get("stat_value") or "88").replace(",", "").strip()
                try:
                    sc["end_val"] = float(raw_v)
                except ValueError:
                    sc["end_val"] = 88
            if not sc.get("prefix") and sc.get("stat_prefix"):
                sc["prefix"] = sc["stat_prefix"]
            if not sc.get("suffix") and sc.get("stat_suffix"):
                sc["suffix"] = sc["stat_suffix"]
            if not sc.get("title"):
                sc["title"] = sc.get("headline") or title
            if not sc.get("subtitle") and sc.get("sub_line"):
                sc["subtitle"] = sc["sub_line"]
            if sc.get("ring_pct") is None and sc.get("bar_pct") is not None:
                sc["ring_pct"] = sc["bar_pct"]
        elif stype == "visual_metaphor":
            m = (sc.get("metaphor") or sc.get("variant") or "compounding_curve").lower()
            sc["metaphor"] = m if m in ("pie_split", "loss_scale", "compounding_curve", "risk_shield") else "compounding_curve"
            if not str(sc.get("headline") or "").strip():
                sc["headline"] = title
        elif stype == "brain_trap":
            sc["headline"] = sc.get("headline") or sc.get("trap_name") or title
            sc["bias_badge"] = sc.get("bias_badge") or sc.get("kicker") or "PSYCHOLOGY TRAP"
            sc["feel_text"] = sc.get("feel_text") or sc.get("trap_text") or "Emotional impulse hits first."
            sc["feel_sub"] = sc.get("feel_sub") or sc.get("trigger_text") or ""
            sc["math_text"] = sc.get("math_text") or sc.get("fix_text") or "Pause and follow your written rule."
        elif stype == "checklist_steps":
            sc["title"] = sc.get("title") or sc.get("headline") or "ACTION CHECKLIST"
            sc["subtitle"] = sc.get("subtitle") or sc.get("kicker") or "3-STEP PROTOCOL"
            items = sc.get("items") or []
            if not items:
                items = [
                    {"title": "Spot the Pattern", "sub": "Notice the trigger before acting."},
                    {"title": "Apply the Rule", "sub": "Use simple math over impulse."},
                    {"title": "Repeat Daily", "sub": "Consistency beats intensity."},
                ]
            else:
                for it in items:
                    if not it.get("sub") and it.get("detail"):
                        it["sub"] = it["detail"]
            sc["items"] = items
        elif stype == "book_reveal":
            sc["concept_text"] = sc.get("concept_text") or sc.get("quote") or sc.get("headline") or title
        elif stype == "orb_reveal":
            if not str(sc.get("headline") or "").strip():
                sc["headline"] = title
            if not sc.get("subtitle") and sc.get("sub_line"):
                sc["subtitle"] = sc["sub_line"]
    return sb


def _discover_available_models(key: str) -> List[str]:
    url = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=50"
    req = urllib.request.Request(
        url,
        headers={"x-goog-api-key": key, "User-Agent": "AIRA-Cinema-Engine/2.6.1"},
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
            "User-Agent": "AIRA-Cinema-Engine/2.6.1",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=55) as resp:
        return json.loads(resp.read().decode("utf-8"))



def _refine_butterfly_clarity(sb: dict, model: str, key: str, language: str) -> dict:
    """Pass-2 Feynman / Beginner Clarity Critic for Butterfly Academy lessons (graceful fallback to Pass 1)."""
    try:
        is_hi = language.lower().startswith("hi")
        lang_note = (
            "STRICT HINDI/HINGLISH: Update BOTH `narration` (natural Roman Hinglish for captions) AND `narration_tts` (100% pure Devanagari Hindi for native voice)."
            if is_hi
            else "STRICT 100% ENGLISH ONLY: Update BOTH `narration` AND `narration_tts` to identical, crystal-clear warm English. ZERO Hindi words, ZERO Hinglish, ZERO Devanagari script anywhere."
        )
        critic_prompt = (
            "You are a Master Finance Educator & Clarity Critic (Feynman Technique) reviewing a 60-second Butterfly Academy lesson storyboard JSON.\n"
            "Polish ONLY the spoken narration (`narration` / `voiceover` / `text`) and on-screen headlines so that a 16-year-old beginner understands it on the FIRST watch:\n"
            "1. Eliminate any unexplained finance jargon — explain every term with a simple everyday Indian example (Rs 500, chai, SIP, Nifty, monthly pocket money/salary).\n"
            "2. Enforce a crisp 4-beat teaching arc: Hook -> 1 Core Concept -> 1 Real Rupee Example -> 1 Memorable Takeaway.\n"
            "3. Keep spoken sentences short (10-16 words), warm, and conversational with natural pause rhythm (use commas/periods before key numbers).\n"
            "4. Keep the EXACT same JSON structure, keys, scene count, and visual types — do NOT drop scenes or change keys.\n"
            f"5. {lang_note}\n"
            "Return ONLY the polished JSON object, no markdown fences.\n\n"
            "STORYBOARD JSON:\n" + json.dumps(sb, ensure_ascii=False)
        )
        critic_payload = {
            "contents": [{"role": "user", "parts": [{"text": critic_prompt}]}],
            "generationConfig": {"temperature": 0.35, "responseMimeType": "application/json"},
        }
        cdata = _call_gemini(model, key, json.dumps(critic_payload).encode("utf-8"))
        ctext = cdata["candidates"][0]["content"]["parts"][0]["text"]
        refined = _extract_json(ctext)
        if isinstance(refined, dict) and isinstance(refined.get("scenes"), list) and len(refined["scenes"]) >= max(2, len(sb["scenes"]) - 1):
            refined["preset"] = sb.get("preset", "butterfly_academy")
            refined["language"] = sb.get("language", language)
            print(f"[Director] Pass-2 Clarity Critic refined Butterfly lesson ({len(refined['scenes'])} scenes)", flush=True)
            return refined
    except Exception as e:
        print(f"[Director] Pass-2 Clarity Critic skipped (using Pass-1): {e}", flush=True)
    return sb

def generate_storyboard(
    topic: str,
    preset: str = "auto",
    language: str = "hi-IN",
    api_key: Optional[str] = None,
    dna: Optional[Dict] = None,
    category: str = "any",
    variety_seed: Optional[str] = None,
) -> Dict:
    keys = get_gemini_keys(api_key)
    if not keys:
        raise RuntimeError("GEMINI_API_KEY (or GEMINI_API_KEYS) is required for live storyboard generation")

    if dna is None:
        dna = build_creative_dna(topic=topic, preset=preset, category=category, seed=variety_seed)

    seq_str = " -> ".join(dna["scene_sequence"])
    trans_str = ", ".join(dna["transitions"])

    if preset == "butterfly_academy" or dna.get("preset") == "butterfly_academy":
        is_hi_lang = language.lower().startswith("hi")
        if is_hi_lang:
            lang_mandate = (
                "- STRICT HINDI/HINGLISH LANGUAGE LOCK: Write natural conversational Indian Hinglish (Latin script) in `narration` for clean on-screen captions, AND 100% pure Devanagari Hindi in `narration_tts` for crystal-clear native Hindi TTS. "
                "Close cleanly with: 'Ye lesson English aur Hindi dono me, aur live practice ke saath, free on Butterfly.'\n"
            )
        else:
            lang_mandate = (
                "- STRICT 100% ENGLISH-ONLY LANGUAGE LOCK (MANDATORY): Write 100% pure, natural English in EVERY field (`title`, `headline`, `narration`, `narration_tts`). "
                "ZERO Hindi words, ZERO Hinglish, ZERO Devanagari script anywhere! Make `narration_tts` identical clean English to `narration`. "
                "Close cleanly with: 'Learn this in English or Hindi, and practice live, free on Butterfly.'\n"
            )
        user_prompt = (
            f"Topic: {topic}\n"
            f"Language: {language}\n"
            f"BUTTERFLY ACADEMY v2.9.6 PURE-WHITE APPLE EDITORIAL MASTERCLASS MANDATE (OVERRIDES 5-SCENE SHORT LIMIT):\n"
            f"- Set preset='butterfly_academy', visual_world='apple_editorial', atmosphere='none', language='{language}'.\n"
            f"{lang_mandate}"
            f"- ADAPTIVE TEACHING LENGTH: For complex/math/ratio/Greeks/chart/tax/valuation chapters generate 9 to 11 kinetic scenes (340-460 total words, ~2.3-3.5 minutes). For simpler foundation/mindset chapters generate 7 to 8 kinetic scenes (220-300 total words, ~1.5-2.2 minutes).\n"
            f"- ALLOWED SCENE TYPES ONLY (clean Apple Editorial kinetic motion graphics, NEVER repeat back-to-back):\n"
            f"  word_jump (hook, prefix_text <= 9 words, jump_word 1 punchy word), lesson_chapter (4-step roadmap), split_vs (everyday Indian analogy or side-by-side comparison), math_terminal (step-by-step ₹ calculation matching spoken numbers 100%), word_morph (3-word kinetic mental shift), tri_strip (3-column breakdown), brain_trap (beginner mistake vs reality + callout), checklist_steps (3 crisp rules), stat_counter, dossier_bars, and lesson_outro (ALWAYS final scene).\n"
            f"- STRICT BANS: NEVER use visual_metaphor, custom_svg, book_reveal, story_shot, or newspaper_cutout. NEVER use emojis or cheap stickers. NEVER speak or display 'butterfly-apk.pages.dev' or any '.pages.dev' URL anywhere; lesson_outro must show 'Free on Butterfly · Link in Bio'.\n"
            f"- ZERO-JARGON TEACHING: Explain from absolute zero like a calm, crisp educator teaching a smart Class 10 student with 1 everyday Indian analogy + exact ₹ math + #1 beginner trap.\n"
        )
    else:
        user_prompt = (
            f"Topic: {topic}\n"
            f"Language: {language}\n"
            f"CREATIVE DNA MANDATE (DO NOT IGNORE — ensures zero visual repetition):\n"
            f"- DNA ID: {dna['dna_id']} | Archetype: {dna['archetype_label']} ({dna['archetype_id']})\n"
            f"- Preset: {dna['preset']} | Visual World: {dna['visual_world']} | Atmosphere: {dna['atmosphere']}\n"
            f"- Hook Direction: {dna['hook_directive']}\n"
            f"- EXACT 5-Scene Sequence to follow: {seq_str}\n"
            f"- Preferred visual_metaphor variant (if used): {dna['metaphor_variant']}\n"
            f"- Transition rhythm: {trans_str}\n"
            f"Create a razor-sharp, high-retention 5-scene video (95-135 total words). "
            f"Make it feel like a bespoke documentary/explainer built exclusively for this topic."
        )

    payload = json.dumps({
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.78, "responseMimeType": "application/json"},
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
                    print(f"[Director] Key#{ki + 1} trying {model} (DNA={dna['dna_id']} | {dna['archetype_id']} | {dna['visual_world']})...", flush=True)
                    data = _call_gemini(model, key, payload)
                    text = data["candidates"][0]["content"]["parts"][0]["text"]
                    sb = _extract_json(text)
                    sb["preset"] = dna["preset"] if (not preset or preset.lower() == "auto") else preset.lower()
                    sb.setdefault("language", language)
                    if not sb.get("scenes"):
                        raise ValueError("Storyboard returned 0 scenes")
                    if sb.get("preset") == "butterfly_academy":
                        sb = _refine_butterfly_clarity(sb, model, key, language)
                    sb["language"] = language
                    if not language.lower().startswith("hi"):
                        for _sc in (sb.get("scenes") or []):
                            _tts = str(_sc.get("narration_tts") or "")
                            if any("\u0900" <= ch <= "\u097f" for ch in _tts):
                                _sc["narration_tts"] = _sc.get("narration") or _sc.get("headline") or ""
                    sb = apply_dna_to_storyboard(sb, dna)
                    sb = sanitize_storyboard(sb)
                    print(
                        f"[Director] OK ({model} | DNA={dna['dna_id']} | world={sb.get('visual_world')} | "
                        f"palette={dna['palette_id']} | voice={dna['voice']} | {len(sb['scenes'])} scenes)",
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

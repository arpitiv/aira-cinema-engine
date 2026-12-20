"""
AIRA Cinema Engine v1.0 — Universal Gemini Storyboard Director
Turns ANY topic + preset into a strict, production-ready storyboard.json
containing 4-5 high-retention scenes (hook_3d, math_terminal, book_reveal,
chart_crash, dossier_bars, golden_rule) + full Written Deep-Dive Analysis.
"""

import json
import os
import re
import urllib.request
from typing import Dict, Optional

MODELS = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]

SYSTEM_PROMPT = """You are an elite documentary & motion-graphics director (Vox / MagnatesMedia / Headway style).
Return ONLY valid raw JSON (no markdown fences, no commentary) matching this exact schema:
{
  "title": "Short punchy title",
  "preset": "finance_noir|dark_psych|startup_vox|cine_decode|exam_mastery",
  "tag": "SHORT UPPERCASE HUD TAG (e.g. CH 01 • EUPHORIA TRAP)",
  "language": "hi-IN|en-US",
  "written_analysis": {
    "summary": "3-4 sentence deep breakdown",
    "what_if_scenarios": [
      {"scenario": "What if X happens?", "outcome": "Exact consequence & pro counter-move"}
    ],
    "golden_rule": "1 crisp memorable takeaway",
    "cheat_sheet": ["Point 1", "Point 2", "Point 3"]
  },
  "scenes": [
    {
      "type": "hook_3d",
      "tag": "HOOK",
      "backdrop": "city_noir.jpg",
      "kicker": "SMALL UPPERCASE EYEBROW",
      "headline": "BIG 4-7 WORD HOOK",
      "stat_left": {"value": "+₹3,000", "label": "Left Stat", "tone": "emerald"},
      "stat_right": {"value": "-₹6,000", "label": "Right Stat", "tone": "danger"},
      "narration": "Crisp 1-2 sentence hook narration in Hinglish or requested language."
    },
    {
      "type": "math_terminal",
      "tag": "STEP 1 • REAL MATH",
      "backdrop": "trading_desk.jpg",
      "header": "REAL NUMBERS BREAKDOWN",
      "badge": "1% RULE",
      "rows": [
        {"label": "Row 1 Title", "sub": "Short note", "value": "₹1,00,000", "tone": "neutral"},
        {"label": "Row 2 Title", "sub": "Short note", "value": "₹1,000", "tone": "accent"},
        {"label": "Row 3 Title", "sub": "Short note", "value": "75 QTY", "tone": "secondary"}
      ],
      "formula_top": "₹1,000 ÷ 75 QTY",
      "formula_big": "13.3 PT STOP LOSS ✓",
      "narration": "Deep concrete numerical explanation with real figures, zero fluff."
    },
    {
      "type": "dossier_bars",
      "tag": "STEP 2 • MECHANISM",
      "backdrop": "noir_table.jpg",
      "title": "THE HIDDEN MECHANISM",
      "subtitle": "PSYCHOLOGY & REALITY",
      "bars": [
        {"label": "Trap / Anchor", "value": "90%", "pct": 92, "tone": "danger"},
        {"label": "Pro Edge", "value": "35%", "pct": 38, "tone": "secondary"},
        {"label": "Baseline", "value": "10%", "pct": 12, "tone": "neutral"}
      ],
      "callout": "1 punchy takeaway explaining the contrast or trap.",
      "narration": "Clear explanation of the trap, bias, or what-if failure scenario."
    },
    {
      "type": "golden_rule",
      "tag": "GOLDEN RULE",
      "backdrop": "obsidian_chess.jpg",
      "banner_head": "PRO FRAMEWORK",
      "banner_text": "1 crisp principle sentence.",
      "prob_chips": ["W","L","W","W","L","W","L","W","W","L"],
      "rule_kicker": "★ GOLDEN RULE",
      "rule_quote": "Memorable 8-14 word closing rule.",
      "cta_pill": "Read Full Analysis Below ↓",
      "narration": "Strong closing takeaway narration."
    }
  ]
}
Rules:
- Total narration across all 4-5 scenes must be 95-145 words (~40-58 seconds spoken).
- Never use generic filler. Include concrete numbers, mechanisms, or real-world examples.
- Valid scene types: hook_3d, math_terminal, book_reveal, chart_crash, dossier_bars, golden_rule.
- Valid bundled backdrops: city_noir.jpg, trading_desk.jpg, obsidian_chess.jpg, thriller_corridor.jpg, noir_table.jpg, cyan_cube.jpg (or a 2-3 word Pexels search query).
"""


def _extract_json(raw: str) -> Dict:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE | re.MULTILINE)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("No JSON object found in Gemini output")
    return json.loads(cleaned[start : end + 1])


def generate_storyboard(
    topic: str,
    preset: str = "finance_noir",
    language: str = "hi-IN",
    api_key: Optional[str] = None,
) -> Dict:
    key = (api_key or os.getenv("GEMINI_API_KEY") or "").strip()
    if not key:
        raise RuntimeError("GEMINI_API_KEY is required for live storyboard generation (or pass --storyboard <file.json>)")

    user_prompt = (
        f"Topic: {topic}\n"
        f"Preset: {preset}\n"
        f"Language: {language} (if hi-IN, write crisp natural Hinglish in Latin script for narration & captions; "
        f"if en-US, write sharp modern English).\n"
        f"Make it deeply educational, concrete, zero fluff, with real numbers or specific psychology mechanics."
    )

    last_err = None
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = json.dumps({
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.65, "responseMimeType": "application/json"},
        }).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": key,
                "User-Agent": "AIRA-Cinema-Engine/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            sb = _extract_json(text)
            sb.setdefault("preset", preset)
            sb.setdefault("language", language)
            if not sb.get("scenes"):
                raise ValueError("Storyboard returned 0 scenes")
            return sb
        except Exception as e:
            last_err = e
            continue

    raise RuntimeError(f"All Gemini models failed: {last_err}")

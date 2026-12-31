#!/usr/bin/env python3
"""
Butterfly Interactive Lab Autopilot Engine (v1.0)
Generates 3-Beat Easy-Mode Chapter Labs (Validated JSON + AIRA Hinglish MP3s)
for arpitiv/aira-cinema-engine -> live-consumed by Butterfly App v141.0+.
"""
import argparse
import asyncio
import datetime
import json
import os
import re
import sys
from pathlib import Path

try:
    import requests
except ImportError:
    requests = None

LAB_DIR = Path("lab_feed")
AUDIO_DIR = LAB_DIR / "audio"
QUEUE_FILE = LAB_DIR / "chapter_queue_136.json"
MANIFEST_FILE = LAB_DIR / "manifest.json"

VALID_ENGINES = {
    "curve_slider_lab",
    "candle_trade_sim",
    "statement_xray",
    "options_payoff_lab",
    "allocation_buckets",
    "scenario_visual_card",
}

BANNED_PHRASES = [
    "crorepati",
    "guaranteed return",
    "guaranteed profit",
    "sure shot",
    "100% profit",
    "sebi certified",
    "fca certified",
    "mifid certified",
    "buy call",
    "sell call",
    "get rich quick",
]


def load_json(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def audit_lab_json(lab: dict) -> list:
    """Strict 8-point compliance & schema gate. Returns list of errors (empty = PASS)."""
    errors = []
    if not lab.get("chapter_id"):
        errors.append("Missing chapter_id")
    if lab.get("engine") not in VALID_ENGINES:
        errors.append(f"Invalid top-level engine: {lab.get('engine')}")
    beats = lab.get("beats", [])
    if not isinstance(beats, list) or len(beats) != 3:
        errors.append(f"Expected exactly 3 beats, got {len(beats) if isinstance(beats, list) else type(beats)}")
        return errors

    blob = json.dumps(lab, ensure_ascii=False).lower()
    for phrase in BANNED_PHRASES:
        if phrase in blob:
            errors.append(f"Compliance violation: banned phrase '{phrase}' detected")

    for i, b in enumerate(beats, 1):
        if b.get("engine") not in VALID_ENGINES:
            errors.append(f"Beat {i}: invalid engine '{b.get('engine')}'")
        for req in ("id", "label", "aira_caption", "prompt"):
            if not str(b.get(req, "")).strip():
                errors.append(f"Beat {i}: missing '{req}'")
        opts = b.get("options", [])
        if not isinstance(opts, list) or not (2 <= len(opts) <= 4):
            errors.append(f"Beat {i}: options must have 2-4 items")
            continue
        correct_cnt = sum(1 for o in opts if o.get("correct") is True)
        if correct_cnt != 1:
            errors.append(f"Beat {i}: must have exactly 1 correct option (found {correct_cnt})")
        for j, o in enumerate(opts, 1):
            if not str(o.get("label", "")).strip() or not str(o.get("feedback", "")).strip():
                errors.append(f"Beat {i} option {j}: missing label or feedback")

    if not lab.get("last_verified"):
        errors.append("Missing last_verified date")
    if not lab.get("disclaimer"):
        errors.append("Missing educational disclaimer")
    return errors


def build_prompt(ch: dict) -> str:
    today_ym = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m")
    return f"""You are AIRA, the calm, sharp financial educator inside the Butterfly App.
Create a 3-Beat Easy-Mode Interactive Lab JSON strictly for this single chapter (NO unrelated advanced topics!):
- Chapter ID: {ch['chapter_id']}
- Module: {ch['mod_title']}
- Title: {ch['title']}
- Hindi Title: {ch.get('title_hi', '')}
- Hook: {ch.get('hook', '')}
- Primary Engine: {ch['engine']} (allowed per beat: {sorted(VALID_ENGINES)})

STRICT RULES:
1. Return ONLY valid raw JSON (no markdown fences, no commentary).
2. Exactly 3 beats (id: "b1", "b2", "b3"):
   - b1: Easy real-life hook + instinct check
   - b2: Hands-on concept clarity using '{ch['engine']}' diagram
   - b3: Simple real-life decision check (Process > Luck)
3. Each beat MUST include:
   - id, label, aira_caption (max 140 chars, Hinglish/EN), aira_caption_gl (max 140 chars, Global EN)
   - audio_script_hi (natural spoken Hinglish, 25-45 words, plain text, no symbols/markdown)
   - engine (one of {sorted(VALID_ENGINES)})
   - diagram (clean JSON matching engine: curve_slider_lab / candle_trade_sim / statement_xray / options_payoff_lab / allocation_buckets / scenario_visual_card)
   - prompt, prompt_gl
   - options: 3-4 choices, each with id, label, sub, points (30-40 for correct, 10-15 for others), correct (boolean, EXACTLY ONE true), feedback (max 160 chars)
4. COMPLIANCE: Pure education only. NEVER use words like crorepati, guaranteed return, buy call, sell call, SEBI certified. Never give personal investment advice.
5. Include top-level keys: chapter_id, mod_id, title, title_hi, engine, last_verified ("{today_ym}"), country_pack ({str(ch.get('country_pack', False)).lower()}), disclaimer ("Educational simulation only — not investment advice."), beats.
"""


def call_gemini_json(prompt: str) -> dict:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set.")
    if requests is None:
        raise RuntimeError("requests package is required.")

    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.4,
            "responseMimeType": "application/json",
        },
    }
    resp = requests.post(url, json=payload, timeout=90)
    resp.raise_for_status()
    data = resp.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S)
    return json.loads(text)


async def synth_edge_tts(script: str, out_mp3: Path, voice: str = "hi-IN-MadhurNeural") -> None:
    import edge_tts

    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    clean_text = re.sub(r"[*_`#<>]", "", script).strip()
    communicate = edge_tts.Communicate(clean_text, voice=voice, rate="+4%")
    await communicate.save(str(out_mp3))


def generate_chapter_lab(ch: dict, dry_run: bool = False) -> bool:
    cid = ch["chapter_id"]
    print(f"[AIRA Lab] Processing {cid}: {ch['title']} (engine={ch['engine']})")

    if dry_run:
        pilot_path = LAB_DIR / "m01_1.json"
        if pilot_path.exists():
            errs = audit_lab_json(load_json(pilot_path))
            print(f"[DRY-RUN] Audited pilot m01_1.json -> {'PASS' if not errs else errs}")
            return len(errs) == 0
        print("[DRY-RUN] No pilot file found.")
        return True

    lab = None
    last_errs = []
    for attempt in range(1, 4):
        try:
            candidate = call_gemini_json(build_prompt(ch))
            candidate["chapter_id"] = cid
            candidate["mod_id"] = ch["mod_id"]
            candidate.setdefault("last_verified", datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m"))
            candidate.setdefault("disclaimer", "Educational simulation only — not investment advice.")
            errs = audit_lab_json(candidate)
            if not errs:
                lab = candidate
                break
            last_errs = errs
            print(f"  Attempt {attempt} audit failed: {errs}")
        except Exception as exc:
            last_errs = [str(exc)]
            print(f"  Attempt {attempt} error: {exc}")

    if lab is None:
        print(f"[ERROR] Failed to generate valid lab for {cid}: {last_errs}")
        return False

    # Synthesize 3 compact Hinglish AIRA voiceover MP3s via free edge-tts
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    for i, beat in enumerate(lab["beats"], 1):
        script = beat.pop("audio_script_hi", None) or beat.get("aira_caption", "")
        mp3_rel = f"audio/{cid}_b{i}.mp3"
        mp3_path = LAB_DIR / mp3_rel
        asyncio.run(synth_edge_tts(script, mp3_path))
        beat["audio_url"] = mp3_rel

    # Save chapter lab JSON
    save_json(LAB_DIR / f"{cid}.json", lab)

    # Update manifest.json atomically
    manifest = load_json(MANIFEST_FILE) if MANIFEST_FILE.exists() else {"version": "1.0", "labs": {}}
    manifest["updated_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    manifest.setdefault("labs", {})[cid] = {
        "file": f"{cid}.json",
        "title": lab.get("title", ch["title"]),
        "engine": lab.get("engine", ch["engine"]),
        "beats": len(lab.get("beats", [])),
        "mins": 4,
        "last_verified": lab.get("last_verified"),
    }
    save_json(MANIFEST_FILE, manifest)
    print(f"[SUCCESS] Published {cid} -> {LAB_DIR / (cid + '.json')}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Butterfly Interactive Lab Autopilot")
    parser.add_argument("--chapter", default="", help="Specific chapter_id to generate (e.g. m01_2)")
    parser.add_argument("--count", type=int, default=1, help="Number of queued chapters to generate")
    parser.add_argument("--dry-run", action="store_true", help="Validate queue and pilot schema without API calls")
    args = parser.parse_args()

    qdata = load_json(QUEUE_FILE)
    chapters = qdata.get("chapters", [])

    if args.dry_run:
        queued = [c for c in chapters if c.get("status") != "published"]
        print(f"[DRY-RUN] Total chapters: {len(chapters)} | Queued: {len(queued)} | Next: {queued[0]['chapter_id'] if queued else 'NONE'}")
        return 0 if generate_chapter_lab(chapters[0], dry_run=True) else 1

    targets = []
    if args.chapter.strip():
        targets = [c for c in chapters if c["chapter_id"] == args.chapter.strip()]
        if not targets:
            print(f"[ERROR] Chapter '{args.chapter}' not found in {QUEUE_FILE}")
            return 1
    else:
        targets = [c for c in chapters if c.get("status") != "published"][: max(1, args.count)]

    if not targets:
        print("[INFO] All 136 chapters are already published!")
        return 0

    ok_count = 0
    for ch in targets:
        if generate_chapter_lab(ch, dry_run=False):
            ch["status"] = "published"
            ok_count += 1

    if ok_count > 0:
        save_json(QUEUE_FILE, qdata)
    print(f"[DONE] Published {ok_count}/{len(targets)} chapter lab(s).")
    return 0 if ok_count == len(targets) else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
AIRA Cinema Engine v2.6.1 (FINAL LOCK) — Universal ₹0 Random-Topic & Lesson Cinema CLI
Examples:
  # 1-Tap Random Viral Topic (never repeats visual world, palette, archetype, or voice!)
  python3 cli.py --random --category any --lang hi-IN --out output/random_cinema.mp4

  # Any Custom Random Topic with Anti-Repetition Creative DNA
  python3 cli.py --topic "How Zomato and Swiggy actually make money" --preset auto --lang hi-IN --out output/zomato.mp4

  # Existing Storyboard JSON (Butterfly Lessons, Shorts, Custom Demos)
  python3 cli.py --storyboard examples/butterfly_m01_l01_demo.json --out output/lesson_01.mp4
"""

import argparse
import json
from pathlib import Path

from engine.compositor import render_storyboard
from engine.director import generate_storyboard
from engine.presets import PRESETS
from engine.topic_forge import CATEGORIES, build_creative_dna, pick_random_topic


def main():
    preset_choices = ["auto"] + list(PRESETS.keys())
    cat_choices = ["any"] + CATEGORIES

    p = argparse.ArgumentParser(description="AIRA Cinema Engine v2.6.1 — Universal ₹0 Motion-Graphics Cinema OS")
    p.add_argument("--topic", type=str, default="", help="Any custom topic or story (use 'RANDOM' or --random to auto-pick)")
    p.add_argument("--random", action="store_true", help="Auto-pick a fresh non-repeating viral topic + unique Creative DNA")
    p.add_argument("--category", type=str, default="any", choices=cat_choices, help="Topic category for --random mode")
    p.add_argument("--variety-seed", type=str, default="", help="Optional seed for reproducible Creative DNA")
    p.add_argument("--list-categories", action="store_true", help="List all 8 random-topic categories and exit")
    p.add_argument("--storyboard", type=str, default="", help="Path to an existing storyboard JSON file")
    p.add_argument("--preset", type=str, default="auto", choices=preset_choices, help="Visual/Audio preset or 'auto'")
    p.add_argument("--lang", type=str, default="hi-IN", help="Narration language (hi-IN or en-US)")
    p.add_argument("--audio", type=str, default="", help="Optional pre-recorded WAV/MP3 narration file")
    p.add_argument("--bgm", type=str, default="", help="Optional custom MP3/WAV background music track")
    p.add_argument("--no-dynamic-art", action="store_true", help="Use bundled backdrops only (skip live AI art)")
    p.add_argument("--out", type=str, default="output/cinema_out.mp4", help="Output MP4 path")
    p.add_argument("--fps", type=int, default=30, help="Frame rate (default 30fps)")
    args = p.parse_args()

    if args.list_categories:
        print("Available Random-Topic Categories:", ", ".join(CATEGORIES))
        return

    topic_clean = (args.topic or "").strip()
    is_random = args.random or topic_clean.upper() == "RANDOM"
    seed = args.variety_seed.strip() or None

    if args.storyboard:
        sb = json.loads(Path(args.storyboard).read_text(encoding="utf-8"))
        if args.preset and args.preset != "auto":
            sb["preset"] = args.preset
    else:
        if is_random or not topic_clean:
            topic_clean, chosen_cat = pick_random_topic(category=args.category, seed=seed)
            print(f"[TopicForge] Picked fresh [{chosen_cat}] topic -> '{topic_clean}'", flush=True)
        else:
            chosen_cat = args.category

        dna = build_creative_dna(topic=topic_clean, preset=args.preset, category=chosen_cat, seed=seed)
        print(
            f"[TopicForge] Unique Creative DNA -> id={dna['dna_id']} | archetype={dna['archetype_id']} | "
            f"world={dna['visual_world']} | palette={dna['palette_id']} | voice={dna['voice']}",
            flush=True,
        )
        sb = generate_storyboard(
            topic=topic_clean,
            preset=args.preset,
            language=args.lang,
            dna=dna,
            category=chosen_cat,
            variety_seed=seed,
        )

    out_path = Path(args.out)
    audio_path = Path(args.audio) if args.audio else None
    bgm_path = Path(args.bgm) if args.bgm else None
    result = render_storyboard(
        storyboard=sb,
        out_mp4=out_path,
        prebuilt_audio=audio_path,
        bgm_path=bgm_path,
        allow_dynamic_art=not args.no_dynamic_art,
        fps=args.fps,
    )
    sz = result.stat().st_size / (1024 * 1024)
    print(f"[AIRA Cinema v2.6.1] DONE -> {result} ({sz:.2f} MB | {args.fps}fps) + {result.with_suffix('.json').name}", flush=True)


if __name__ == "__main__":
    main()

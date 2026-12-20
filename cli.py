#!/usr/bin/env python3
"""
AIRA Cinema Engine v2.0 — Universal Dual-Core Cinema CLI
Examples:
  python3 cli.py --topic "The haunted hotel room 404 mystery" --preset auto --lang hi-IN --out output/story.mp4
  python3 cli.py --topic "How UPI makes money with 0 MDR" --preset startup_vox --lang hi-IN --out output/upi.mp4
  python3 cli.py --storyboard examples/vox_editorial_demo.json --out output/demo.mp4
"""

import argparse
import json
from pathlib import Path

from engine.compositor import render_storyboard
from engine.director import generate_storyboard
from engine.presets import PRESETS


def main():
    preset_choices = ["auto"] + list(PRESETS.keys())
    p = argparse.ArgumentParser(description="AIRA Cinema Engine v2.0 — Universal ₹0 Dual-Core Cinema OS")
    p.add_argument("--topic", type=str, help="Any random topic or story to generate via Gemini Art Director")
    p.add_argument("--storyboard", type=str, help="Path to an existing storyboard JSON file")
    p.add_argument("--preset", type=str, default="auto", choices=preset_choices, help="Visual/Audio preset or 'auto'")
    p.add_argument("--lang", type=str, default="hi-IN", help="Narration language (hi-IN or en-US)")
    p.add_argument("--audio", type=str, default="", help="Optional pre-recorded WAV/MP3 narration file")
    p.add_argument("--bgm", type=str, default="", help="Optional custom MP3/WAV background music track")
    p.add_argument("--no-dynamic-art", action="store_true", help="Use bundled backdrops only (skip live AI art)")
    p.add_argument("--out", type=str, default="output/cinema_out.mp4", help="Output MP4 path")
    p.add_argument("--fps", type=int, default=24, help="Frame rate (default 24)")
    args = p.parse_args()

    if args.storyboard:
        sb = json.loads(Path(args.storyboard).read_text(encoding="utf-8"))
        if args.preset and args.preset != "auto":
            sb.setdefault("preset", args.preset)
    elif args.topic:
        print(f"[Director] Designing v2.0 storyboard for '{args.topic}' (preset={args.preset})...", flush=True)
        sb = generate_storyboard(topic=args.topic, preset=args.preset, language=args.lang)
    else:
        raise SystemExit("Pass either --topic '...' or --storyboard path/to/file.json")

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
    print(f"[AIRA Cinema v2.0] DONE -> {result} ({sz:.2f} MB) + {result.with_suffix('.json').name}", flush=True)


if __name__ == "__main__":
    main()

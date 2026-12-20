#!/usr/bin/env python3
"""
AIRA Cinema Engine v1.0 — Universal CLI
Examples:
  python3 cli.py --topic "Why 90% option buyers lose on expiry day" --preset finance_noir --lang hi-IN --out output/expiry.mp4
  python3 cli.py --storyboard examples/finance_lot_size.json --out output/demo.mp4
"""

import argparse
import json
import os
from pathlib import Path

from engine.compositor import render_storyboard
from engine.director import generate_storyboard
from engine.presets import PRESETS


def main():
    p = argparse.ArgumentParser(description="AIRA Cinema Engine v1.0 — Universal ₹0 3D Motion-Graphics Video OS")
    p.add_argument("--topic", type=str, help="Topic to generate via Gemini Director")
    p.add_argument("--storyboard", type=str, help="Path to an existing storyboard JSON file")
    p.add_argument("--preset", type=str, default="finance_noir", choices=list(PRESETS.keys()), help="Visual/Audio theme preset")
    p.add_argument("--lang", type=str, default="hi-IN", help="Narration language (hi-IN or en-US)")
    p.add_argument("--audio", type=str, default="", help="Optional pre-recorded WAV/MP3 narration file")
    p.add_argument("--out", type=str, default="output/cinema_out.mp4", help="Output MP4 path")
    p.add_argument("--fps", type=int, default=24, help="Frame rate (default 24)")
    args = p.parse_args()

    if args.storyboard:
        sb = json.loads(Path(args.storyboard).read_text(encoding="utf-8"))
        if args.preset:
            sb.setdefault("preset", args.preset)
    elif args.topic:
        print(f"[Director] Generating storyboard for '{args.topic}' ({args.preset})...", flush=True)
        sb = generate_storyboard(topic=args.topic, preset=args.preset, language=args.lang)
    else:
        raise SystemExit("Pass either --topic '...' or --storyboard path/to/file.json")

    out_path = Path(args.out)
    audio_path = Path(args.audio) if args.audio else None
    result = render_storyboard(storyboard=sb, out_mp4=out_path, prebuilt_audio=audio_path, fps=args.fps)
    sz = result.stat().st_size / (1024 * 1024)
    print(f"[AIRA Cinema] DONE -> {result} ({sz:.2f} MB) + {result.with_suffix('.json').name}", flush=True)


if __name__ == "__main__":
    main()

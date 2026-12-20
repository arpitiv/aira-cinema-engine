# AIRA Cinema Engine v1.0

Universal **₹0 3D Motion-Graphics & Documentary Video OS** built on **Headless Chromium + HTML5/CSS3/SVG/Canvas + FFmpeg + Gemini Storyboard Director + Edge-TTS WordBoundary Sync**.

Designed as a standalone, channel-agnostic production engine powering **Butterfly Academy/Books**, **AIRA Studio OS channels**, and future educational/media products without disturbing existing private repos.

## Architecture
- `engine/director.py` — Gemini Storyboard Director (`storyboard.json` + Written Deep-Dive Analysis)
- `engine/presets.py` — 5 Commercial Channel Presets (`finance_noir`, `dark_psych`, `startup_vox`, `cine_decode`, `exam_mastery`)
- `engine/voice_engine.py` — Edge-TTS with millisecond `WordBoundary` sync + pre-recorded audio support
- `engine/asset_engine.py` — Bundled 6 cinematic 9:16 backdrops + optional Pexels 4K API & HF Vault
- `engine/audio_engine.py` — Theme-matched dark ambient chord pad, 90 BPM sub-pulse, booms, whip-whooshes, ticks & glass chime
- `engine/compositor.py` + `templates/universal_cinema.html` — Universal 3D virtual camera rig (`whip-pan blur`, `dolly zoom`, `perspective tilt`, `crash shake`) supporting 6 modular scene blocks (`hook_3d`, `math_terminal`, `book_reveal`, `chart_crash`, `dossier_bars`, `golden_rule`)
- `kaggle/ai_broll_vault_worker.ipynb` — Optional weekly Free Kaggle 2× T4 GPU AI B-roll generator

## Quick Start
```bash
pip install -r requirements.txt
# Render from example storyboard (offline-ready)
python3 cli.py --storyboard examples/finance_lot_size.json --out output/demo.mp4

# Render any topic with Gemini Director
export GEMINI_API_KEY="your_key"
python3 cli.py --topic "Why 90% option buyers lose on expiry day" --preset finance_noir --lang hi-IN --out output/expiry.mp4
```

## Public Repo GitHub Actions (UNLIMITED ₹0 Minutes)
Add `GEMINI_API_KEY` (and optional `PEXELS_API_KEY`) to **Settings → Secrets and variables → Actions**, then run **Actions → AIRA Cinema Engine — Universal Render → Run workflow**.

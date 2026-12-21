# AIRA Cinema Engine v2.6.1 (FINAL LOCK)

Universal **₹0** 30fps Motion-Graphics Cinema OS for:
- **Infinite Random-Topic Viral Videos** (`--random` + Anti-Repetition Creative DNA Engine — never repeats the same visual world, color palette, story archetype, or voice!)
- **Butterfly · Market Academy** 135 Paid-Grade Lesson Videos & 60 Evergreen Shorts
- **Custom Storyboards** (24 modular + generative HTML5/SVG scene types, 11 channel presets, 8 visual worlds, 12 bespoke color palettes)

## Quick Start

```bash
# 1. Auto-pick a fresh random viral topic (unique DNA every single time!)
python3 cli.py --random --category any --lang hi-IN --out output/random_cinema.mp4

# 2. Pick from a specific genre (psychology, finance, startup, science, history, books, india_hidden, dark_facts)
python3 cli.py --random --category psychology --lang hi-IN --out output/psych.mp4

# 3. Any custom topic (automatically gets a non-repeating Creative DNA!)
python3 cli.py --topic "How UPI processes 15 billion monthly transactions at zero cost" --preset auto --lang hi-IN --out output/upi.mp4

# 4. Render a pre-built storyboard JSON (e.g., Butterfly Lesson / Short)
python3 cli.py --storyboard examples/butterfly_m01_l01_demo.json --out output/lesson_01.mp4
```

## Anti-Repetition Creative DNA (`engine/topic_forge.py`)
Every random or custom topic run stamps a fresh Creative DNA fingerprint (tracked in `.aira_dna_history.json` so consecutive renders never collide):
- **80 Curated Viral Topics** across 8 genres (`psychology`, `finance`, `startup`, `science`, `history`, `books`, `india_hidden`, `dark_facts`)
- **10 Distinct Narrative Archetypes** (`myth_shatter`, `vox_investigation`, `apple_keynote_decode`, `cinema_thriller`, `book_masterclass`, `blueprint_explainer`, `data_shock_expose`, `rapid_contrast`, `mechanism_deep_dive`, `mystery_unfold`)
- **8 Visual Worlds** (`noir_glass`, `vox_paper`, `kinetic_bold`, `blueprint_grid`, `visual_story`, `aurora_launch`, `academy_dark`, `book_library`)
- **12 Bespoke Color & Font Palettes** (`brand_override` applied end-to-end across visuals & Gemini TTS voice profiles)
- **30fps Default** + **Zero AI-Video Slop** (`ALLOW_VAULT_VIDEO=0`) + **Auto Telegram Render Alerts** (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`)

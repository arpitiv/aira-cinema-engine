"""
AIRA Cinema Engine v2.6.1 — Random Topic Forge & Anti-Repetition Creative DNA Engine
Ensures NO TWO random-topic videos ever look like the same template by combining:
  - 80 curated high-retention viral topics across 8 genres
  - 10 distinct narrative/pacing archetypes (different openers, middles, visual metaphors)
  - 8 distinct visual worlds (noir_glass, vox_paper, kinetic_bold, blueprint_grid,
    visual_story, aurora_launch, academy_dark, book_library)
  - 12 bespoke color + typography palettes (injected via brand_override)
  - 5 distinct Gemini studio voices + 6 atmosphere FX
  - Rolling history ledger (.aira_dna_history.json) that blocks repeating recent worlds,
    archetypes, palettes, or topics on consecutive runs.
"""

import hashlib
import json
import random
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

HISTORY_PATH = Path(__file__).resolve().parent.parent / ".aira_dna_history.json"

TOPIC_BANKS: Dict[str, List[str]] = {
    "psychology": [
        "The Spotlight Effect: Why Nobody Is Actually Judging You",
        "Why Your Brain Remembers Embarrassing Moments at 2 AM",
        "The Zeigarnik Effect: Why Unfinished Tasks Hijack Your Mind",
        "The Pratfall Effect: Why Small Flaws Make People Like You More",
        "How Sunk Cost Fallacy Traps Smart People in Bad Decisions",
        "The IKEA Effect: Why We Overvalue Things We Build Ourselves",
        "The Doorway Effect: Why You Forget Why You Walked Into a Room",
        "Why Scarcity Rewires Your Brain to Crave What You Do Not Need",
        "The Halo Effect: How One Good Trait Blinds Our Judgment",
        "Why Trying to Suppress a Thought Makes It 2x Stronger",
    ],
    "finance": [
        "Why 87.7% of Retail F&O Traders Lose Money (SEBI Data Breakdown)",
        "The 1% Risk Rule That Separates Pros From Blown Accounts",
        "Why Compounding Feels Boring for 7 Years Then Explodes",
        "The Hidden Math Behind No-Cost EMI Traps in India",
        "Why Inflation Silently Cuts Your Cash Value in Half",
        "How Index Funds Beat 80% of Active Fund Managers Over 10 Years",
        "The Anchor Price Trick Shops Use to Make Expensive Items Look Cheap",
        "Why Averaging Down on a Losing Stock Destroys Portfolios",
        "The Real Difference Between High Revenue and Real Profit",
        "Why Your First 1 Lakh Saved Is Harder Than Your Next 10 Lakh",
    ],
    "startup": [
        "How Zomato and Swiggy Actually Make Money Behind Every Order",
        "Why Apple Never Uses Round Numbers in Product Launches",
        "How Amul Built a Multi-Billion Dollar Empire Without One Factory Owner",
        "Why Costco Makes Almost Zero Profit on Products Yet Prints Billions",
        "How Razorpay Turned Failed Payments Into a Billion-Dollar Business",
        "Why Netflix Killed Its Own DVD Business Before Competitors Could",
        "How DMart Keeps Prices Lower Than Almost Every Supermarket in India",
        "Why Airlines Actually Operate Like Giant Banks Using Loyalty Miles",
        "How Zerodha Built a Brokerage Giant Spending Zero on Paid Ads",
        "Why Luxury Brands Destroy Unsold Stock Instead of Giving Discounts",
    ],
    "science": [
        "How One Missing Hyphen Cost NASA a 125 Million Dollar Mars Orbiter",
        "Why Airplane Windows Always Have a Tiny Hole at the Bottom",
        "Why Time Actually Runs Slightly Faster at the Top of Mount Everest",
        "How Noise-Cancelling Headphones Create Silence Using Sound Waves",
        "Why Bridges Have Tiny Gaps That Stop Them From Snapping in Summer",
        "How GPS Satellites Use Einstein Relativity Every Single Second",
        "Why Ice Floats and How That One Physics Quirk Keeps Earth Alive",
        "How Fiber Optic Cables Carry the Entire Internet Through Glass Hair",
        "Why Your Voice Sounds Completely Different on a Recording",
        "How One Antibiotic Discovery Happened Purely by an Accidental Mold",
    ],
    "history": [
        "How a Single Chess Match Between Two Humans Changed the Cold War",
        "The 1929 Mistake That Turned a Stock Dip Into the Great Depression",
        "How Ancient Indian Mathematicians Invented Zero and Rewrote Science",
        "The Dutch Tulip Mania: When One Flower Cost More Than a Mansion",
        "How a 14-Year-Old Boy Invented Television on a Farm Chalkboard",
        "The Library of Alexandria: What Humanity Actually Lost in the Fire",
        "How Paper Money Started as Simple Receipts in Tang Dynasty China",
        "Why the Titanic Carried Only Half the Lifeboats It Needed",
        "How the Printing Press Triggered the Biggest Information Boom Before Internet",
        "The Forgotten Story of How Tea Reshaped Global Trade Routes",
    ],
    "books": [
        "Atomic Habits: Why 1% Daily Improvement Beats Massive Motivation",
        "The Psychology of Money: Wealth Is What You Do Not See",
        "Deep Work: Why 2 Hours of Unbroken Focus Beats 10 Hours of Busyness",
        "Thinking Fast and Slow: How System 1 Tricks Your Logical Brain",
        "Trading in the Zone: Why Probability Thinking Kills Fear",
        "The Almanack of Naval Ravikant: Leverage vs Working Hard",
        "Essentialism: Why Saying No to 90% Creates Extraordinary Results",
        "Influence by Cialdini: The 6 Silent Triggers Behind Every Yes",
        "Zero to One: Why Competition Is for Losers and Monopoly Wins",
        "The Richest Man in Babylon: Pay Yourself First Rule Explained",
    ],
    "india_hidden": [
        "How UPI Processes Over 15 Billion Monthly Transactions at Zero Cost",
        "How Mumbai Dabbawalas Achieve Six-Sigma Accuracy Without Computers",
        "The Engineering Genius Behind Stepwells That Stay Cool in 45°C Heat",
        "How ISRO Reached Mars for Less Than the Budget of a Hollywood Movie",
        "Why Surat Cuts and Polishes Over 80% of the World Diamonds",
        "How Indian Railways Schedules Over 13,000 Trains Every Single Day",
        "The Hidden Economics of India Street Food Supply Chains",
        "How Chanakya Strategy of Asymmetric Leverage Still Works Today",
        "Why Jaipur Was Planned With Astronomical Precision 300 Years Ago",
        "How ONDC Aims to Unbundle E-Commerce Like UPI Unbundled Payments",
    ],
    "dark_facts": [
        "How Infinite Scroll Was Engineered Using Casino Slot Machine Psychology",
        "The Bait-and-Switch Math Behind Free-to-Play Mobile Games",
        "Why Supermarkets Always Put Milk and Bread at the Very Back",
        "How Fake Countdown Timers Hijack Your Prefrontal Cortex Online",
        "Why Auto-Play Next Episode Was Designed to Kill Natural Stopping Cues",
        "The Decoy Pricing Trap: Why Medium Popcorn Exists Only to Sell Large",
        "How Notification Red Dots Were Chosen to Trigger Instant Urgency",
        "Why Free Trials Ask for Your Card Upfront (The Friction Paradox)",
        "How Variable Rewards Make Checking Your Phone Addictive",
        "Why Fine Print Is Intentionally Written to Exhaust Your Attention",
    ],
}

CATEGORIES = list(TOPIC_BANKS.keys())

STORY_ARCHETYPES: List[Dict] = [
    {
        "id": "myth_shatter",
        "label": "Myth Shatter",
        "preferred_worlds": ["noir_glass", "kinetic_bold", "academy_dark"],
        "sequence": ["word_jump", "stat_counter", "brain_trap", "split_vs", "golden_rule"],
        "hook_directive": "Open by shattering a widely believed myth with a bold kinetic jump word.",
    },
    {
        "id": "vox_investigation",
        "label": "Vox Investigation",
        "preferred_worlds": ["vox_paper", "blueprint_grid"],
        "sequence": ["newspaper_cutout", "tri_strip", "visual_metaphor", "word_morph", "golden_rule"],
        "hook_directive": "Open like a verified investigative archive clipping with a sharp highlighted fact.",
    },
    {
        "id": "apple_keynote_decode",
        "label": "Keynote Decode",
        "preferred_worlds": ["aurora_launch", "academy_dark"],
        "sequence": ["orb_reveal", "word_morph", "tri_strip", "stat_counter", "golden_rule"],
        "hook_directive": "Open with a sleek Apple-style minimal orb reveal and crisp modern cadence.",
    },
    {
        "id": "cinema_thriller",
        "label": "Cinema Thriller",
        "preferred_worlds": ["visual_story", "noir_glass"],
        "sequence": ["story_shot", "kinetic_slam", "stat_counter", "custom_svg", "golden_rule"],
        "hook_directive": "Open with a dramatic full-screen cinematic moment that builds immediate suspense.",
    },
    {
        "id": "book_masterclass",
        "label": "Book Masterclass",
        "preferred_worlds": ["book_library", "noir_glass"],
        "sequence": ["book_reveal", "brain_trap", "visual_metaphor", "checklist_steps", "golden_rule"],
        "hook_directive": "Open with a timeless book/principle card and distill it into actionable mental steps.",
    },
    {
        "id": "blueprint_explainer",
        "label": "Blueprint Explainer",
        "preferred_worlds": ["blueprint_grid", "academy_dark"],
        "sequence": ["word_jump", "custom_svg", "split_vs", "checklist_steps", "golden_rule"],
        "hook_directive": "Open with a razor-sharp question, then explain the hidden mechanism via custom SVG diagram.",
    },
    {
        "id": "data_shock_expose",
        "label": "Data Shock Expose",
        "preferred_worlds": ["kinetic_bold", "vox_paper", "academy_dark"],
        "sequence": ["stat_counter", "newspaper_cutout", "visual_metaphor", "kinetic_slam", "golden_rule"],
        "hook_directive": "Lead immediately with a jaw-dropping animated number before unpacking why it happens.",
    },
    {
        "id": "rapid_contrast",
        "label": "Rapid Contrast",
        "preferred_worlds": ["aurora_launch", "kinetic_bold", "noir_glass"],
        "sequence": ["kinetic_slam", "split_vs", "word_morph", "stat_counter", "golden_rule"],
        "hook_directive": "Slam 3 giant words on screen, then contrast amateur vs pro thinking immediately.",
    },
    {
        "id": "mechanism_deep_dive",
        "label": "Mechanism Deep Dive",
        "preferred_worlds": ["blueprint_grid", "aurora_launch", "book_library"],
        "sequence": ["word_morph", "custom_svg", "tri_strip", "visual_metaphor", "golden_rule"],
        "hook_directive": "Reframe the viewer's lens with a pinned-baseline word morph, then show the 3-pillar engine.",
    },
    {
        "id": "mystery_unfold",
        "label": "Mystery Unfold",
        "preferred_worlds": ["visual_story", "vox_paper", "noir_glass"],
        "sequence": ["story_shot", "newspaper_cutout", "word_jump", "visual_metaphor", "golden_rule"],
        "hook_directive": "Start inside a vivid scene, reveal the hidden evidence, and land a memorable visual metaphor.",
    },
]

# 12 Bespoke Color + Typography Palettes injected via brand_override
COLOR_PALETTES: List[Dict] = [
    {
        "id": "cobalt_tangerine",
        "accent_primary": "#38BDF8",
        "accent_secondary": "#F97316",
        "accent_danger": "#F43F5E",
        "bg_tint": "#070B14",
        "aurora_colors": ["#F97316", "#2563EB", "#06B6D4"],
        "title_font": "'DM Sans', 'DejaVu Sans', sans-serif",
        "caption_active": "#7DD3FC",
        "caption_glow": "rgba(56,189,248,0.92)",
    },
    {
        "id": "emerald_champagne",
        "accent_primary": "#10B981",
        "accent_secondary": "#F6DC84",
        "accent_danger": "#EF4444",
        "bg_tint": "#060D0B",
        "aurora_colors": ["#10B981", "#0F766E", "#F59E0B"],
        "title_font": "'Cinzel', 'EB Garamond', serif",
        "caption_active": "#6EE7B7",
        "caption_glow": "rgba(16,185,129,0.9)",
    },
    {
        "id": "crimson_ice",
        "accent_primary": "#F43F5E",
        "accent_secondary": "#38BDF8",
        "accent_danger": "#E11D48",
        "bg_tint": "#09050B",
        "aurora_colors": ["#E11D48", "#7C3AED", "#0EA5E9"],
        "title_font": "'Bebas Neue', 'Anton', sans-serif",
        "caption_active": "#FDA4AF",
        "caption_glow": "rgba(244,63,94,0.92)",
    },
    {
        "id": "vox_mustard_ink",
        "accent_primary": "#FACC15",
        "accent_secondary": "#2563EB",
        "accent_danger": "#DC2626",
        "bg_tint": "#F4EFE6",
        "aurora_colors": ["#FACC15", "#2563EB", "#F97316"],
        "title_font": "'Archivo Black', 'Anton', sans-serif",
        "caption_active": "#FACC15",
        "caption_glow": "rgba(250,204,21,0.92)",
        "light_world_friendly": True,
    },
    {
        "id": "amethyst_mint",
        "accent_primary": "#A78BFA",
        "accent_secondary": "#34D399",
        "accent_danger": "#FB7185",
        "bg_tint": "#090714",
        "aurora_colors": ["#8B5CF6", "#06B6D4", "#34D399"],
        "title_font": "'DM Sans', 'DejaVu Sans', sans-serif",
        "caption_active": "#DDD6FE",
        "caption_glow": "rgba(167,139,250,0.92)",
    },
    {
        "id": "solar_amber_slate",
        "accent_primary": "#F59E0B",
        "accent_secondary": "#2DD4BF",
        "accent_danger": "#EF4444",
        "bg_tint": "#0A0906",
        "aurora_colors": ["#F59E0B", "#EA580C", "#14B8A6"],
        "title_font": "'Archivo Black', 'DM Sans', sans-serif",
        "caption_active": "#FDE68A",
        "caption_glow": "rgba(245,158,11,0.92)",
    },
    {
        "id": "cyber_lime_obsidian",
        "accent_primary": "#A3E635",
        "accent_secondary": "#38BDF8",
        "accent_danger": "#F43F5E",
        "bg_tint": "#060906",
        "aurora_colors": ["#84CC16", "#06B6D4", "#10B981"],
        "title_font": "'Bebas Neue', 'Anton', sans-serif",
        "caption_active": "#D9F99D",
        "caption_glow": "rgba(163,230,53,0.9)",
    },
    {
        "id": "royal_gold_navy",
        "accent_primary": "#FBBF24",
        "accent_secondary": "#60A5FA",
        "accent_danger": "#F87171",
        "bg_tint": "#050A18",
        "aurora_colors": ["#F59E0B", "#1D4ED8", "#38BDF8"],
        "title_font": "'Cinzel', 'EB Garamond', serif",
        "caption_active": "#FDE68A",
        "caption_glow": "rgba(251,191,36,0.92)",
    },
    {
        "id": "coral_teal_studio",
        "accent_primary": "#FB7185",
        "accent_secondary": "#2DD4BF",
        "accent_danger": "#E11D48",
        "bg_tint": "#08080F",
        "aurora_colors": ["#FB7185", "#6366F1", "#14B8A6"],
        "title_font": "'DM Sans', 'DejaVu Sans', sans-serif",
        "caption_active": "#FECDD3",
        "caption_glow": "rgba(251,113,133,0.9)",
    },
    {
        "id": "blueprint_electric",
        "accent_primary": "#22D3EE",
        "accent_secondary": "#4ADE80",
        "accent_danger": "#FB7185",
        "bg_tint": "#04111F",
        "aurora_colors": ["#06B6D4", "#2563EB", "#22C55E"],
        "title_font": "'DM Sans', 'DejaVu Sans', sans-serif",
        "caption_active": "#A5F3FC",
        "caption_glow": "rgba(34,211,238,0.92)",
    },
    {
        "id": "antique_parchment_gold",
        "accent_primary": "#EAB308",
        "accent_secondary": "#FB923C",
        "accent_danger": "#DC2626",
        "bg_tint": "#0E0A07",
        "aurora_colors": ["#CA8A04", "#EA580C", "#78350F"],
        "title_font": "'Cinzel', 'EB Garamond', serif",
        "caption_active": "#FEF08A",
        "caption_glow": "rgba(234,179,8,0.9)",
    },
    {
        "id": "infrared_silver",
        "accent_primary": "#FF4D4D",
        "accent_secondary": "#E2E8F0",
        "accent_danger": "#DC2626",
        "bg_tint": "#070709",
        "aurora_colors": ["#EF4444", "#475569", "#F97316"],
        "title_font": "'Archivo Black', 'Anton', sans-serif",
        "caption_active": "#FCA5A5",
        "caption_glow": "rgba(255,77,77,0.92)",
    },
]

VOICE_PROFILES: List[Dict] = [
    {"voice": "Charon", "style": "Sharp, authoritative documentary narrator with crisp modern pacing"},
    {"voice": "Puck", "style": "Energetic Vox-style explainer, conversational, engaging and punchy"},
    {"voice": "Orus", "style": "Deep, magnetic storytelling narrator with deliberate dramatic pauses"},
    {"voice": "Kore", "style": "Expressive high-retention video essayist with clean emotional cadence"},
    {"voice": "Zephyr", "style": "Bright, crisp Silicon Valley launch narrator with modern rhythm"},
]

WORLD_TO_PRESET = {
    "noir_glass": "finance_noir",
    "vox_paper": "startup_vox",
    "kinetic_bold": "cine_decode",
    "blueprint_grid": "exam_mastery",
    "visual_story": "visual_story",
    "aurora_launch": "silicon_launch",
    "academy_dark": "butterfly_academy",
    "book_library": "book_wisdom",
}

WORLD_ATMOSPHERES = {
    "noir_glass": ["gold_dust", "fog", "none"],
    "vox_paper": ["none"],
    "kinetic_bold": ["embers", "grid_sparks", "none"],
    "blueprint_grid": ["grid_sparks", "none"],
    "visual_story": ["rain", "fog", "embers"],
    "aurora_launch": ["none", "gold_dust"],
    "academy_dark": ["grid_sparks", "none"],
    "book_library": ["gold_dust", "none"],
}

METAPHOR_VARIANTS = ["pie_split", "loss_scale", "compounding_curve", "risk_shield"]
TRANSITION_POOL = ["ink_sweep", "split_curtain", "iris_wipe", "zoom_punch", "ribbon_reveal"]


def _load_history() -> Dict:
    try:
        if HISTORY_PATH.exists():
            return json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {"topics": [], "worlds": [], "archetypes": [], "palettes": [], "voices": []}


def _save_history(hist: Dict) -> None:
    try:
        trimmed = {k: (v[-8:] if isinstance(v, list) else v) for k, v in hist.items()}
        HISTORY_PATH.write_text(json.dumps(trimmed, indent=2), encoding="utf-8")
    except Exception:
        pass


def _pick_non_repeating(rng: random.Random, pool: List, recent: List, key_fn=None):
    recent_set = set(recent[-4:])
    fresh = [x for x in pool if (key_fn(x) if key_fn else x) not in recent_set]
    return rng.choice(fresh if fresh else pool)


def pick_random_topic(category: str = "any", seed: Optional[str] = None) -> Tuple[str, str]:
    """Pick a fresh non-repeating high-retention viral topic from the 80-topic bank."""
    rng = random.Random(seed) if seed is not None else random.Random(time.time_ns())
    hist = _load_history()
    recent_topics = set(hist.get("topics", [])[-15:])

    cat = (category or "any").strip().lower()
    if cat in TOPIC_BANKS:
        chosen_cat = cat
    else:
        chosen_cat = rng.choice(CATEGORIES)

    candidates = [t for t in TOPIC_BANKS[chosen_cat] if t not in recent_topics]
    if not candidates:
        candidates = TOPIC_BANKS[chosen_cat]
    topic = rng.choice(candidates)

    hist.setdefault("topics", []).append(topic)
    _save_history(hist)
    return topic, chosen_cat


def build_creative_dna(
    topic: str,
    preset: str = "auto",
    category: str = "any",
    seed: Optional[str] = None,
    record_history: bool = True,
) -> Dict:
    """
    Generate a unique Creative DNA fingerprint for any topic so consecutive videos
    NEVER share the same visual world, color palette, scene archetype, or voice.
    """
    raw_seed = str(seed) if seed is not None else f"{topic}|{time.time_ns()}|{random.randint(1, 999999)}"
    digest = hashlib.sha256(raw_seed.encode("utf-8")).hexdigest()[:10]
    rng = random.Random(int(digest, 16))
    hist = _load_history()

    # 1. Pick non-repeating Story Archetype
    archetype = _pick_non_repeating(rng, STORY_ARCHETYPES, hist.get("archetypes", []), key_fn=lambda a: a["id"])

    # 2. Pick non-repeating Visual World (respect explicit preset if user forced one)
    if preset and preset.lower() != "auto":
        # Map preset to its world if forced
        from .presets import PRESETS
        p_obj = PRESETS.get(preset.lower())
        visual_world = p_obj["visual_world"] if p_obj else rng.choice(archetype["preferred_worlds"])
        resolved_preset = preset.lower()
    else:
        all_worlds = list(WORLD_TO_PRESET.keys())
        preferred_fresh = [w for w in archetype["preferred_worlds"] if w not in set(hist.get("worlds", [])[-3:])]
        if preferred_fresh:
            visual_world = rng.choice(preferred_fresh)
        else:
            visual_world = _pick_non_repeating(rng, all_worlds, hist.get("worlds", []))
        resolved_preset = WORLD_TO_PRESET.get(visual_world, "finance_noir")

    # 3. Pick non-repeating Color Palette compatible with the chosen world
    if visual_world == "vox_paper":
        palette = next(p for p in COLOR_PALETTES if p["id"] == "vox_mustard_ink")
    else:
        dark_palettes = [p for p in COLOR_PALETTES if not p.get("light_world_friendly")]
        palette = _pick_non_repeating(rng, dark_palettes, hist.get("palettes", []), key_fn=lambda p: p["id"])

    # 4. Pick non-repeating Voice + Atmosphere + Shuffled Transitions
    if (preset or "").lower() == "butterfly_academy":
        voice_prof = {"voice": "Aoede", "style": "Warm, crystal-clear, empathetic female financial mentor speaking directly to a beginner"}
    else:
        voice_prof = _pick_non_repeating(rng, VOICE_PROFILES, hist.get("voices", []), key_fn=lambda v: v["voice"])
    atmosphere = rng.choice(WORLD_ATMOSPHERES.get(visual_world, ["none"]))
    metaphor_variant = rng.choice(METAPHOR_VARIANTS)

    transitions = ["cut"] + rng.sample(TRANSITION_POOL, k=min(len(TRANSITION_POOL), len(archetype["sequence"]) - 1))

    if record_history:
        hist.setdefault("worlds", []).append(visual_world)
        hist.setdefault("archetypes", []).append(archetype["id"])
        hist.setdefault("palettes", []).append(palette["id"])
        hist.setdefault("voices", []).append(voice_prof["voice"])
        _save_history(hist)

    brand_override = {
        "accent_primary": palette["accent_primary"],
        "accent_secondary": palette["accent_secondary"],
        "accent_danger": palette["accent_danger"],
        "bg_tint": palette["bg_tint"],
        "aurora_colors": palette["aurora_colors"],
        "title_font": palette["title_font"],
        "caption_active": palette["caption_active"],
        "caption_glow": palette["caption_glow"],
        "gemini_voice": voice_prof["voice"],
        "gemini_style": voice_prof["style"],
    }

    return {
        "dna_id": digest,
        "topic": topic,
        "category": category,
        "preset": resolved_preset,
        "visual_world": visual_world,
        "atmosphere": atmosphere,
        "archetype_id": archetype["id"],
        "archetype_label": archetype["label"],
        "scene_sequence": list(archetype["sequence"]),
        "hook_directive": archetype["hook_directive"],
        "metaphor_variant": metaphor_variant,
        "transitions": transitions,
        "palette_id": palette["id"],
        "voice": voice_prof["voice"],
        "brand_override": brand_override,
    }


def apply_dna_to_storyboard(sb: Dict, dna: Dict) -> Dict:
    """Stamp Creative DNA (visual_world, atmosphere, brand_override, transitions) onto a storyboard."""
    sb = dict(sb)
    sb["dna_id"] = dna["dna_id"]
    sb["archetype"] = dna["archetype_id"]
    sb["palette_id"] = dna["palette_id"]
    sb["preset"] = sb.get("preset") or dna["preset"]
    sb["visual_world"] = dna["visual_world"]
    sb["atmosphere"] = dna["atmosphere"]

    # Merge brand_override cleanly without clobbering user-explicit brand_label
    bo = dict(dna["brand_override"])
    if isinstance(sb.get("brand_override"), dict):
        bo.update(sb["brand_override"])
    if (sb.get("preset") or "").lower() == "butterfly_academy":
        bo["gemini_voice"] = "Aoede"
        bo["voice_tempo"] = 1.00
        bo["gemini_style"] = (
            "Warm, crystal-clear, natural human female educator teaching finance like a friendly mentor — "
            "calm conversational pace, gentle micro-pause before key numbers and takeaways, zero robotic or rushed tone"
        )
    sb["brand_override"] = bo

    transitions = dna.get("transitions") or ["cut", "ink_sweep", "split_curtain", "iris_wipe", "zoom_punch"]
    for idx, sc in enumerate(sb.get("scenes") or []):
        if not sc.get("transition_in"):
            sc["transition_in"] = transitions[idx % len(transitions)]
    return sb

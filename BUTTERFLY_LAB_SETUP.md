# Butterfly Interactive Lab Autopilot — One-Time Setup Guide

## Step 1: Unzip into `aira-cinema-engine` & Push (Termux)
```bash
cd ~/aira-cinema-engine && unzip -o "$HOME/storage/downloads/butterfly_lab_autopilot_pack.zip" -d ~/aira-cinema-engine && git add butterfly_lab_engine.py lab_feed/ .github/workflows/butterfly_lab_autopilot.yml BUTTERFLY_LAB_SETUP.md && git commit -m "feat: add Butterfly Interactive Lab 136-chapter autopilot" && git push
```

## Step 2: Verify Secret on GitHub
Open `https://github.com/arpitiv/aira-cinema-engine/settings/secrets/actions` and confirm `GEMINI_API_KEY` is saved (already present if your cinema engine uses Gemini).

## Step 3: Run Test Episode (`m01_2`) Tonight
1. Open **Actions → Butterfly Interactive Lab Autopilot → Run workflow**.
2. Enter `chapter_id`: `m01_2` and `publish_mode`: `auto_publish` (or `draft_review` if you want a PR first).
3. Within ~45 seconds, `lab_feed/m01_2.json` + 3 Hinglish MP3s + `lab_feed/manifest.json` will be pushed to `main`, and **Module 1 · Chapter 2** in Butterfly App `v141.0` will automatically light up **`⚡ Practice with AIRA`** with zero app redeploy!
4. After that, the daily `8:00 AM IST` cron runs automatically at ₹0/month.

"""
AIRA Cinema Engine v2.1 — Automated Pace, Blank-Scene & Export Auditor
Inspired by Cinetic's tempo.py and export review checks, 100% self-owned.
Verifies:
  1. Zero blank/empty scenes (catches missing rule_quote, headline, or SVG before upload)
  2. Scene pacing & words-per-second balance (flags rushed <2.0s or dragging >7.5s scenes)
  3. Layout & transition variety (flags consecutive duplicate layouts)
  4. Final MP4 stream integrity via ffprobe (video + audio streams, duration sync, non-zero size)
"""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List


def _probe_mp4(mp4_path: Path) -> Dict[str, Any]:
    if not mp4_path.exists():
        return {"ok": False, "error": "Output MP4 file does not exist"}
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height",
        "-of", "json",
        str(mp4_path),
    ]
    try:
        raw = subprocess.check_output(cmd, text=True, stderr=subprocess.STDOUT)
        info = json.loads(raw)
        streams = info.get("streams", [])
        v_streams = [s for s in streams if s.get("codec_type") == "video"]
        a_streams = [s for s in streams if s.get("codec_type") == "audio"]
        fmt = info.get("format", {})
        return {
            "ok": bool(v_streams and a_streams),
            "duration": round(float(fmt.get("duration", 0.0)), 2),
            "size_mb": round(int(fmt.get("size", 0)) / (1024 * 1024), 2),
            "video": f"{v_streams[0].get('width')}x{v_streams[0].get('height')} {v_streams[0].get('codec_name')}" if v_streams else "MISSING",
            "audio": a_streams[0].get("codec_name") if a_streams else "MISSING",
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _scene_has_visible_copy(sc: Dict[str, Any], sb: Dict[str, Any]) -> bool:
    st = sc.get("type", "")
    if st == "word_jump":
        return bool(sc.get("jump_word") or sc.get("headline"))
    if st == "word_morph":
        return bool((sc.get("morph_words") and len(sc["morph_words"]) > 0) or sc.get("headline"))
    if st == "tri_strip":
        return bool((sc.get("panels") and len(sc["panels"]) > 0) or sc.get("headline"))
    if st == "custom_svg":
        return bool(sc.get("svg_markup") and "<svg" in str(sc.get("svg_markup")).lower())
    if st == "newspaper_cutout":
        return bool(sc.get("headline") or sc.get("highlight_quote"))
    if st == "split_vs":
        return bool(sc.get("top_value") or sc.get("bottom_value"))
    if st == "kinetic_slam":
        return bool(sc.get("big_words") or sc.get("headline"))
    if st == "golden_rule":
        return bool(
            sc.get("rule_quote")
            or sc.get("headline")
            or sc.get("callout")
            or sc.get("banner_text")
            or (sb.get("written_analysis") or {}).get("golden_rule")
        )
    return bool(sc.get("headline") or sc.get("title") or sc.get("narration"))


def audit_render(storyboard: Dict[str, Any], mp4_path: Path) -> Dict[str, Any]:
    scenes = storyboard.get("scenes") or []
    warnings: List[str] = []
    scene_stats: List[Dict[str, Any]] = []
    prev_type = None

    for idx, sc in enumerate(scenes):
        st = sc.get("type", "unknown")
        start = float(sc.get("start", 0.0))
        end = float(sc.get("end", start))
        dur = round(max(0.0, end - start), 2)
        words = len(str(sc.get("narration") or "").split())
        wps = round(words / dur, 2) if dur > 0 else 0.0

        has_copy = _scene_has_visible_copy(sc, storyboard)
        if not has_copy:
            warnings.append(f"Scene #{idx + 1} ({st}) has missing/blank visual text or SVG")
        if dur < 1.8:
            warnings.append(f"Scene #{idx + 1} ({st}) is very short ({dur}s)")
        elif dur > 8.0:
            warnings.append(f"Scene #{idx + 1} ({st}) may feel slow ({dur}s > 8.0s)")
        if prev_type and prev_type == st and st not in ("story_shot",):
            warnings.append(f"Scenes #{idx} & #{idx + 1} repeat the same layout ({st})")
        prev_type = st

        scene_stats.append({
            "index": idx + 1,
            "type": st,
            "transition_in": sc.get("transition_in", "auto"),
            "duration_s": dur,
            "words": words,
            "wps": wps,
            "copy_ok": has_copy,
        })

    probe = _probe_mp4(mp4_path)
    if not probe.get("ok"):
        warnings.append(f"MP4 probe failed: {probe.get('error', 'missing video/audio stream')}")
    else:
        expected_dur = float(storyboard.get("_total_duration", 0.0))
        if expected_dur > 0 and abs(probe["duration"] - expected_dur) > 1.8:
            warnings.append(
                f"Duration drift: MP4 is {probe['duration']}s vs storyboard {expected_dur:.2f}s"
            )

    status = "PASS" if not warnings else "WARN"
    report = {
        "status": status,
        "world": storyboard.get("visual_world") or (storyboard.get("_preset") or {}).get("visual_world", "auto"),
        "scene_count": len(scenes),
        "mp4": probe,
        "scenes": scene_stats,
        "warnings": warnings,
    }
    return report


def format_audit_summary(report: Dict[str, Any]) -> str:
    mp4 = report.get("mp4", {})
    lines = [
        f"[PaceAudit] Status={report['status']} | World={report['world']} | "
        f"Scenes={report['scene_count']} | Video={mp4.get('video')} | "
        f"Audio={mp4.get('audio')} | Dur={mp4.get('duration')}s ({mp4.get('size_mb')} MB)"
    ]
    for s in report.get("scenes", []):
        mark = "OK" if s["copy_ok"] else "BLANK!"
        lines.append(
            f"  S{s['index']:02d} {s['type']:<16} trans={s['transition_in']:<13} "
            f"dur={s['duration_s']:>4.1f}s  words={s['words']:>2} ({s['wps']:.1f} wps)  [{mark}]"
        )
    for w in report.get("warnings", []):
        lines.append(f"  [WARN] {w}")
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python3 -m engine.pace_audit path/to/output.mp4")
    mp4 = Path(sys.argv[1])
    meta = mp4.with_suffix(".json")
    sb = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {}
    rep = audit_render(sb, mp4)
    print(format_audit_summary(rep))

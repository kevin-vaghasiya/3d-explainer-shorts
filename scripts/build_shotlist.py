#!/usr/bin/env python3
"""Turn a script into a timed shot list (shots.json) for Blender and the final mix.

Kokoro word times or ElevenLabs character times drive the cuts and captions.
Without them, timings are estimated from word counts, which is fine for an animatic.

Usage:
    python scripts/build_shotlist.py my_short.md --alignment build/alignment.json --out build/shots.json
    python scripts/build_shotlist.py my_short.md --out build/shots.json          # estimated timings

Options:
    --fps 30          frame rate used for frame numbers (Shorts: 30 or 60)
    --tail 0.25       seconds kept after the last word (short, so the loop restarts fast)
    --wpm 165         narration speed for estimates when there is no alignment
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from script_format import load_script, word_count  # noqa: E402

SILENT_BEAT = 0.8  # seconds given to a shot that has no narration


def tokens(text):
    """Match whitespace-separated tokens while ignoring isolated punctuation."""
    return [m for m in re.finditer(r"\S+", text) if any(c.isalnum() for c in m.group())]


def load_alignment(path, narration):
    """Retain the actual voice timeline. Never stretch a stale alignment to fit."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("text", narration) != narration:
        raise ValueError("Narration changed. Regenerate the voice and its alignment together.")
    if "words" in data:
        words = data["words"]
        provider = data.get("provider", "word")
    else:
        provider = "elevenlabs"
        al = data.get("alignment") or data.get("normalized_alignment") or {}
        starts = al.get("character_start_times_seconds", [])
        ends = al.get("character_end_times_seconds", [])
        if (len(narration) != len(starts) or len(starts) != len(ends) or
                ("characters" in al and "".join(al["characters"]) != narration)):
            raise ValueError("Character alignment does not match the script. Use original "
                             "character timestamps or supply matched word timings.")
        words = []
        for m in tokens(narration):
            # Trailing punctuation can include a long pause.
            last = max(i for i in range(m.start(), m.end()) if narration[i].isalnum())
            words.append({"word": m.group(), "start": starts[m.start()], "end": ends[last]})
    if [w["word"] for w in words] != [m.group() for m in tokens(narration)]:
        raise ValueError("Aligned words do not match the narration in order.")
    previous = -1
    for word in words:
        start, end = word["start"], word["end"]
        if not (0 <= start < end and math.isfinite(end) and start > previous):
            raise ValueError(f"Invalid word timing for {word['word']!r}. Check the alignment.")
        previous = start
    duration = data.get("duration", 0)
    if not math.isfinite(duration) or duration < 0:
        raise ValueError("Invalid audio duration.")
    return words, f"{provider}_alignment", duration


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--alignment", help="alignment.json from kokoro_tts.py or elevenlabs_tts.py")
    ap.add_argument("--out", default="build/shots.json")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--duration", type=float, help="exact total seconds, overriding --tail without clipping speech")
    ap.add_argument("--tail", type=float, default=0.25)
    ap.add_argument("--wpm", type=int, default=165)
    a = ap.parse_args()

    s = load_script(a.script)
    if not s.shots:
        sys.exit("No [SHOT] blocks found.")
    narration = s.narration

    # 1) when does each VO line start and end?
    spans: dict[int, tuple[float, float]] = {}
    if [sh.index for sh in s.shots] != list(range(1, len(s.shots)+1)):
        ap.error("Number shots consecutively from 1 before timing them.")
    if a.fps <= 0 or not math.isfinite(a.tail) or a.tail < 0 or a.wpm <= 0:
        ap.error("Use positive fps and wpm, with a non-negative tail.")
    by_shot = {}
    audio_duration = 0
    if a.alignment:
        try:
            words, timing_source, audio_duration = load_alignment(a.alignment, narration)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            ap.error(f"Invalid alignment: {exc}")
        offset = 0
        for sh in s.shots:
            if not sh.vo:
                continue
            count = len(tokens(sh.vo))
            if not count:
                ap.error(f"Shot {sh.index} has no spoken words. Omit VO for a silent beat.")
            line = words[offset:offset + count]
            spans[sh.index] = (line[0]["start"], line[-1]["end"])
            by_shot[sh.index] = line
            offset += count
    else:
        t = 0.0
        for sh in s.shots:
            if not sh.vo:
                continue
            dur = word_count(sh.vo) / a.wpm * 60 + 0.15
            spans[sh.index] = (t, t + dur)
            t += dur
        timing_source = f"estimated_{a.wpm}wpm"

    if not spans:
        sys.exit("No narration lines; add VO: lines to at least one shot.")

    # 2) cut points: a shot runs from its line's start to the next line's start
    vo_shots = [sh for sh in s.shots if sh.vo]
    last_end = spans[vo_shots[-1].index][1]
    total = max(audio_duration, last_end + a.tail)
    if a.duration is not None:
        if not math.isfinite(a.duration) or a.duration < max(audio_duration, last_end):
            ap.error("Requested duration would clip the narration. Shorten or retime it first.")
        total = round(a.duration * a.fps) / a.fps
    bounds: dict[int, list[float]] = {}
    for i, sh in enumerate(vo_shots):
        start = 0.0 if i == 0 else spans[sh.index][0]
        end = spans[vo_shots[i + 1].index][0] if i + 1 < len(vo_shots) else total
        bounds[sh.index] = [start, end]

    # Silent visuals share the available edit. Never shift a recorded voice.
    first = vo_shots[0].index
    if first > 1:
        lead = spans[first][0] if a.alignment else min((first-1)*SILENT_BEAT, bounds[first][1]/2)
        if lead * a.fps < first-1:
            ap.error("Silent opening requires leading silence in the audio and alignment.")
        step = lead / (first-1)
        for index in range(1, first):
            bounds[index] = [(index-1)*step, index*step]
        bounds[first][0] = lead
    for pos, sh in enumerate(s.shots):
        if sh.index in bounds:
            continue
        prev = s.shots[pos-1]
        p0, p1 = bounds[prev.index]
        take = min(SILENT_BEAT, (p1 - p0) / 2)
        bounds[prev.index] = [p0, p1 - take]
        bounds[sh.index] = [p1 - take, p1]

    out_shots = []
    for sh in s.shots:
        st, en = bounds[sh.index]
        if round(en * a.fps) <= round(st * a.fps):
            ap.error(f"Shot {sh.index} has no frames. Check the timing or merge short shots.")
        out_shots.append({
            "index": sh.index, "beat": sh.beat, "camera": sh.camera, "sfx": sh.sfx,
            "visual": sh.visual, "vo": sh.vo, "words": by_shot.get(sh.index, []),
            "start": round(st, 3), "end": round(en, 3),
            "vo_start": round(spans[sh.index][0], 3) if sh.index in spans else None,
            "vo_end": round(spans[sh.index][1], 3) if sh.index in spans else None,
            "start_frame": 1 + round(st * a.fps), "end_frame": 1 + round(en * a.fps),
        })

    result = {"title": s.title, "fps": a.fps, "duration": round(total, 3),
              "frame_start": 1, "frame_end": out_shots[-1]["end_frame"] - 1,
              "timing_source": timing_source, "shots": out_shots}
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"{s.title} | {total:.1f} s | {len(out_shots)} shots | timing: {timing_source}")
    for sh in out_shots:
        print(f"  S{sh['index']:02d} {sh['start']:6.2f}-{sh['end']:6.2f}s  "
              f"{sh['beat']:<9} {sh['camera']:<11} {sh['vo'][:48]}")
    print(f"Saved {out}")


if __name__ == "__main__":
    main()

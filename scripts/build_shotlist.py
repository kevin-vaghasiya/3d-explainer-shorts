#!/usr/bin/env python3
"""Turn a script into a timed shot list (shots.json) for Blender and the final mix.

With ElevenLabs timestamps each shot starts exactly when its narration line starts.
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
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from script_format import load_script, word_count  # noqa: E402

SILENT_BEAT = 0.8  # seconds given to a shot that has no narration


def char_times(alignment_path: Path, narration: str):
    """Return (start_times, end_times) indexed by character of `narration`."""
    data = json.loads(alignment_path.read_text(encoding="utf-8"))
    al = data.get("alignment") or data.get("normalized_alignment")
    if not al:
        sys.exit("alignment.json has no alignment data; re-run elevenlabs_tts.py.")
    starts = al["character_start_times_seconds"]
    ends = al["character_end_times_seconds"]
    sent = data.get("text", narration)
    if sent != narration:
        print("WARNING: the script's narration changed since the voiceover was generated. "
              "Re-run elevenlabs_tts.py, or timings will drift.", file=sys.stderr)
    n = len(narration)
    if len(starts) == n:
        return starts, ends
    # Lengths differ (text normalisation): map proportionally.
    m = len(starts)
    idx = [min(m - 1, round(i * (m - 1) / max(1, n - 1))) for i in range(n)]
    return [starts[i] for i in idx], [ends[i] for i in idx]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--alignment", help="alignment.json written by elevenlabs_tts.py")
    ap.add_argument("--out", default="build/shots.json")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--tail", type=float, default=0.25)
    ap.add_argument("--wpm", type=int, default=165)
    a = ap.parse_args()

    s = load_script(a.script)
    if not s.shots:
        sys.exit("No [SHOT] blocks found.")
    narration = s.narration

    # 1) when does each VO line start and end?
    spans: dict[int, tuple[float, float]] = {}
    if a.alignment:
        starts, ends = char_times(Path(a.alignment), narration)
        offset = 0
        for sh in s.shots:
            if not sh.vo:
                continue
            first, last = offset, offset + len(sh.vo) - 1
            spans[sh.index] = (starts[first], ends[last])
            offset += len(sh.vo) + 1  # the joining space
        timing_source = "elevenlabs_alignment"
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
    bounds: dict[int, list[float]] = {}
    for i, sh in enumerate(vo_shots):
        start = 0.0 if i == 0 else spans[sh.index][0]
        end = spans[vo_shots[i + 1].index][0] if i + 1 < len(vo_shots) else spans[sh.index][1] + a.tail
        bounds[sh.index] = [start, end]

    # 3) silent shots borrow time from the end of the shot before them
    for pos, sh in enumerate(s.shots):
        if sh.vo:
            continue
        prev = next((p for p in reversed(s.shots[:pos]) if p.index in bounds), None)
        if prev is None:  # silent opening shot: push everything later
            for k in bounds:
                bounds[k] = [bounds[k][0] + SILENT_BEAT, bounds[k][1] + SILENT_BEAT]
            bounds[sh.index] = [0.0, SILENT_BEAT]
            continue
        p0, p1 = bounds[prev.index]
        take = min(SILENT_BEAT, (p1 - p0) / 2)
        bounds[prev.index] = [p0, p1 - take]
        bounds[sh.index] = [p1 - take, p1]

    total = max(b[1] for b in bounds.values())
    out_shots = []
    for sh in s.shots:
        st, en = bounds[sh.index]
        out_shots.append({
            "index": sh.index, "beat": sh.beat, "camera": sh.camera, "sfx": sh.sfx,
            "visual": sh.visual, "vo": sh.vo,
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

#!/usr/bin/env python3
"""Assemble the final Short: rendered frames (or a video) + voiceover + ducked music + sound effects.

Usage:
    python scripts/mix_final.py --frames build/render --voice build/voice.mp3 \
        --shots build/shots.json --music music/track.mp3 --sfx-dir sfx/ --out build/final.mp4

    --frames DIR     folder of PNG frames from Blender (frame_0001.png ...), or use --video FILE
    --sfx-dir DIR    sound files named after the cues in the script, e.g. whoosh.wav, nerve_zap.mp3;
                     each cue plays at the start of its shot (missing files are listed, not fatal)
    --music FILE     background track; looped, kept low, and ducked under the voice automatically
    --music-db -20   music level before ducking (dB)
    --sfx-db -6      sound-effect level (dB)
    --quality best   slower, higher-quality encode (default: fast)

Needs ffmpeg on the PATH. Output: 1080x1920, H.264 + AAC, loudness-normalised to -14 LUFS.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

AUDIO_EXT = (".wav", ".mp3", ".ogg", ".flac", ".m4a", ".aac")


def find_sfx(sfx_dir: Path, name: str):
    for ext in AUDIO_EXT:
        p = sfx_dir / f"{name}{ext}"
        if p.exists():
            return p
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--frames", help="folder of rendered PNG frames")
    src.add_argument("--video", help="already-encoded video (e.g. rendered straight to MP4)")
    ap.add_argument("--voice", required=True)
    ap.add_argument("--shots", help="shots.json (for fps and sound-effect timing)")
    ap.add_argument("--music")
    ap.add_argument("--sfx-dir")
    ap.add_argument("--music-db", type=float, default=-20.0)
    ap.add_argument("--sfx-db", type=float, default=-6.0)
    ap.add_argument("--fps", type=int)
    ap.add_argument("--quality", choices=["fast", "best"], default="fast")
    ap.add_argument("--out", default="build/final.mp4")
    a = ap.parse_args()

    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found. Install it (ffmpeg.org) and try again.")

    shots = json.loads(Path(a.shots).read_text(encoding="utf-8")) if a.shots else {"shots": []}
    fps = a.fps or shots.get("fps", 30)

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    if a.frames:
        frames = sorted(Path(a.frames).glob("*.png"))
        if not frames:
            sys.exit(f"No PNG frames in {a.frames}")
        stem = frames[0].stem.rstrip("0123456789")
        digits = len(frames[0].stem) - len(stem)
        start_no = int(frames[0].stem[len(stem):])
        cmd += ["-framerate", str(fps), "-start_number", str(start_no),
                "-i", str(Path(a.frames) / f"{stem}%0{digits}d.png")]
    else:
        cmd += ["-i", a.video]
    cmd += ["-i", a.voice]
    inputs = 2
    music_idx = None
    if a.music:
        cmd += ["-stream_loop", "-1", "-i", a.music]
        music_idx, inputs = inputs, inputs + 1

    cues, missing = [], []
    if a.sfx_dir:
        for sh in shots.get("shots", []):
            for name in sh.get("sfx", []):
                p = find_sfx(Path(a.sfx_dir), name)
                if p:
                    cues.append((inputs, sh["start"]))
                    cmd += ["-i", str(p)]
                    inputs += 1
                else:
                    missing.append(name)

    fc = ["[1:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[vo][vokey]"]
    mix = ["[vo]"]
    if music_idx is not None:
        fc.append(f"[{music_idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume={a.music_db}dB[mus]")
        fc.append("[mus][vokey]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[duck]")
        mix.append("[duck]")
    else:
        fc.append("[vokey]anullsink")
    for n, (idx, start) in enumerate(cues):
        ms = int(round(start * 1000))
        fc.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                  f"volume={a.sfx_db}dB,adelay={ms}|{ms}[s{n}]")
        mix.append(f"[s{n}]")
    fc.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0,"
              "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[aout]")
    fc.append("[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,"
              "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,format=yuv420p[vout]")

    preset, crf = ("veryfast", "20") if a.quality == "fast" else ("slow", "17")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd += ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", preset, "-crf", crf, "-r", str(fps),
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    print(f"Saved {out}")
    if missing:
        print(f"Sound effects not found in {a.sfx_dir} (add files with these names): {sorted(set(missing))}")


if __name__ == "__main__":
    main()

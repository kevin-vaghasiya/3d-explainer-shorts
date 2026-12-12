#!/usr/bin/env python3
r"""Assemble the final Short: rendered frames (or a video) + voiceover + ducked music + sound effects.

Usage:
    python scripts/mix_final.py --frames build/render --voice build/voice.mp3 \
        --shots build/shots.json --music music/track.mp3 --sfx-dir sfx/ --out build/final.mp4

    --frames DIR     folder of PNG frames from Blender (frame_0001.png ...), or use --video FILE
    --sfx-dir DIR    cue "whoosh" plays whoosh.wav at the shot start and "whoosh@0.35"
                     plays it 0.35 seconds later. Missing files are listed.
    --music FILE     background track; looped, kept low, and ducked under the voice automatically
    --music-db -20   music level before ducking (dB)
    --sfx-db -6      sound-effect level (dB)
    --quality best   slower, higher-quality encode (default: fast)

Needs ffmpeg and ffprobe on the PATH. Output: 1080x1920, H.264 + AAC, target -14 LUFS.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

AUDIO_EXT = (".wav", ".mp3", ".ogg", ".flac", ".m4a", ".aac")
RATE = 48000


def media_duration(path, kind):
    """Use the selected stream's length before the container's (which may include other tracks)."""
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", f"{kind}:0", "-show_entries",
         "stream=duration:format=duration", "-of", "json", str(path)],
        stdout=subprocess.PIPE, text=True,
    )
    if not probe.returncode:
        data = json.loads(probe.stdout)
        if data.get("streams"):
            for info in (data["streams"][0], data.get("format", {})):
                value = info.get("duration")
                if value and value != "N/A" and float(value) > 0:
                    return float(value)
    sys.exit(f"Cannot determine {'audio' if kind == 'a' else 'video'} duration for {path}.")


def png_sequence(folder, shots):
    # The image2 demuxer silently stops at the first gap.
    files = set(Path(folder).glob("*.png"))
    if not files:
        sys.exit(f"No PNG frames in {folder}")
    first = re.fullmatch(r"(.*?)([0-9]+)\.png", min(files, key=lambda p: (len(p.name), p.name)).name)
    if not first:
        sys.exit(f"Expected numbered PNG files in {folder}, e.g. frame_0001.png")
    prefix, suffix = first.groups()
    width = len(suffix)
    start = int(suffix)
    for number in range(start, start + len(files)):
        expected = Path(folder) / f"{prefix}{number:0{width}d}.png"
        if expected not in files:
            sys.exit(f"Missing frame {expected}. Use one contiguous PNG sequence.")
    if "frame_end" in shots:
        count = shots["frame_end"] - shots.get("frame_start", 1) + 1
        if len(files) != count:
            sys.exit(f"Found {len(files)} PNG frames but the shot list expects {count}. Check the render directory.")
    # Escape literal '%' in either directory or prefix for FFmpeg's sequence parser.
    template = Path(str(folder).replace("%", "%%")) / f"{prefix.replace('%', '%%')}%0{width}d.png"
    return start, str(template), len(files)


def cue_timing(cue, shot_start, duration):
    name, sep, value = cue.rpartition("@")
    if not sep:
        name, value = cue, "0"
    try:
        offset = float(value)
    except ValueError:
        sys.exit(f"Invalid SFX cue {cue!r}. Use a name or name@0.35.")
    start = shot_start + offset
    if not name or not math.isfinite(start) or offset < 0 or not 0 <= start < duration:
        sys.exit(f"Invalid SFX cue {cue!r}. Start the effect within the video using a nonnegative offset.")
    return name, start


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

    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} not found. Install FFmpeg with ffprobe and try again.")

    shots = json.loads(Path(a.shots).read_text(encoding="utf-8")) if a.shots else {"shots": []}
    fps = a.fps if a.fps is not None else shots.get("fps")
    if fps is not None and fps <= 0:
        ap.error("Frame rate must be positive.")

    cmd = ["ffmpeg", "-y", "-nostdin", "-xerror", "-hide_banner", "-loglevel", "error"]
    if a.frames:
        start, pattern, count = png_sequence(a.frames, shots)
        fps = fps or 30
        duration = count / fps
        cmd += ["-framerate", str(fps), "-start_number", str(start), "-i", pattern]
    else:
        duration = media_duration(a.video, "v")
        cmd += ["-i", a.video]
    voice_duration = media_duration(a.voice, "a")
    if voice_duration > duration + 0.10:  # allow a small MP3/AAC encoder delay
        sys.exit(f"Narration ({voice_duration:.3f}s) exceeds video ({duration:.3f}s). "
                 "Extend the render or shorten the voice track.")
    cmd += ["-i", a.voice]
    inputs = 2
    music_idx = None
    if a.music:
        cmd += ["-i", a.music]
        music_idx, inputs = inputs, inputs + 1

    cues, missing = [], []
    if a.sfx_dir:
        for sh in shots.get("shots", []):
            for cue in sh.get("sfx", []):
                name, start = cue_timing(cue, sh["start"], duration)
                p = find_sfx(Path(a.sfx_dir), name)
                if p:
                    cues.append((inputs, start))
                    cmd += ["-i", str(p)]
                    inputs += 1
                else:
                    missing.append(name)

    # Both the ducking key and the first amix input must last as long as the picture.
    samples = round(duration * RATE)
    stereo = f"aresample={RATE},aformat=channel_layouts=stereo,asetpts=N/SR/TB"
    fit = f"apad=whole_len={samples},atrim=end_sample={samples}"
    fc = [f"[1:a]{stereo},{fit},asplit=2[vo][vokey]"]
    mix = ["[vo]"]
    if music_idx is not None:
        fade = min(samples, round(0.12 * RATE))
        fc.append(f"[{music_idx}:a]{stereo},aloop=loop=-1:size={samples},atrim=end_sample={samples},volume={a.music_db}dB,"
                  f"afade=t=out:ss={samples - fade}:ns={fade}[mus]")
        fc.append("[mus][vokey]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[duck]")
        mix.append("[duck]")
    else:
        fc.append("[vokey]anullsink")
    for n, (idx, start) in enumerate(cues):
        delay = round(start * RATE)
        fc.append(f"[{idx}:a]{stereo},volume={a.sfx_db}dB,adelay={delay}S:all=1[s{n}]")
        mix.append(f"[s{n}]")
    # Reclock by sample after loudnorm so partial 100 ms blocks cannot shift the tail.
    fc.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0,"
              f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample={RATE},{fit},asetpts=N/SR/TB[aout]")
    fc.append("[0:v]setpts=PTS-STARTPTS,scale=1080:1920:force_original_aspect_ratio=decrease:"
              "out_color_matrix=bt709,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p[vout]")

    preset, crf = ("veryfast", "20") if a.quality == "fast" else ("slow", "17")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd += ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", preset, "-crf", crf,
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
    if fps:
        cmd += ["-r", str(fps)]
    cmd += ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    print(f"Saved {out}")
    if missing:
        print(f"Sound effects not found in {a.sfx_dir} (add files with these names): {sorted(set(missing))}")


if __name__ == "__main__":
    main()

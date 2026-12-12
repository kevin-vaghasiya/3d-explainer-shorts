#!/usr/bin/env python3
"""Burn word highlights into a clean 1080×1920 MP4 and copy its audio stream.

    python scripts/caption_video.py --video build/clean.mp4 --shots build/shots.json --out build/final.mp4

Optional --phrases is a UTF-8 file with one group of 1–3 words per line.
Requires Pillow, ffmpeg and ffprobe. No libass or system font installation needed.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

from build_shotlist import tokens

FONT = Path(__file__).resolve().parents[1] / "assets" / "fonts" / "Montserrat.ttf"
WIDTH, HEIGHT = 1080, 176
YELLOW = (255, 226, 0)
BLACK = (6, 8, 12)


def display(word):
    return word.upper().strip('“”".,;:!…')


def groups(shots, phrases=None):
    """Use editorial breaks when provided, otherwise respect shots, pauses and clauses."""
    lines = []
    for shot in shots:
        words = shot.get("words", [])
        if [m.group() for m in tokens(shot["vo"])] != [w["word"] for w in words]:
            raise ValueError("Rebuild shots.json using --alignment for the current narration.")
        lines.append(words)
    words = [w for line in lines for w in line]
    if not words:
        raise ValueError("Missing word timings. Use an aligned shot list.")
    if phrases:
        rows = [line.split() for line in phrases.read_text(encoding="utf-8").splitlines() if line.strip()]
        if any(len(row) > 3 for row in rows):
            raise ValueError("Use one to three words per phrase.")
        if [display(t) for row in rows for t in row] != [display(w["word"]) for w in words]:
            raise ValueError("Phrase words must match the narration in order.")
        i = 0
        for row in rows:
            yield words[i:i + len(row)]
            i += len(row)
        return
    for line in lines:
        current = []
        for w in line:
            if current:
                last = current[-1]
                if (len(current) == 3 or last["word"].endswith((".", ",", "?", "!", "…", ";", ":"))
                        or w["start"] - last["end"] > 0.18
                        or sum(len(display(x["word"])) for x in current + [w]) > 16):
                    yield current
                    current = []
            current.append(w)
        if current:
            yield current


def timeline(shots, fps, frames, phrases=None):
    """Frame zero is the first displayed sample. Leave silence unhighlighted."""
    cues = list(groups(shots, phrases))
    result = [None] * frames
    previous = -1
    for i, group in enumerate(cues):
        text = tuple(display(w["word"]) for w in group)
        next_start = round(cues[i+1][0]["start"] * fps) if i+1 < len(cues) else frames
        limit = min(next_start, round((group[-1]["end"] + 0.14) * fps), frames)
        start = round(group[0]["start"] * fps)
        for f in range(max(0, start), limit):
            result[f] = (text, -1)
        for j, w in enumerate(group):
            a = round(w["start"] * fps)
            b = round(w["end"] * fps)
            # Provider timestamps occasionally overlap. Never highlight an
            # earlier word again after the following one has finished.
            if j + 1 < len(group):
                b = min(b, round(group[j+1]["start"] * fps))
            if (a <= previous or w["end"] <= w["start"] or a >= frames or b > frames + 1):
                raise ValueError(f"Check alignment, speed and video duration near {w['word']!r}.")
            for f in range(a, min(limit, max(a + 1, b))):
                result[f] = (text, j)
            previous = a
    return result


@lru_cache(maxsize=8)
def strip(words, active):
    """Supersample one transparent band. Measure once per phrase, never per highlight."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    scale = 3
    font = ImageFont.truetype(str(FONT), 94 * scale)
    font.set_variation_by_name("Black")
    gap = 27 * scale
    widths = [font.getlength(t) for t in words]
    length = sum(widths) + gap * (len(widths)-1)
    layer = Image.new("RGBA", (round(length + 104 * scale), HEIGHT * scale))
    draw = ImageDraw.Draw(layer)
    x = 52 * scale
    bounds = font.getbbox("H", anchor="ls")
    baseline = round(84 * scale - (bounds[1] + bounds[3]) / 2)
    for i, word in enumerate(words):
        for offset, color in [(4, BLACK), (0, YELLOW if i == active else "white")]:
            draw.text((x, baseline + offset*scale), word, font=font, anchor="ls",
                      fill=color, stroke_width=7*scale, stroke_fill=BLACK)
        x += widths[i] + gap
    factor = min(1, 874 * scale / length)
    size = (round(layer.width * factor / scale), round(HEIGHT * max(.86, factor**.58)))
    layer = layer.resize(size, Image.Resampling.LANCZOS)
    band = Image.new("RGBA", (WIDTH, HEIGHT))
    xy = ((WIDTH - layer.width)//2, (HEIGHT - layer.height)//2)
    band.paste((4, 10, 18, 160), (xy[0], xy[1]+6, xy[0]+size[0], xy[1]+size[1]+6), layer.getchannel("A"))
    band = band.filter(ImageFilter.GaussianBlur(6.7))
    band.alpha_composite(layer, xy)
    return band.tobytes()


def export(video, out, data, phrases):
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_streams", "-of", "json", str(video)])
    stream = json.loads(probe)["streams"][0]
    fps = data["fps"]
    if (stream["width"], stream["height"]) != (1080, 1920) or Fraction(stream["avg_frame_rate"]) != fps:
        raise ValueError("Use the clean 1080×1920 master at the shot list frame rate.")
    count = int(stream["nb_frames"])
    if count != data["frame_end"]:
        raise ValueError(f"Video has {count} frames, expected {data['frame_end']}. Check the edit.")
    frames = timeline(data["shots"], fps, count, phrases)
    blank = bytes(WIDTH * HEIGHT * 4)
    overlays = (strip(*v) if v else blank for v in frames)
    first = next(overlays)  # Check font dependencies before opening the output.
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-nostdin", "-v", "error", "-i", str(video),
           "-f", "rawvideo", "-pixel_format", "rgba", "-video_size", f"{WIDTH}x{HEIGHT}",
           "-framerate", str(fps), "-i", "pipe:0", "-filter_complex",
           "[0:v][1:v]overlay=0:1390:format=yuv420[captioned]", "-map", "[captioned]", "-map", "0:a:0",
           "-c:a", "copy", "-c:v", "libx264", "-preset", "medium", "-crf", "15",
           "-maxrate", "18M", "-bufsize", "32M", "-g", str(fps), "-movflags", "+faststart", str(out)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
        encoder.stdin.write(first)
        for overlay in overlays:
            encoder.stdin.write(overlay)
        encoder.stdin.close()
        if encoder.wait():
            raise ValueError("Caption encoding failed.")
    print(f"Saved {out} | {sum(len(sh['words']) for sh in data['shots'])} words | {count} frames")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--video", type=Path, required=True, help="Clean MP4 with the finished audio")
    parser.add_argument("--shots", type=Path, required=True)
    parser.add_argument("--phrases", type=Path)
    parser.add_argument("--out", type=Path, default=Path("build/final.mp4"))
    args = parser.parse_args()
    if args.video.resolve() == args.out.resolve():
        parser.error("Use a different output path to keep the clean master.")
    try:
        export(args.video, args.out, json.loads(args.shots.read_text(encoding="utf-8")), args.phrases)
    except ImportError as exc:
        parser.error(f"Install Pillow with FreeType support: {exc}")
    except (OSError, ValueError, TypeError, KeyError, IndexError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

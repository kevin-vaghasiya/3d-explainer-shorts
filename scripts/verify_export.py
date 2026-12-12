#!/usr/bin/env python3
r"""Decode a finished Short, check timing and audio, and optionally sample the cuts.

    python scripts/verify_export.py --video build/final.mp4 --shots build/shots.json \
        --clean build/clean.mp4 --sheet build/review.jpg

The sheet includes the first and last frames and each shot's midpoint in time order.
"""
from __future__ import annotations

import argparse
import json
import math
from fractions import Fraction
from pathlib import Path
import re
import subprocess


def audio_hash(video):
    return subprocess.check_output(["ffmpeg", "-v", "error", "-i", video, "-map", "0:a:0",
                                    "-c:a", "copy", "-f", "hash", "-hash", "sha256", "-"])


def verify(video, data, clean=None, sheet=None):
    streams = json.loads(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", video]))["streams"]
    v = next((s for s in streams if s["codec_type"] == "video"), None)
    a = next((s for s in streams if s["codec_type"] == "audio"), None)
    if not v or not a:
        raise ValueError("Both video and audio streams are required.")
    count, fps = data["frame_end"], data["fps"]
    if (v["width"], v["height"], v["codec_name"], v["pix_fmt"]) != (1080, 1920, "h264", "yuv420p"):
        raise ValueError("Expected vertical 1080×1920 H.264 in yuv420p.")
    if Fraction(v["avg_frame_rate"]) != fps or int(v["nb_frames"]) != count:
        raise ValueError(f"Expected {count} frames at {fps} fps. Check the shot list and render folder.")
    if a["codec_name"] != "aac" or a["channels"] != 2:
        raise ValueError("Expected stereo AAC.")
    if any(abs(float(s["duration"]) - count / fps) > 1/fps for s in (a, v)):
        raise ValueError("Track duration differs from the edit by more than one frame.")
    if clean and audio_hash(clean) != audio_hash(video):
        raise ValueError("Audio changed during the caption pass.")
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-xerror", "-i", video,
         "-vf", "blackdetect=d=0.06:pix_th=0.03", "-af", "ebur128=peak=true:framelog=verbose",
         "-f", "null", "-"], stderr=subprocess.PIPE, text=True, check=True)
    loudness = float(re.findall(r"I:\s+([-0-9.inf]+) LUFS", result.stderr)[-1])
    peak = float(re.findall(r"Peak:\s+([-0-9.inf]+) dBFS", result.stderr)[-1])
    if not math.isfinite(loudness):
        raise ValueError("The exported audio is silent or too short to measure.")
    print(f"{count} frames at {fps} fps | {count/fps:.3f} s | {loudness} LUFS | {peak} dBTP")
    if clean:
        print("Audio matches the clean master.")
    for interval in re.findall(r"black_start:[^\n]+", result.stderr):
        print(f"Review dark frames: {interval}")
    if sheet:
        if sheet.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            raise ValueError("Choose .jpg or .png for the review sheet.")
        sample = {0, count-1}
        for shot in data["shots"]:
            sample.add((shot["start_frame"] + shot["end_frame"] - 1)//2 - 1)
        select = "+".join(f"eq(n\\,{n})" for n in sorted(sample))
        cols = min(5, len(sample))
        graph = f"select={select},scale=216:384,tile={cols}x{math.ceil(len(sample)/cols)}"
        sheet.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video, "-vf", graph, "-frames:v", "1",
                        "-q:v", "2", sheet], check=True)
        print(f"Review {sheet}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--video", required=True, type=Path)
    parser.add_argument("--shots", required=True, type=Path)
    parser.add_argument("--clean", type=Path, help="compare the AAC track with the clean master")
    parser.add_argument("--sheet", type=Path, help="save a JPG or PNG contact sheet")
    args = parser.parse_args()
    try:
        verify(args.video, json.loads(args.shots.read_text(encoding="utf-8")), args.clean, args.sheet)
    except (OSError, KeyError, ValueError, IndexError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

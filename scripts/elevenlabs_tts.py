#!/usr/bin/env python3
"""Generate the narration for a Short with ElevenLabs, plus per-character timestamps.

The timestamps let build_shotlist.py cut each shot exactly where its line starts.

Usage:
    export ELEVENLABS_API_KEY=...            # never hard-code the key
    python scripts/elevenlabs_tts.py my_short.md --voice-id <VOICE_ID> --out-dir build/
    python scripts/elevenlabs_tts.py my_short.md --dry-run   # show text and credit estimate only

Writes:
    <out-dir>/voice.mp3        the narration
    <out-dir>/alignment.json   ElevenLabs' character alignment + the exact text sent

Notes:
- Commercial use (a monetised channel) needs a paid ElevenLabs plan; the free plan is
  non-commercial. Check the current terms before publishing.
- Only use a voice you have the right to use: a library voice, or a clone of your own voice.
  Do not clone another creator's voice.
- Uses only the Python standard library.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from script_format import load_script  # noqa: E402

API = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps?output_format={fmt}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--voice-id", help="ElevenLabs voice ID (from the Voice Library or your own clone)")
    ap.add_argument("--model", default="eleven_multilingual_v2",
                    help="model ID (default eleven_multilingual_v2; list yours with GET /v1/models)")
    ap.add_argument("--out-dir", default="build")
    ap.add_argument("--format", default="mp3_44100_128", help="ElevenLabs output_format")
    ap.add_argument("--stability", type=float, default=0.55,
                    help="lower = more expressive, higher = steadier (0-1)")
    ap.add_argument("--similarity", type=float, default=0.8, help="similarity_boost (0-1)")
    ap.add_argument("--style", type=float, default=0.15, help="style exaggeration (0-1); keep low")
    ap.add_argument("--speed", type=float, default=1.05,
                    help="speaking speed; the format is brisk (about 1.0-1.1)")
    ap.add_argument("--seed", type=int, help="fix the seed to make retakes repeatable")
    ap.add_argument("--dry-run", action="store_true", help="print the text and character count, call nothing")
    a = ap.parse_args()

    script = load_script(a.script)
    text = script.narration
    if not text:
        sys.exit("No VO lines found in the script.")

    print(f"Narration ({len(text)} characters, roughly {len(text)} credits on character-billed models):\n")
    print(text, "\n")
    if a.dry_run:
        return

    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        sys.exit("Set ELEVENLABS_API_KEY in your environment first.")
    if not a.voice_id:
        sys.exit("Pass --voice-id (find it in ElevenLabs > Voices > the voice's ID).")

    body = {
        "text": text,
        "model_id": a.model,
        "voice_settings": {
            "stability": a.stability,
            "similarity_boost": a.similarity,
            "style": a.style,
            "use_speaker_boost": True,
            "speed": a.speed,
        },
    }
    if a.seed is not None:
        body["seed"] = a.seed

    req = urllib.request.Request(
        API.format(voice_id=a.voice_id, fmt=a.format),
        data=json.dumps(body).encode("utf-8"),
        headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:800]
        sys.exit(f"ElevenLabs returned HTTP {e.code}: {detail}")

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "voice.mp3").write_bytes(base64.b64decode(data["audio_base64"]))
    alignment = {
        "text": text,
        "model_id": a.model,
        "voice_id": a.voice_id,
        "alignment": data.get("alignment"),
        "normalized_alignment": data.get("normalized_alignment"),
    }
    (out / "alignment.json").write_text(json.dumps(alignment, ensure_ascii=False), encoding="utf-8")
    ends = (data.get("alignment") or {}).get("character_end_times_seconds") or [0]
    print(f"Saved {out/'voice.mp3'} ({ends[-1]:.1f} s) and {out/'alignment.json'}")


if __name__ == "__main__":
    main()

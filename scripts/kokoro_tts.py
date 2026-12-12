#!/usr/bin/env python3
"""Make a local English voice.wav and matching word timings in alignment.json.

    python scripts/kokoro_tts.py my_short.md --voice am_michael --out-dir build/
    python scripts/kokoro_tts.py my_short.md --dry-run

For synthesis use Python 3.10–3.12 and pip install kokoro==0.9.4. The first
run needs the model, voice weights and spaCy's en_core_web_sm language data.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import wave
from pathlib import Path

from script_format import load_script

RATE = 24000


def letters(text):
    return "".join(c for c in text.casefold() if c.isalnum())


def align(line, parts):
    """Rejoin split tokens such as don't or 3,500. Keep original punctuation."""
    aligned = []
    pos = 0
    for word in line.split():
        pending = letters(word)
        if not pending:
            continue
        first = pos
        while pending:
            if pos == len(parts) or not pending.startswith(parts[pos][0]):
                raise ValueError(f"Cannot align {word!r}. Use plain English or spell this word out.")
            pending = pending[len(parts[pos][0]):]
            pos += 1
        start, end = parts[first][1], parts[pos - 1][2]
        aligned.append({"word": word, "start": start / RATE, "end": end / RATE})
    if pos != len(parts) or not aligned:
        raise ValueError(f"Unmatched narration in {line!r}. Check the VO text.")
    return aligned


def synthesize(lines, pipeline, voice, speed, pause):
    import numpy as np

    audio, words = [], []
    offset = 0
    for i, line in enumerate(lines):
        if i:
            # Two VO lines can form a single sentence over a cut.
            gap = pause
            if gap is None:
                gap = 0.16 if re.search(r"""[.!?…]["'”’]?$""", lines[i - 1]) else 0.03
            silence = np.zeros(round(gap * RATE), dtype=np.float32)
            audio.append(silence)
            offset += len(silence)

        parts = []
        # Kokoro may return several chunks even for one VO. Each timestamp
        # starts at zero in that chunk, before trimming or adding any silence.
        for chunk in pipeline(line, voice=voice, speed=speed):
            samples = chunk.audio.cpu().numpy()
            active = np.flatnonzero(np.abs(samples) > 0.005)
            if not len(active):
                raise ValueError(f"Kokoro produced silence for {line!r}.")
            # Keep about 41 ms before speech and 57 ms after soft final consonants.
            lo = max(0, int(active[0]) - 980)
            hi = min(len(samples), int(active[-1]) + 1370)
            for token in chunk.tokens or []:
                key = letters(token.text)
                if not key:
                    continue
                if token.start_ts is None or token.end_ts is None:
                    raise ValueError(f"Missing Kokoro timing for {token.text!r}. Try spelling it out.")
                start = offset + max(0, round(token.start_ts * RATE) - lo)
                end = offset + min(hi, round(token.end_ts * RATE)) - lo
                if end <= start or (parts and start < parts[-1][2]):
                    raise ValueError(f"Invalid Kokoro timing for {token.text!r}. Check the VO line.")
                parts.append((key, start, end))
            audio.append(samples[lo:hi])
            offset += hi - lo
        words.extend(align(line, parts))
    pcm = (np.clip(np.concatenate(audio), -1, 1) * 32767).round().astype("<i2")
    return pcm, words


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--out-dir", default="build", type=Path)
    ap.add_argument("--voice", default="am_michael", help="English Kokoro voice ID, e.g. am_michael or bf_emma")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--pause", type=float, help="extra seconds between VO lines (default varies with punctuation)")
    ap.add_argument("--dry-run", action="store_true", help="print narration without loading or fetching a model")
    a = ap.parse_args()

    script = load_script(a.script)
    if not script.narration:
        ap.error("No VO lines found in the script.")
    if not re.fullmatch(r"[ab][fm]_[a-z0-9_]+", a.voice):
        ap.error("Choose an American or British English Kokoro voice ID.")
    if not math.isfinite(a.speed) or a.speed <= 0:
        ap.error("--speed must be positive.")
    if a.pause is not None and (not math.isfinite(a.pause) or a.pause < 0):
        ap.error("--pause must be nonnegative.")
    print(f"Kokoro {a.voice} at {a.speed:g}x\n{script.narration}")
    if a.dry_run:
        return

    try:
        from kokoro import KPipeline
    except ImportError as exc:
        ap.error(f"{exc}. Install kokoro==0.9.4 in this Python environment.")
    pipeline = KPipeline(lang_code=a.voice[0], repo_id="hexgrad/Kokoro-82M", device="cpu")
    lines = [sh.vo for sh in script.shots if sh.vo]
    try:
        pcm, words = synthesize(lines, pipeline, a.voice, a.speed, a.pause)
    except ValueError as exc:
        ap.error(str(exc))

    a.out_dir.mkdir(parents=True, exist_ok=True)
    with wave.open(str(a.out_dir / "voice.wav"), "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        wav.writeframes(pcm.tobytes())
    data = {"provider": "kokoro", "voice": a.voice, "text": script.narration,
            "duration": len(pcm) / RATE, "words": words}
    (a.out_dir / "alignment.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(words)} words, {data['duration']:.2f} s in {a.out_dir} (voice.wav and alignment.json)")


if __name__ == "__main__":
    main()

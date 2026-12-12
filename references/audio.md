# Narration, timing, captions and sound

## Choose the voice

Use a clear, unhurried read with room for the visual reveal. Preserve an approved voice. Record which engine, speaker, speed and edits produced the master.

**Local English Kokoro.** Use a Python 3.10–3.12 environment with `python -m pip install kokoro==0.9.4`. Install the English spaCy model with `python -m spacy download en_core_web_sm` if missing. The first run needs the model and selected voice weights. With those cached, synthesis can run offline on CPU. `--dry-run` only prints the read.

```bash
python scripts/kokoro_tts.py my_short.md --voice am_michael --speed 1.0 --out-dir build
```

The script writes a 24 kHz mono WAV and word times. It trims each chunk, tracks sample offsets, and adds small pauses between VO lines. Use `--pause 0.20` for a fixed inter-line gap. `am_michael` is the American male voice used on the house short. For a deliberate reveal try 0.93×. Check pronunciation before the full render. If a token cannot be aligned, spell it out in the spoken text and regenerate.

**ElevenLabs.** Use an authorized library voice or your own voice. Keep `ELEVENLABS_API_KEY` in the environment. Run the script with `--dry-run` to see the text and character estimate before a paid generation. Check current terms for the intended use. Defaults are stability 0.55, similarity 0.8, style 0.15 and speed 1.05. The script writes MP3 plus character alignment. Keep the original alignment even if normalized text is also returned.

**Recorded voice.** Align the final recording to the script using a local aligner or verify timestamps by hand. Supply this structure as `alignment.json`. Times are seconds on the actual mixed timeline, including leading silence. Use one entry per whitespace-delimited spoken token with original punctuation. Skip standalone punctuation.

```json
{
  "provider": "recording",
  "text": "It floats.",
  "duration": 1.2,
  "words": [
    {"word": "It", "start": 0.08, "end": 0.24},
    {"word": "floats.", "start": 0.24, "end": 0.91}
  ]
}
```

## One clock for picture, sound and captions

- The exact narration is the nonempty VO lines joined by single spaces. Run `build_shotlist.py` with the matching alignment. Each shot contains its own word windows on the master clock. The default tail is 0.25 s. Specify `--duration` for a fixed delivery length. A leading silent shot needs real silence at the start of the audio. Estimated word rates are suitable for planning only.
- If editing the voice, move the timestamps with every edit. Align short words by listening to the isolated track. Trim the highlight at the end of a phrase rather than keeping it active over an audible pause. Avoid changing shot starts to adjust sound effects.
- Add a low environmental bed when it helps place the camera. Synchronize one or two distinctive effects to actual contact, movement or a reveal. With `--sfx-dir sfx`, `sfx: whoosh, splash@0.35` plays `sfx/whoosh.wav` on the cut and `sfx/splash.wav` 350 ms later. MP3, OGG, FLAC, M4A and AAC are also supported. Missing cues are reported. Use licensed audio or original foley.
- `mix_final.py` uses the rendered duration, pads the voice tail, ducks optional music and targets −14 LUFS with −1.5 dBTP. `--music-db` and `--sfx-db` are input gains, so listen to the mix and measure the output. Keep a clean 1080×1920 MP4 with the full soundtrack.

## Caption pass

`caption_video.py` uses Pillow with the bundled [Montserrat variable font](../assets/fonts/Montserrat.ttf) at Black weight. The [font license](../assets/fonts/OFL.txt) travels with it. One line sits at about 77% of frame height. Keep hands, cutaway edges and key labels clear of that band. The highlight is yellow on the active word and white elsewhere, with a dark outline and shadow. The underlying AAC stream is copied.

For deliberate pacing pass `--phrases phrases.txt` with the entire read in order, one to three words per line. Retain the question mark and all spoken words. The opening of the demo uses these groups.

```text
WHEN THE RIVER
FLOODS
THIS HOUSE FLOATS
ON A HOLLOW
CONCRETE BOX
```

Otherwise the tool groups automatically at shot boundaries, pauses, punctuation and length limits. Review fast transitions at phone size. If the clean master and its aligned shot list exist, a caption revision only needs this pass and verification.

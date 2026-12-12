# Audio: voice, music, sound effects, mix

## Narration with ElevenLabs
- **Plan:** the free plan is non-commercial. A monetized channel needs a paid plan (Starter or above). A 35 s Short is about 500 characters, so check the current credits and terms on elevenlabs.io before publishing.
- **Voice:** pick a library voice, or clone **your own** voice. Never clone or imitate another creator's voice; "sound-alike" voices of real YouTubers invite takedowns and hurt your channel's identity. Use one voice for every Short. Consistency is part of the brand.
- **Delivery:** calm, clear, slightly brisk and matter-of-fact, like a teacher who knows something surprising. No hype voice.
- **Settings in `scripts/elevenlabs_tts.py`:**
  - stability 0.55 (lower is more expressive)
  - similarity 0.8
  - style 0.15
  - speed 1.05
  - `--seed` makes retakes repeatable
- **Fixes:**
  - Mispronounced word: spell it phonetically in the VO line, or use an ElevenLabs pronunciation dictionary.
  - Pause in the wrong place: change the punctuation.
  - Re-run only after editing the script, then rebuild `shots.json` so timings match.
- **Without ElevenLabs:** record yourself (a quiet room and a USB mic). Name the file `voice.mp3` and use `build_shotlist.py` without `--alignment`. Adjust shot times in `shots.json` if needed.

## Music
- **Source:** licensed library music only, such as Epidemic Sound, Artlist or YouTube Audio Library. Trending songs get claimed or muted.
- **Mood by topic:**
  - mysterious or tense for true stories, crime and danger
  - light and whimsical for animals and DIY
  - cinematic or medieval for history
  - soft and curious for body and science
- **Mix:** low under the voice. `mix_final.py` sets it 20 dB down and ducks it further while the narrator speaks (`--music-db`).

## Sound effects
- Put a sound on **every visible action**. That's what makes the squeamish moments land:
  - squelch, crack, pop, stretch, drip
  - whoosh on fast camera moves
  - impact on `zoom_impact` shots
  - heartbeat or low drone for tension
- Try one beat of **silence** right before the payoff line.
- **Sources:** Epidemic Sound, Artlist, Freesound (check each licence), or your own recordings (foley: celery snaps, wet cloth, knuckle cracks).
- **Name the files after the script's cues** (`sfx/whoosh.wav`, `sfx/skin_stretch.mp3`). `mix_final.py` places each cue at the start of its shot. For finer timing, edit the shot's `start` in `shots.json` or place effects by hand in an editor.

## Final mix targets (`scripts/mix_final.py`)
- Voice on top, music ducked, effects at -6 dB, loudness normalized to -14 LUFS, true peak -1.5 dB.
- 1080×1920, H.264, AAC 192 kbps, 30 fps (or the shot list's fps).
- `--quality best` gives a slower, higher-quality encode for the final upload. The default is fast for drafts.

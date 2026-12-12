---
name: 3d-explainer-shorts
description: Plan, script, animate and finish original vertical 3D explainers for X, Shorts, Reels or TikTok. Use for Zack D. Films-style storytelling, realistic Blender cutaways, camera choreography, local Kokoro or ElevenLabs narration, sound design, and captions that highlight each spoken word. Also handles ideas, shot lists, short proofs of concept and caption-only revisions.
---

# 3D Explainer Shorts

Show one surprising question in the opening frame. Let viewers see the mechanism and its consequence. End on a visual payoff that leads back to the opening.

## Choose the deliverable

- **Ideas, script or storyboard** — Stop at the requested stage. Use [style and hooks](references/style-guide.md) and [script writing](references/script-writing.md).
- **Demo** — Prove the hardest reveal in a short, fully animated sequence. The [floating-house script](assets/floating_house.md) and [matching Blender builder](assets/builders/floating_house.py) are an executable example. Use the subject and duration the user requested.
- **Finished video** — Build and animate the actual subject, render it, mix sound, caption and verify the MP4. A studio placeholder or a list of steps is an animatic. Keep a fresh project directory and preserve earlier versions. When extending an approved demo, retain its opening, timing and look where the story allows.
- **Caption change** — Go straight to the caption pass with the clean master and its original word timings. Preserve the camera edit, voice and sound. If only a burned-in export exists, look for clean plates or an editable master before adding text.

Examples run from the skill folder with Python 3 in an active environment. In a user project, resolve scripts and assets from this skill and put outputs in the project. Change the paths below accordingly.

## Story and timing

1. Check factual claims and keep the supporting URLs in `SOURCES:`. Use independent corroboration for sensitive or disputed claims. Label fiction. Use original designs and authorized voices and assets.
2. Use [the template](assets/script_template.md) or adapt the user's script. A typical 30–40 second Short has 75–110 words and 8–14 visual beats. For a different duration, follow the brief and measured audio. Show one new fact per shot. A camera can carry the viewer across two lines when their action is continuous.
3. Run `python scripts/check_script.py my_short.md`. Use `--demo` for short tests. Fix factual, parsing and timing issues. Treat format preferences as defaults.
4. Choose one narrator from [audio and timing](references/audio.md). Use the requested voice when available. Local English Kokoro needs no paid key. With ElevenLabs, check the text and character count using `--dry-run` before spending credits. Keep keys in environment variables and identify the actual voice used.

```bash
# Local option. Writes voice.wav and alignment.json.
python scripts/kokoro_tts.py my_short.md --voice am_michael --out-dir build

# Alternative with ELEVENLABS_API_KEY set. Writes voice.mp3 and alignment.json.
python scripts/elevenlabs_tts.py my_short.md --voice-id "$VOICE_ID" --out-dir build --dry-run
# Remove --dry-run for the requested synthesis.
```

```bash
python scripts/build_shotlist.py my_short.md --alignment build/alignment.json --out build/shots.json
```

The edit uses seconds from the start of the final voice track. For a fixed length add `--duration 30` or the requested seconds. If speech runs long, revise the read before rendering. Without alignment, use the estimated shot list only for planning. Rebuild timings after any cut, speed change or inserted pause in the voice track.

## Build the film

Use [the Blender pipeline](references/blender-pipeline.md) to write a project-specific `scene.py` with `build(scene, data)`. Design real geometry, materials, light, moving parts and camera paths for this story. A prompt in a shot list alone creates no meshes. For cinematic work, use the physical setting, show the hidden part in section, then demonstrate what it does in context. Keep the critical action above the caption band. Preserve a vibrant grade if the demo already has one.

```bash
blender --background --factory-startup --python-exit-code 1 --python scripts/blender_setup_scene.py -- \
  --shots build/shots.json --builder scene.py --audio build/voice.wav \
  --engine cycles --samples 16 --out build/short.blend --preview
```

Use `voice.mp3` throughout for ElevenLabs. Run trusted local builders only. Inspect the small previews and both sides of hard cuts. Correct focus, collisions, empty space, materials and the loop. For the animation repeat the command with `-a` immediately **before** the standalone `--`. Omit `--preview` on that run. The legacy setup without `--builder` provides an EEVEE studio with a placeholder for blocking only.

## Finish and verify

Cut sound to visible actions. Add licensed effects with `--sfx-dir sfx` and optional music with `--music music.wav`. A cue like `splash@0.35` starts 0.35 seconds after its shot begins.

```bash
python scripts/mix_final.py --frames build/render --voice build/voice.wav --shots build/shots.json \
  --quality best --out build/clean.mp4
python scripts/caption_video.py --video build/clean.mp4 --shots build/shots.json --out build/final.mp4
python scripts/verify_export.py --video build/final.mp4 --clean build/clean.mp4 \
  --shots build/shots.json --sheet build/review.jpg
```

The mobile caption pass uses Montserrat Black, one to three uppercase words, a dark outline and yellow on the spoken word only. It copies the audio. For exact phrase breaks use `--phrases phrases.txt` as described in [audio and timing](references/audio.md). Respect requests for different styling or a clean export.

Review the sheet and actual motion at phone size. Check the first word, a fast phrase, a pause, the last word and the join back to frame one. Follow [delivery checks](references/publishing.md). Deliver the requested files with the finished MP4 first. Separate illustrative effects from physical simulations in production notes. Publishing is a separate action requiring user authorization.

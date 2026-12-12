# 3d-explainer-shorts

A Claude skill for making faceless **3D-animated explainer Shorts**: one surprising question answered visually in about 35 seconds. This is the format made popular by channels like Zack D. Films. It uses **Blender** for animation and **ElevenLabs** for narration.

## What it does
- Generates and scores video ideas and hooks.
- Writes scripts in a strict, checkable format (hook, setup, mechanism, payoff), with titles and emoji.
- Checks scripts automatically (length, hook, one fact per shot, sources, no call to action).
- Creates the narration with ElevenLabs, including word timings.
- Builds a timed shot list.
- Sets up a ready-to-animate Blender scene: 9:16 EEVEE, studio backdrop, lights, a depth-of-field camera with per-shot moves and hard cuts, shot markers, notes, and the voiceover on the timeline.
- Mixes the final video: voice, ducked music, timed sound effects, loudness-normalized 1080×1920 MP4.

## Install
- **Claude Code:** copy this folder to `~/.claude/skills/3d-explainer-shorts/` (or `.claude/skills/` in a project).
- **Claude apps:** upload the zip under Settings › Capabilities › Skills, if your plan and organization allow it.

## Requirements
- Python 3.9+ (scripts use only the standard library, except the Blender script, which runs inside Blender)
- [Blender](https://www.blender.org) 4.2+ (tested on 5.3)
- [ffmpeg](https://ffmpeg.org) on your PATH
- An [ElevenLabs](https://elevenlabs.io) API key (paid plan for monetized use), set as `ELEVENLABS_API_KEY`

## Quick start
```bash
cp assets/script_template.md my_short.md            # write your script
python scripts/check_script.py my_short.md          # fix any FAIL
python scripts/elevenlabs_tts.py my_short.md --voice-id <VOICE_ID> --out-dir build/
python scripts/build_shotlist.py my_short.md --alignment build/alignment.json --out build/shots.json
blender --background --python scripts/blender_setup_scene.py -- \
    --shots build/shots.json --audio build/voice.mp3 --out build/short.blend
# open build/short.blend, replace the placeholder, animate, Render Animation
python scripts/mix_final.py --frames build/render --voice build/voice.mp3 \
    --shots build/shots.json --music music/track.mp3 --sfx-dir sfx/ --out build/final.mp4
```

## Folder layout
```
SKILL.md                    instructions Claude follows
references/                 style guide, script writing, Blender, audio, publishing
assets/                     script template + a complete example script
scripts/                    check_script, elevenlabs_tts, build_shotlist,
                            blender_setup_scene, mix_final (+ shared parser)
```

## Please use it responsibly
Copy the *format*, not another creator's characters, watermark, voice or music. Fact-check every claim, label fiction, and use only assets and voices you have the rights to.

Not affiliated with Zack D. Films, Blender or ElevenLabs.

# 3d-explainer-shorts

A skill for producing original, vertical 3D explainers for X, Shorts, Reels and TikTok. It covers scripting, Blender camera work and cutaways, measured voice timing, sound design, mobile captions and export checks.

Choose **local Kokoro** for English narration without an API key, or **ElevenLabs** with your own account. The included floating-house example builds and animates a real two-shot Blender scene. For another subject the agent authors a matching scene builder. A text prompt alone does not generate finished geometry.

## Install

Copy this folder to `~/.claude/skills/3d-explainer-shorts/` for Claude Code or `~/.codex/skills/3d-explainer-shorts/` for Codex. For project-local Claude Code use `.claude/skills/3d-explainer-shorts/`. Keep the folder structure intact, including the font and its license.

## Requirements

- Python 3.10–3.12 is recommended for the complete local workflow. Planning, ElevenLabs, mixing and verification use the standard library. Caption rendering needs Pillow with FreeType.
- Blender 4.2+ with its bundled Python. The example was tested on Blender 5.2.2. Use the full Blender executable path if it is missing from your shell.
- FFmpeg with libx264 and ffprobe on the PATH.
- Local narration needs Kokoro, English language data and a first download of model and voice weights. Alternatively set `ELEVENLABS_API_KEY` and `VOICE_ID` in your environment and use the ElevenLabs commands in [SKILL.md](SKILL.md).

## Run the cutaway demo

Use an active Python environment in this folder. The test uses a local narrator and procedural geometry. It needs no paid media or external scene files.

```bash
python -m pip install "Pillow>=10" "kokoro==0.9.4"
python -m spacy download en_core_web_sm
python scripts/check_script.py assets/floating_house.md --demo
python scripts/kokoro_tts.py assets/floating_house.md --speed 0.93 --pause 0.28 --out-dir build/house
python scripts/build_shotlist.py assets/floating_house.md --alignment build/house/alignment.json \
    --out build/house/shots.json
blender --background --factory-startup --python-exit-code 1 --python scripts/blender_setup_scene.py -a -- \
    --shots build/house/shots.json --builder assets/builders/floating_house.py --engine cycles \
    --samples 12 --audio build/house/voice.wav --out build/house/short.blend
python scripts/mix_final.py --frames build/house/render --voice build/house/voice.wav \
    --shots build/house/shots.json --quality best --out build/house/clean.mp4
python scripts/caption_video.py --video build/house/clean.mp4 --shots build/house/shots.json \
    --out build/house/final.mp4
python scripts/verify_export.py --video build/house/final.mp4 --shots build/house/shots.json \
    --clean build/house/clean.mp4 --sheet build/house/review.jpg
```

For quick stills, remove `-a` and add `--preview` after the other script arguments. Use a fresh build directory when changing the timing or shot count. The example includes voice only. Add `--sfx-dir` and optional `--music` to the mix with your own licensed media.

## Adapt the workflow

- Start from [the script template](assets/script_template.md) and [the Blender production notes](references/blender-pipeline.md). The default EEVEE studio without a builder is useful for blocking.
- Change [caption grouping](references/audio.md) without rendering again. Keep the clean MP4 and word-aligned shot list. The caption pass preserves the finished audio.
- Run `python -m unittest discover -s tests -v` with Pillow and FFmpeg installed. NumPy enables the optional synthetic Kokoro test. Tests make no paid requests.

The [Montserrat font](https://github.com/google/fonts/tree/main/ofl/montserrat) is bundled under its [SIL Open Font License](assets/fonts/OFL.txt). Use original artwork, licensed assets and a permitted voice. Verify claims before publication. This project is independent of Zack D. Films, Blender and ElevenLabs.

# 3d-explainer-shorts

Create vertical 3D explainers for YouTube Shorts, Reels, TikTok and X. This skill covers scripting, Blender animation, sound design, word-by-word captions and export checks.

<p align="center">
  <a href="https://cdn.jsdelivr.net/gh/kevin-vaghasiya/3d-explainer-shorts@cc1a3d6a17a468f8d7f1842de0026cf8e6c0e7af/docs/demo/river-house.mp4">
    <img src="docs/demo/river-house.webp" width="252" alt="A house rises with the floodwater. A cutaway reveals its hollow concrete foundation.">
  </a><br>
  <strong>How Can a House Float?</strong><br>
  <a href="https://cdn.jsdelivr.net/gh/kevin-vaghasiya/3d-explainer-shorts@cc1a3d6a17a468f8d7f1842de0026cf8e6c0e7af/docs/demo/river-house.mp4">▶ Watch with sound (30 seconds)</a> · <a href="https://raw.githubusercontent.com/kevin-vaghasiya/3d-explainer-shorts/main/docs/demo/river-house.mp4">Download MP4 (1080p, 9.7 MB)</a>
</p>

The full demo uses custom Blender scenes. The [two-shot example below](#run-the-cutaway-demo) shows how to lift the house and reveal its foundation. For a new subject, the agent writes a Blender scene builder to match your script.

Choose **local Kokoro** for English narration without an API key, or **ElevenLabs** with your own account.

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

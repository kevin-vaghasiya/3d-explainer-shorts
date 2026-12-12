---
name: 3d-explainer-shorts
description: Plan, script and produce faceless 3D-animated explainer Shorts in the style made popular by channels like Zack D. Films (one surprising question answered visually in about 35 seconds), using Blender for animation and ElevenLabs for narration. Use this skill whenever the user wants video ideas, hooks, scripts, titles, shot lists, storyboards, voiceovers, Blender scene setup, sound design, final assembly or a publishing checklist for 3D explainer Shorts, Reels or TikToks ("how stitches work" style, "what if" animations, body and medical explainers, weird history, animal rescues, how-things-work), even if they don't name Zack D. Films, Blender or ElevenLabs.
---

# 3D Explainer Shorts

This format wins on one simple idea: **one surprising question, answered visually in about 35 seconds, ending where it began.** The hook is a picture in frame one, every narration line gets its own shot, the answer is the last line, and the video cuts so it loops. Everything in this skill serves that structure.

The pipeline is: idea → research → script → check → voice → timed shot list → Blender scene → animate and render → mix → publish. Do as much of it as the user asks for. Someone asking for "10 ideas" wants ideas, not a render pipeline.

## Files in this skill

| File | Read it when |
| --- | --- |
| `references/style-guide.md` | Choosing topics and hooks; deciding how a Short should look, sound and feel |
| `references/script-writing.md` | Writing or fixing a script, title or emoji |
| `references/blender-pipeline.md` | Setting up Blender, characters, assets, animating, rendering |
| `references/audio.md` | ElevenLabs voice, music and sound effects, final mix |
| `references/publishing.md` | Before publishing: QA, cross-posting, metrics, monetization rules, originality |
| `assets/script_template.md` | Starting a new script (copy it) |
| `assets/example_short.md` | A complete, passing example script |
| `scripts/*.py` | The automation below; each one has `--help` |

## Workflow

### 1. Pick the idea
Read `references/style-guide.md`. A good idea passes the **topic test**: a stranger can't guess the answer, the answer can be *shown* (not just said), and frame one can show the question happening. Suggest ideas with their hook frame, for example: *"How Stitches Work: a needle pierces skin in cross-section."*

### 2. Research and fact-check
These Shorts reach millions of people. Before writing, find the facts and record the links in the script's `SOURCES:`. Use two independent sources for body, medical, safety and true-crime claims. If a claim is disputed, say "scientists think..." in the script rather than stating it as fact. Never invent statistics, quotes or events. If the user asks for a made-up story, label it fiction.

### 3. Write the script
Copy `assets/script_template.md` and follow `references/script-writing.md`. Targets: 75–110 words of narration (about 30–40 s), one short hook sentence, one fact per shot, about 8–14 shots, and the answer on the last line with no call to action.

### 4. Check the script
```bash
python scripts/check_script.py my_short.md
```
Fix every FAIL. Fix WARNs unless there's a good reason. Show the user the result.

### 5. Generate the voiceover (ElevenLabs)
```bash
export ELEVENLABS_API_KEY=...        # the user's key; never write it into files
python scripts/elevenlabs_tts.py my_short.md --voice-id <VOICE_ID> --out-dir build/
```
This produces `build/voice.mp3` and `build/alignment.json`, which holds word timings. Run `--dry-run` first to show the exact text and its character cost. See `references/audio.md` for voice choice and settings. A monetized channel needs a paid ElevenLabs plan. Only use library voices or the user's own cloned voice, never a clone of another creator.

### 6. Build the timed shot list
```bash
python scripts/build_shotlist.py my_short.md --alignment build/alignment.json --out build/shots.json
```
With the alignment, each shot cuts exactly when its line starts. Without it, timings are estimated, which is fine for planning.

### 7. Set up the Blender scene
```bash
blender --background --python scripts/blender_setup_scene.py -- \
    --shots build/shots.json --audio build/voice.mp3 --out build/short.blend [--preview]
```
This creates a 1080×1920 EEVEE scene with:
- a studio backdrop and soft three-point lights
- a depth-of-field camera keyframed per shot, with a hard cut at each shot boundary
- shot markers on the timeline
- a `SHOT_NOTES` text block
- the voiceover on the sequencer
- a placeholder subject

The user then replaces the placeholder with real characters and props and animates the action (`references/blender-pipeline.md`), and renders PNG frames to `//render/`.

### 8. Mix and export
```bash
python scripts/mix_final.py --frames build/render --voice build/voice.mp3 --shots build/shots.json \
    --music music/track.mp3 --sfx-dir sfx/ --out build/final.mp4
```
The music is ducked under the voice, sound effects land at the start of their shots, and loudness is set to -14 LUFS for a 1080×1920 H.264 file. Missing sound-effect files are listed, not fatal.

### 9. QA and publish
Go through the checklist in `references/publishing.md` before uploading.

## Script format, in brief
```
TITLE: How Splinters Get Unstuck 😲
TOPIC_TYPE: body          # body, objects, what_if, animals, true_story, history, psychology, diy, fiction
FICTION: no
SOURCES:
- https://...
---
[SHOT 1 | hook | push_in | sfx: whoosh, skin_stretch] What the viewer sees.
VO: What the narrator says.
```
- **Beats:** `hook`, `setup`, `mechanism`, `proof`, `twist`, `payoff`.
- **Camera moves:** `static`, `push_in`, `pull_out`, `orbit`, `pan_left`, `pan_right`, `crane_up`, `crane_down`, `zoom_impact`, `shake`.
- **Sound-effect names** become file names in the mix (for example, `whoosh` → `sfx/whoosh.wav`).

## Ground rules, and why
- **Make it original.** Copy the *structure*, not another channel's characters, watermark, voice, music or titles. Platforms refuse to pay for templated copies, and audiences notice. Give the user's channel its own signature, such as a mascot, a recurring character or a hidden easter egg.
- **Be accurate.** A wrong medical or safety "fact" at this scale does real harm and can get a channel penalized.
- **Imply gore, don't show it.** Squeamish works, gratuitous doesn't. Blur or cut away from graphic moments and keep a clear "how it works" story around them. Shock for its own sake isn't monetizable.
- **Label fiction** in the title, for example "(fiction)".
- **Credentials stay in environment variables.** Never paste API keys into scripts, files or chat logs.

## Adapting to what the user has
- **No ElevenLabs key:** write the script, run `--dry-run`, and estimate timings with `build_shotlist.py`. They can record their own voice and rerun once they have the audio.
- **No Blender yet:** deliver the script, shot list and a storyboard table (shot, time, visual, camera, sound) to hand to a freelance animator.
- **Only ideas or only scripts wanted:** stop there. Offer the next step in one line.

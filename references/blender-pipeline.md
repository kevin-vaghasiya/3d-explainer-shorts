# Blender pipeline

`scripts/blender_setup_scene.py` builds the scene. It was tested with Blender 5.3 (the `bpy` module) and is written to also work on 4.2+.

## What the setup script creates
- 1080×1920, at the shot list's fps, frames 1 to N, EEVEE, AgX colour, PNG output to `//render/frame_####.png`.
- `Backdrop`: a seamless curved floor-to-wall mesh with a neutral grey matte material.
- `Key_Light` (warm), `Fill_Light` (cool) and `Rim_Light` area lights, all aimed at `LIGHT_TARGET`.
- `Short_Cam` with depth of field focused on `CAM_TARGET`. Each shot has its own keyframed move and a new angle, with a hard cut at each shot boundary.
- A timeline marker per shot (`S03 mechanism zoom_impact`) and a `SHOT_NOTES` text block (Scripting workspace) with each shot's frames, visual, narration and sound cues.
- The voiceover on the sequencer, so you can scrub and animate to the words.
- `REPLACE_ME_Subject`: a placeholder at the camera target.

Flags: `--samples` (EEVEE quality), `--fstop` (lower means a blurrier background), `--preview` (one still per shot to `//preview/`).

## Your job after the setup script
1. **Replace the placeholder** with the shot's subject, at or near the origin (the camera looks at about z = 1 m). Move `CAM_TARGET` if a shot needs a different focus point. Keyframe it per shot so other shots aren't affected.
2. **Animate the action** in each shot's frame range: use the markers and `SHOT_NOTES`.
3. **Adjust the camera keys** if a move fights the action. The script gives a good default, not a final edit.
4. **Render:** Render > Render Animation, which writes PNG frames. Then run `scripts/mix_final.py`.

## Characters and assets (check each licence before commercial use)
- **People:**
  - MPFB (MakeHuman for Blender, free)
  - Human Generator (paid add-on)
  - Character Creator or MetaHuman, imported
  - Simple stylized characters you model once and reuse
- **Animation:** Mixamo (free auto-rigging and motion clips; import FBX), Blender's NLA editor to blend clips, and Cascadeur for fast physics-based posing.
- **Props, HDRIs, textures:** Poly Haven (CC0), BlenderKit, Sketchfab (filter by licence).
- **Effects:** Blender fluid/smoke, or EmberGen for fire and smoke.
- **Body cross-sections:** model a simple slab of skin layers (epidermis, fat, muscle) as stacked, bevelled blocks with subsurface materials. Reuse it across every "inside the body" Short.

## Look recipe
- **Materials:** Principled BSDF, roughness 0.4–0.6, a little subsurface on skin, saturated but not neon colours.
- **Light:** soft and big (large area lights), warm key, cool fill, and a rim to separate the subject from the backdrop.
- **Camera:** 35–85 mm, f/2–4 depth of field, always moving. Push in on the key word of each line.
- **Cross-section or x-ray:** a Boolean or cutter object to slice the model, or a second "x-ray" material (emission + transparency) switched on per shot.

## Speed tips (a daily Short needs a kit, not a fresh build)
- Save a **scene kit** `.blend`: backdrop, lights, camera rig, your characters, common props. Use File > Link/Append from it.
- Use **EEVEE**, not Cycles. Per frame, it takes seconds instead of minutes. About 35 s at 30 fps is roughly 1,050 frames.
- Render at 50% resolution for drafts. Use `--preview` stills to check framing before a full render.
- Keep backgrounds plain. It matches the look and renders fast.
- A GPU matters more than a CPU for EEVEE.

## Hiring help
A freelance animator needs the script, `shots.json`, the `.blend` from the setup script and the voiceover. For reference, one top channel pays animators about $1,000 per 20–45 s clip. A new channel should start with its own simple kit instead.

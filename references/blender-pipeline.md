# Building the animation

## Decide what moves

For each beat, mark the **visible change**, the **word that triggers it**, and the **object the viewer should follow into the next shot**. Choose a camera path that exposes that change. For a physical mechanism, show contact, movement and consequence in that order. A zoom on an inert model rarely explains a process.

The [two-shot builder](../assets/builders/floating_house.py) is a compact working example of these decisions. It models a house, its hollow hull, fixed posts, footings, water and landscape directly in Blender. The river level and floating assembly have separate tracks. A near section of river and a concrete wall disappear together at a camera cut. The visible water underneath follows the hull. This is an illustration with keyframed water and simplified scenery.

For a longer film, vary the scale and the kind of evidence. The 30-second floating-house edit used these beats. Adapt their purpose to the new subject.

| Time | Visual question | Shot design |
| --- | --- | --- |
| 0–5 s | How can it float? | Dive from a wide exterior to the rising waterline. Swing back as the house lifts, then cut under the porch to the hollow box. |
| 5–11 s | Why does shape matter? | Drop a block into a pool. Show an equal volume of concrete forming a hollow hull. Follow the surface as it displaces water. |
| 11–16 s | Why doesn't it drift? | Return to the house. Show the lift in section, then track a loose bath toy moving past the stationary posts. |
| 16–20 s | What holds it there? | Follow a fixed post from its buried footing to the moving collar. Use the sliding contact as the focus target. |
| 20–25 s | Do the utilities work? | Show a hose bending, then cut from the fitting to running water at the sink. |
| 25–30 s | What happens afterward? | Show touchdown on the supports. Pull out to the opening composition, matching the next frame's water direction. |

## Builder contract

Run Blender in a new background process with `--factory-startup`. Use a new output directory for each edit. `--builder` runs a trusted local Python file. Author that file for the current topic, using the example only for techniques that apply. Sibling helpers can be imported by name. Resolve textures relative to the builder's `__file__`.

- Define `build(scene, data)`. The scene is empty of objects, with AgX, 1080×1920 PNG output, fps, markers, a `SHOT_NOTES` text block and optional packed narration already set. Create the world, lighting, subject, moving parts and a linked camera. Assign `scene.camera`. The launcher saves the result.
- `data` is the parsed shot list. The project runs from frame 1 **through** `data["frame_end"]`. Each shot occupies `range(shot["start_frame"], shot["end_frame"])` with an **exclusive** end. Each aligned shot has `words` with `word`, `start` and `end` in absolute seconds. Convert to Blender frames with `1 + round(t * data["fps"])`. Handle missing times in animatics.
- At a hard cut, bind a new camera with `scene.timeline_markers.new(name, frame=start).camera = camera`. Keep the same axis, point of interest or travel direction across a cut when possible. For a continuous move, key at least the approach, the reveal and the exit. Follow an animated focus object or key focus distance with the lens. Let the action breathe when a part makes contact.
- Model the inside of the object, including wall thickness, fasteners, hidden surfaces and moving joints. A removable front section often reads more clearly than global transparency. Match the exterior materials and object scale across angles. Parent moving parts to one assembly and leave stationary supports in world space.
- Use realistic bevels, surface roughness, varying texture scale and soft contact shadows. Separate the foreground, mechanism and background by depth and value. Give the viewer one bright accent to follow. Use sunlight plus an environment for daylight, or large warm key and cool fill lights in a studio. Protect detail in white trim and dark recesses.
- For people and complex props use properly licensed models with convincing proportions, joints and contact. For fluids or soft bodies, bake simulations where realistic interaction matters. For a schematic section, use explicit keyed motion. Do not claim simulated results from a staged demonstration.

## Preview, render and iterate

- `--engine cycles --device auto` prefers an available GPU and falls back to CPU. Use `--device gpu` to require a GPU or `--device cpu` for a portable test. Start around 12–24 samples with denoising, then inspect moving reflections, small gaps and texture flicker. Use `--engine eevee` for fast staging or a deliberately graphic look. No builder means a stock studio and a sphere for camera blocking.
- `--preview --preview-scale 25` saves one still per shot under `preview/`. The saved file retains 100% resolution. Use `-f 1,40,41,90` before the standalone `--` for selected full-resolution frames. Inspect the frame either side of every section change. Check the first and last together. Avoid blur streaks across cuts.
- Use `-a` in that same position for all frames. The launcher configures devices for this process only. To render an already edited project, use `blender --background build/short.blend -a` with the machine's configured device. Preserve user edits by avoiding any new setup run over that file.
- Render one contiguous PNG sequence in `render/`. For separate scene files share the same fps, color management, resolution, lighting references and global frame numbers. Use separate render folders for drafts. Only reuse completed frames whose camera, animation, materials and timing are unchanged.
- Measure a representative batch before estimating time. Preserve the clean master for caption-only revisions. Pack external assets or include their licensed dependencies with the project. Burn typography in the caption pass so spelling and word boundaries stay editable independently of the 3D render.

"""Build a vertical Blender project from shots.json.

With --builder, execute a trusted local Python file's build(scene, data) function.
The empty scene already has render settings, markers, SHOT_NOTES and optional
audio. The builder owns the world, lights, animated subject and scene.camera.
data is the original shots.json dictionary. Shot end_frame is exclusive.

Without --builder, create an animatic:
  - 1080x1920 (9:16) at the shot list's frame rate, AgX colour, PNG frame output to //render/
  - a seamless studio backdrop (cyclorama) and soft key / fill / rim area lights
  - a camera with depth of field, keyframed per shot (push-ins, orbits, pans, crane moves,
    zoom hits, shakes) and a hard cut at every shot boundary
  - a timeline marker per shot ("S03 mechanism zoom_impact") and a SHOT_NOTES text block
    with each shot's narration, visual and sound cues
  - the voiceover on the sequencer so you can animate to the words
  - placeholder subject 'REPLACE_ME_Subject' at the camera target: swap in your character/prop

Run with Blender (4.2+ or 5.x):
  blender --background --factory-startup --python-exit-code 1 --python scripts/blender_setup_scene.py -- \
      --shots build/shots.json --audio build/voice.mp3 --out build/short.blend
Or with the `bpy` Python module (pip install bpy):
  python scripts/blender_setup_scene.py --shots build/shots.json --out build/short.blend

Add --preview to also render one still per shot into //preview/ for a quick look.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import runpy
import sys
from pathlib import Path

import bpy  # must come first: with the pip `bpy` module, bmesh/mathutils exist only after it loads
import bmesh
from mathutils import Vector

TARGET = Vector((0.0, 0.0, 1.0))      # where the subject sits / camera looks
BASE_DISTANCE = 5.0
BASE_HEIGHT = 0.45
BASE_LENS = 50.0
# A different angle on every cut keeps consecutive shots from looking alike.
ANGLE_CYCLE = [0, 28, -24, 12, -34, 20, -10, 38]
DIST_CYCLE = [1.0, 0.8, 1.15, 0.9, 1.05, 0.75]


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(description="Build a Blender scene for a 3D explainer Short")
    ap.add_argument("--shots", required=True, help="shots.json from build_shotlist.py")
    ap.add_argument("--audio", help="narration to pack and place on the sequencer")
    ap.add_argument("--out", default="build/short.blend")
    ap.add_argument("--builder", type=Path, help="trusted Python file defining build(scene, data)")
    ap.add_argument("--engine", choices=("eevee", "cycles"), default="eevee")
    ap.add_argument("--device", choices=("auto", "cpu", "gpu"), default="auto",
                    help="Cycles only. Auto prefers an available GPU and falls back to CPU.")
    ap.add_argument("--samples", type=int, default=64, help="render samples per pixel")
    ap.add_argument("--fstop", type=float, default=2.8, help="depth of field; lower = blurrier background")
    ap.add_argument("--seed", type=int, default=7, help="seed for camera shake")
    ap.add_argument("--preview", action="store_true", help="render one still per shot to //preview/")
    ap.add_argument("--preview-scale", type=int, default=25, help="preview resolution percentage (default 25)")
    args = ap.parse_args(argv)
    if args.samples < 1 or not 1 <= args.preview_scale <= 100:
        ap.error("Use a positive --samples count and a --preview-scale between 1 and 100.")
    return args


# ----------------------------------------------------------------------------- scene
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def cycles_device(request):
    if request == "cpu":
        return "CPU"
    # These are process preferences. Never save changes to the user's defaults.
    prefs = bpy.context.preferences.addons["cycles"].preferences
    available = {entry[0] for entry in prefs.get_device_types(bpy.context)}
    for backend in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
        if backend not in available:
            continue
        prefs.compute_device_type = backend
        prefs.get_devices()
        if any(d.type == backend for d in prefs.devices):
            for device in prefs.devices:
                device.use = device.type == backend
            print(f"Cycles GPU backend: {backend}")
            return "GPU"
    if request == "gpu":
        raise RuntimeError("No Cycles GPU found. Try --device auto or --device cpu.")
    print("No Cycles GPU found. Using CPU.")
    return "CPU"


def setup_render(scene, fps, frame_end, args):
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
    r.fps, r.fps_base = int(fps), 1.0
    scene.frame_start, scene.frame_end = 1, max(1, int(frame_end))
    r.use_sequencer = False  # Render the camera. The sound strip is for timeline playback.
    if args.engine == "cycles":
        r.engine = "CYCLES"
        scene.cycles.device = cycles_device(args.device)
        scene.cycles.samples = args.samples
        scene.cycles.use_denoising = True
    else:
        try:
            r.engine = "BLENDER_EEVEE_NEXT"  # Blender 4.2
        except TypeError:
            r.engine = "BLENDER_EEVEE"
        for attr, val in (("taa_render_samples", args.samples), ("taa_samples", 16),
                          ("use_gtao", True), ("use_raytracing", True)):
            if hasattr(scene.eevee, attr):
                setattr(scene.eevee, attr, val)
    try:
        scene.view_settings.view_transform = "AgX"
        for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
            try:
                scene.view_settings.look = look
                break
            except TypeError:
                continue
    except TypeError:
        pass
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.filepath = "//render/frame_"


def make_world(scene):
    world = bpy.data.worlds.new("Studio_World")
    scene.world = world
    try:
        world.use_nodes = True
    except AttributeError:
        pass
    nt = world.node_tree
    bg = nt.nodes.get("Background") or nt.nodes.new("ShaderNodeBackground")
    out = nt.nodes.get("World Output") or nt.nodes.new("ShaderNodeOutputWorld")
    if not bg.outputs["Background"].links:
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    bg.inputs["Color"].default_value = (0.035, 0.037, 0.045, 1.0)
    bg.inputs["Strength"].default_value = 0.5


def material(name, color, roughness=0.6, subsurface=0.0):
    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except AttributeError:
        pass
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        for key in ("Subsurface Weight", "Subsurface"):
            if key in bsdf.inputs:
                bsdf.inputs[key].default_value = subsurface
                break
    mat.diffuse_color = (*color, 1.0)
    return mat


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def make_backdrop():
    """Seamless floor-to-wall curve, the clean 'studio' look of the format."""
    profile = [(-12.0, 0.0), (2.0, 0.0)]
    radius = 3.0
    for i in range(1, 13):  # quarter circle from floor to wall
        t = (math.pi / 2) * i / 12
        profile.append((2.0 + radius * math.sin(t), radius - radius * math.cos(t)))
    profile.append((2.0 + radius, 14.0))
    mesh = bpy.data.meshes.new("Backdrop")
    bm = bmesh.new()
    half = 18.0
    rows = [[bm.verts.new((x, y, z)) for (y, z) in profile] for x in (-half, half)]
    for i in range(len(profile) - 1):
        bm.faces.new((rows[0][i], rows[0][i + 1], rows[1][i + 1], rows[1][i]))
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj = link(bpy.data.objects.new("Backdrop", mesh))
    obj.data.materials.append(material("Backdrop_Mat", (0.50, 0.52, 0.56), roughness=0.85))
    return obj


def make_placeholder_subject():
    mesh = bpy.data.meshes.new("REPLACE_ME_Subject")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=0.6)
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj = link(bpy.data.objects.new("REPLACE_ME_Subject", mesh))
    obj.location = TARGET
    obj.data.materials.append(material("Clay_Skin", (0.80, 0.55, 0.45), roughness=0.45, subsurface=0.2))
    return obj


def empty(name, loc):
    obj = link(bpy.data.objects.new(name, None))
    obj.location = loc
    obj.empty_display_size = 0.3
    return obj


def track_to(obj, target):
    c = obj.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"


def make_lights():
    aim = empty("LIGHT_TARGET", TARGET)
    rigs = [  # name, location, watts, size, colour
        ("Key_Light", (-3.2, -3.0, 4.2), 650, 3.0, (1.0, 0.92, 0.84)),
        ("Fill_Light", (3.6, -2.4, 2.0), 160, 4.0, (0.84, 0.90, 1.0)),
        ("Rim_Light", (0.6, 3.4, 3.6), 450, 2.0, (1.0, 1.0, 1.0)),
    ]
    for name, loc, watts, size, color in rigs:
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.size, data.color = watts, size, color
        obj = link(bpy.data.objects.new(name, data))
        obj.location = loc
        track_to(obj, aim)


def make_camera(scene, fstop):
    target = empty("CAM_TARGET", TARGET)
    data = bpy.data.cameras.new("Short_Cam")
    data.lens = BASE_LENS
    data.sensor_width = 36
    data.clip_end = 200
    data.dof.use_dof = True
    data.dof.focus_object = target
    data.dof.aperture_fstop = fstop
    cam = link(bpy.data.objects.new("Short_Cam", data))
    track_to(cam, target)
    scene.camera = cam
    return cam, target


# ----------------------------------------------------------------------------- camera moves
def framing(dist, az_deg, height, tx=0.0, tz=0.0):
    """Camera position and target for a framing around TARGET."""
    t = TARGET + Vector((tx, 0.0, tz))
    a = math.radians(az_deg)
    pos = t + Vector((dist * math.sin(a), -dist * math.cos(a), height))
    return pos, t


def move_keys(move, d, az, fps):
    """Return a list of (time_fraction_or_seconds, dist, az, height, lens, tx, tz)."""
    h, lens = BASE_HEIGHT, BASE_LENS
    if move == "push_in":
        return [(0, d, az, h, lens, 0, 0), (1, d * 0.68, az, h * 0.8, lens, 0, 0)]
    if move == "pull_out":
        return [(0, d * 0.68, az, h * 0.8, lens, 0, 0), (1, d, az, h, lens, 0, 0)]
    if move == "orbit":
        return [(0, d, az - 22, h, lens, 0, 0), (1, d, az + 22, h, lens, 0, 0)]
    if move == "pan_left":
        return [(0, d, az, h, lens, 0.9, 0), (1, d, az, h, lens, -0.9, 0)]
    if move == "pan_right":
        return [(0, d, az, h, lens, -0.9, 0), (1, d, az, h, lens, 0.9, 0)]
    if move == "crane_up":
        return [(0, d, az, -0.5, lens, 0, -0.3), (1, d, az, 1.8, lens, 0, 0.2)]
    if move == "crane_down":
        return [(0, d, az, 1.8, lens, 0, 0.2), (1, d, az, -0.2, lens, 0, -0.2)]
    if move == "zoom_impact":  # fast focal-length punch in the first 0.25 s, then a slow creep
        return [(0, d, az, h, 32, 0, 0), ("0.25s", d, az, h, 70, 0, 0), (1, d * 0.94, az, h, 72, 0, 0)]
    return [(0, d, az, h, lens, 0, 0), (1, d * 0.97, az, h, lens, 0, 0)]  # static (tiny drift) / shake


def key_camera(cam, target, frame, dist, az, height, lens, tx, tz):
    pos, t = framing(dist, az, height, tx, tz)
    cam.location, target.location = pos, t
    cam.data.lens = lens
    cam.keyframe_insert("location", frame=frame)
    target.keyframe_insert("location", frame=frame)
    cam.data.keyframe_insert("lens", frame=frame)


def animate_shots(cam, target, shots, fps, seed):
    rng = random.Random(seed)
    for i, sh in enumerate(shots):
        f0 = int(sh["start_frame"])
        f1 = max(f0, int(sh["end_frame"]) - 1)  # last frame of this shot; next shot keys f1+1 = hard cut
        az = ANGLE_CYCLE[i % len(ANGLE_CYCLE)]
        d = BASE_DISTANCE * DIST_CYCLE[i % len(DIST_CYCLE)]
        keys = move_keys(sh.get("camera", "static"), d, az, fps)
        for when, dist, a, h, lens, tx, tz in keys:
            if isinstance(when, str):  # seconds into the shot
                frame = min(f1, f0 + max(1, round(float(when[:-1]) * fps)))
            else:
                frame = f0 if when == 0 else f1
            key_camera(cam, target, frame, dist, a, h, lens, tx, tz)
        if sh.get("camera") == "shake":
            base_pos, _ = framing(d, az, BASE_HEIGHT)
            for k in range(1, min(f1 - f0, round(0.5 * fps)), 2):
                jitter = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * 0.06
                cam.location = base_pos + jitter
                cam.keyframe_insert("location", frame=f0 + k)
            cam.location = base_pos
            cam.keyframe_insert("location", frame=min(f1, f0 + round(0.5 * fps) + 1))


# ----------------------------------------------------------------------------- notes, audio
def add_markers_and_notes(scene, data):
    notes = [f"{data.get('title', '')}  |  {data.get('duration', 0)} s  |  fps {data.get('fps')}", ""]
    for sh in data["shots"]:
        label = f"S{sh['index']:02d} {sh['beat']} {sh['camera']}"
        scene.timeline_markers.new(label, frame=int(sh["start_frame"]))
        notes += [
            f"{label}   frames {sh['start_frame']}-{sh['end_frame'] - 1}   ({sh['start']:.2f}-{sh['end']:.2f} s)",
            f"  VISUAL: {sh.get('visual', '')}",
            f"  VO:     {sh.get('vo', '') or '(silent)'}",
            f"  SFX:    {', '.join(sh.get('sfx', [])) or '-'}",
            "",
        ]
    txt = bpy.data.texts.new("SHOT_NOTES")
    txt.write("\n".join(notes))


def add_voice(scene, audio):
    path = str(Path(audio).resolve(strict=True))
    se = scene.sequence_editor_create()
    # Empty strip collections are falsey. Blender 5 removed the old sequences name.
    coll = se.strips if hasattr(se, "strips") else se.sequences
    strip = coll.new_sound(name="VO", filepath=path, channel=1, frame_start=1)
    strip.show_waveform = True
    strip.sound.pack()


def build_custom(scene, data, path):
    path = path.resolve(strict=True)
    sys.path.insert(0, str(path.parent))  # allow helpers beside the builder
    try:
        build = runpy.run_path(str(path)).get("build")
        if not callable(build):
            raise ValueError(f"{path} must define build(scene, data).")
        build(scene, data)
    finally:
        sys.path.remove(str(path.parent))
    if scene.camera is None or scene.camera.type != "CAMERA" or scene.camera.name not in scene.objects:
        raise ValueError(f"{path} must link a camera and assign scene.camera.")


def render_previews(scene, shots, out_dir, scale):
    out_dir.mkdir(parents=True, exist_ok=True)
    r = scene.render
    saved = r.filepath, r.resolution_percentage, scene.frame_current
    try:
        r.resolution_percentage = scale
        for sh in shots:
            mid = (int(sh["start_frame"]) + int(sh["end_frame"]) - 1) // 2
            scene.frame_set(mid)
            r.filepath = str(out_dir / f"S{sh['index']:02d}.png")
            bpy.ops.render.render(write_still=True)
    finally:
        r.filepath, r.resolution_percentage, frame = saved
        scene.frame_set(frame)


def main():
    args = parse_args()
    data = json.loads(Path(args.shots).read_text(encoding="utf-8"))
    fps = int(data.get("fps", 30))
    shots = data["shots"]
    if not shots:
        raise ValueError("No shots in the shot list.")

    scene = reset_scene()
    scene.name = "Short"
    setup_render(scene, fps, data.get("frame_end", shots[-1]["end_frame"] - 1), args)
    add_markers_and_notes(scene, data)
    if args.audio:
        add_voice(scene, args.audio)
    if args.builder:
        build_custom(scene, data, args.builder)
    else:
        make_world(scene)
        make_backdrop()
        make_placeholder_subject()
        make_lights()
        cam, target = make_camera(scene, args.fstop)
        animate_shots(cam, target, shots, fps, args.seed)
    scene.frame_set(1)

    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    print(f"Saved {out}  | engine {scene.render.engine} | {len(shots)} shots | frames 1-{scene.frame_end} @ {fps} fps"
          f" | voiceover {'packed on sequencer' if args.audio else 'not added'}")

    if args.preview:
        render_previews(scene, shots, out.parent / "preview", args.preview_scale)
        print(f"Preview stills in {out.parent / 'preview'}")


if __name__ == "__main__":
    main()

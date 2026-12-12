"""Two-shot cutaway study for assets/floating_house.md. All geometry is local."""
import math
import random

import bpy
from mathutils import Vector


def material(name, color, roughness=.45, metal=0, grain=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    surface = nodes.get("Principled BSDF")
    surface.inputs["Base Color"].default_value = mat.diffuse_color
    surface.inputs["Roughness"].default_value = roughness
    surface.inputs["Metallic"].default_value = metal
    if grain:
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = grain
        noise.inputs["Detail"].default_value = 4
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Distance"].default_value = .32 / grain
        bump.inputs["Strength"].default_value = .42
        links.new(nodes.new("ShaderNodeTexCoord").outputs["Object"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs[0], surface.inputs["Normal"])
    return mat


def box(mat, at, size, parent=None, radius=.018):
    # Avoid a context operation for each piece of siding or roof trim.
    x, y, z = (n / 2 for n in size)
    verts = [(a, b, c) for c in (-z, z) for a, b in ((-x, -y), (x, -y), (x, y), (-x, y))]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i+1)%4, (i+1)%4+4, i+4) for i in range(4)]
    mesh = bpy.data.meshes.new(mat.name)
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new(mat.name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location, obj.parent = at, parent
    mesh.materials.append(mat)
    if radius:
        bevel = obj.modifiers.new("Soft edge", "BEVEL")
        bevel.width, bevel.segments = radius, 3
    return obj


def key(obj, attribute, frame, value):
    setattr(obj, attribute, value)
    obj.keyframe_insert(data_path=attribute, frame=frame)


def architecture(root, cut):
    blue = material("Painted cedar", (.013, .185, .273), grain=32)
    white = material("Ivory trim", (.92, .91, .82), .32)
    slate = material("Standing seam", (.026, .044, .067), .36, .43)
    pane = material("Smoked glass", (.063, .138, .196), .09, .82)
    gold = material("Ochre door", (.98, .302, .014), .29)
    stone = material("Cast concrete", (.42, .45, .44), .79, grain=12)
    wood = material("Porch", (.43, .185, .057), grain=15)

    def part(mat, at, size):
        return box(mat, at, size, root)

    # The foundation is actually hollow. Only the near wall vanishes at the cut.
    for z in (-1.38, -.12):
        part(stone, (0, 0, z), (6.6, 5.2, .24))
    for x in (-3.18, 3.18):
        part(stone, (x, 0, -.75), (.24, 5.2, 1.02))
    for y in (-2.48, 2.48):
        wall = part(stone, (0, y, -.75), (6.12, .24, 1.02))
        if y < 0:
            key(wall, "hide_render", cut-1, False)
            key(wall, "hide_render", cut, True)
    for x in (-3.59, 3.59):
        box(slate, (x, -1.82, .86), (.19, .19, 6.9))
        box(gold, (x, -1.82, 4.3), (.24, .24, .09))
        part(white, (x*.96, -1.82, -.5), (.52, .37, .38))
    # Individual boards create readable edges even in a glancing close-up.
    for i in range(30):
        width = 6 if i < 19 else 6 * (30-i)/11
        part(blue, (0, .32, .095 + .19*i), (width, 4.21, .189))
    for side in (-1, 1):
        x = side*2.95
        part(white, (x, -1.8, 1.82), (.15, .18, 3.64))
        slope = math.atan2(2.09, 3) * side
        for y in (-2.008, 2.66):
            part(white, (side*1.64, y, 4.59), (4.04, .174, .21)).rotation_euler.y = slope
        part(slate, (side*1.64, .32, 4.71), (4.07, 4.92, .15)).rotation_euler.y = slope
        for i in range(16):
            part(slate, (side*1.64, -2.02+i*.31, 4.81),
                 (4.02, .038, .078)).rotation_euler.y = slope
    part(slate, (0, .32, 5.89), (.18, 4.93, .15))
    part(white, (0, -1.85, 3.58), (6.14, .2, .13))
    for x,z,w,h in [(-1.88,1.73,1.21,1.54), (1.88,1.73,1.21,1.54), (0,4.41,.78,.87)]:
        part(white, (x, -1.83, z), (w+.19, .17, h+.19))
        part(pane, (x, -1.94, z), (w, .078, h))
        part(white, (x, -1.99, z), (w, .038, .064))
        for dx in (-w/6, w/6):
            part(white, (x+dx, -1.99, z), (.03, .036, h))
        part(white, (x, -1.93, z-h/2-.11), (w+.32, .32, .091))
    for x in (-3,3):
        for y in (-.6,1.24):
            part(white, (x, y, 1.74), (.15, 1.07, 1.62))
            part(pane, (x*1.03, y, 1.74), (.064, .92, 1.46))
            part(white, (x*1.044, y, 1.74), (.04, .04, 1.46))
            part(white, (x*1.044, y, 1.74), (.04, .92, .04))
    part(white, (0, -1.84, 1.36), (1.41, .19, 2.69))
    part(gold, (0, -1.961, 1.31), (1.16, .1, 2.5))
    for x in (-.255,.255):
        for z in (.71, 1.73):
            part(gold, (x, -2.026, z), (.41, .054, .87))
    part(slate, (.46, -2.073, 1.25), (.082, .088, .242))
    part(wood, (0, -2.24, .052), (6.61, 1.04, .118))
    for side in (-1, 1):
        for i in range(12):
            part(white, (side*(.94+i*.19), -2.57, .494), (.061, .061, .78))
        part(white, (side*2, -2.57, .91), (2.27, .102, .092))
        part(white, (side*3.04, -2.54, 1.55), (.156, .156, 3.07))
    part(slate, (0,-2.36,3.12), (6.62,1.63,.152)).rotation_euler.x = .25
    part(white, (0,-3.12,2.89), (6.61,.088,.145))


def landscape(scene):
    scene.world = bpy.data.worlds.new("River sky")
    scene.world.color = (.44, .69, .91)
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    nodes, links = scene.world.node_tree.nodes, scene.world.node_tree.links
    clouds = nodes.new("ShaderNodeTexNoise")
    clouds.inputs["Scale"].default_value = 5
    clouds.inputs["Detail"].default_value = 6
    links.new(nodes.new("ShaderNodeTexCoord").outputs["Normal"], clouds.inputs["Vector"])
    sky = nodes.new("ShaderNodeValToRGB")
    low, high = sky.color_ramp.elements
    low.position, low.color = .42, (.19, .49, .94, 1)
    high.position, high.color = .66, (1.35, 1.43, 1.52, 1)
    links.new(clouds.outputs["Fac"], sky.inputs[0])
    links.new(sky.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = .95
    sun = bpy.data.lights.new("Afternoon", "SUN")
    sun.energy, sun.angle, sun.color = 5.2, .125, (1, .862, .72)
    light = bpy.data.objects.new("Sun", sun)
    scene.collection.objects.link(light)
    light.rotation_euler = Vector((.45, .8, -.72)).to_track_quat("-Z","Y").to_euler()
    rng = random.Random(42)
    leaves = [material("Willow", c, grain=2.7) for c in
              ((.122,.27,.027), (.031,.143,.05), (.247,.359,.055))]
    # Instance a handful of uneven leaf clusters to break up the skyline.
    clusters = []
    for leaf in leaves:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4)
        cluster = bpy.context.object
        for v in cluster.data.vertices:
            v.co *= rng.uniform(.82,1.13)
        cluster.data.materials.append(leaf)
        clusters.append(cluster.data)
        bpy.data.objects.remove(cluster, do_unlink=True)
    for _ in range(52):
        x, y = rng.uniform(-33,33), rng.uniform(11,31)
        h = rng.uniform(3,7)
        for _ in range(9):
            crown = bpy.data.objects.new("Canopy",rng.choice(clusters))
            scene.collection.objects.link(crown)
            crown.location = (x+rng.uniform(-2,2), y+rng.uniform(-2,2), rng.uniform(.2,h))
            crown.scale = (2, 2, rng.uniform(1.9,3.1))
    box(material("Bank", (.097,.19,.035)), (0,28,0), (90,38,3.9), radius=.6)


def build(scene, data):
    if len(data["shots"]) != 2:
        raise ValueError("Use this study with assets/floating_house.md.")
    first, second = data["shots"]
    cut, end = second["start_frame"], data["frame_end"]
    landscape(scene)
    scene.view_settings.exposure = -.27
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = .26
    house = bpy.data.objects.new("Buoyant assembly", None)
    scene.collection.objects.link(house)
    architecture(house, cut)

    # Split at the viewing plane. The water surrounds the hull without filling it.
    water = material("Teal river", (.012,.257,.296), .18, .32, 1.6)
    level = bpy.data.objects.new("Water level", None)
    scene.collection.objects.link(level)
    # This slab follows the underside of the moving hull. The water outside
    # the walls follows the river level, 0.73 m higher once the house floats.
    box(water, (0,0,-5), (6.6,5.2,7), house, 0)
    for side in (-1,1):
        box(water, (side*23.3, 17.4, -3.5), (40,40,7), level, 0)
    box(water, (0,22.6,-3.5), (6.6,40,7), level, 0)
    near = box(water, (0,-22.6,-3.5), (88,40,7), level, 0)
    key(near, "hide_render", cut-1, False)
    key(near, "hide_render", cut, True)

    # Give the exposed section depth and scale. The bubbles stay below the hull.
    bubbles = material("Bubbles", (.54,.87,1), .12, .35)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2)
    bubble = bpy.context.object
    bubble.data.materials.append(bubbles)
    rng = random.Random(21)
    for _ in range(105):
        dot = bubble.copy()
        scene.collection.objects.link(dot)
        radius = rng.uniform(.006,.036)
        dot.scale = (radius,radius,radius*1.13)
        x, z = rng.uniform(-3.28,3.28), rng.uniform(-2.7,.19)
        key(dot, "location", cut, (x,-2.66,z))
        key(dot, "location", end, (x+.12,-2.66,z+rng.uniform(.16,.52)))
        key(dot, "hide_render", cut-1, True)
        key(dot, "hide_render", cut, False)
    bpy.data.objects.remove(bubble, do_unlink=True)
    box(material("Riverbed", (.21,.104,.035), grain=4), (0,2,-3.24), (86,88,1))
    for side in (-1, 1):
        box(material("Footing", (.28,.26,.23), grain=6), (side*2.41,-.09,-2.12), (.51,5.2,1.24))
    # Follow the word "floats" if timing is available. The hull remains seated
    # while the river first rises, then slides along fixed steel guides.
    lift = next((1+round(w["start"]*data["fps"]) for w in first["words"]
                 if w["word"].lower().startswith("float")), round(.65*cut))
    for f, z in [(1,-1.54), (round(.32*cut),-.77), (lift,.21), (cut,1.04), (end,1.61)]:
        key(level,"location",f,(0,0,z))
        key(house,"location",f,(0,0,max(0,z+.77)))

    # One physical camera per shot avoids interpolation across the hard cut.
    def path(name, start, stop, poses):
        cam = bpy.data.cameras.new(name)
        cam.dof.use_dof, cam.dof.aperture_fstop = True, 2.8
        obj = bpy.data.objects.new(name, cam)
        scene.collection.objects.link(obj)
        scene.timeline_markers.new(name,frame=start).camera = obj
        if start == 1:
            scene.camera = obj
        obj.rotation_mode = "QUATERNION"
        for t, p, aim, lens in poses:
            f = start + round(t*(stop-start))
            v = Vector(aim) - Vector(p)
            key(obj,"location",f,p)
            key(obj,"rotation_quaternion",f,v.to_track_quat("-Z","Y"))
            key(cam,"lens",f,lens)
            key(cam.dof,"focus_distance",f,v.length)

    path("Dive to the porch", 1, cut-1, [
        (0, (6,-14.8,8.6), (0,-1,2.1), 32),
        (.32, (.31,-8.3,1.43), (0,-2,.68), 26),
        (.62, (-3.4,-12,2.1), (0,-1.48,2.29), 25),
        (1, (-6.1,-15.3,4.7), (0,-1,3.91), 31)])
    path("Inside the hull", cut, end, [
        (0, (-1,-9.2,1.16), (0,-2,1.13), 33),
        (.49, (0,-13.2,1.54), (0,-1.5,1.75), 26),
        (1, (3.35,-16.7,4.8), (0,-1.4,3.73), 31)])

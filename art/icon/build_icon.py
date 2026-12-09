"""Render Heard's 3D cassette app icon with Blender (bpy), headless.

Usage:
  Blender -b -P build_icon.py -- <out.png> <variant: plain|smile> [size]
Renders a transparent PNG of the cassette only; compose.sh adds the background.
Brand colours from heard/web/app/tokens.css: #111111 body, #f2b84b amber, #ece9e1 paper.
"""
import math
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
VARIANT = argv[1] if len(argv) > 1 else "plain"
SIZE = int(argv[2]) if len(argv) > 2 else 2048


def srgb(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*lin, 1.0)


def mat(name, color, rough=0.5, metal=0.0, coat=0.0, coat_rough=0.1, emit=None, emit_strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = srgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = coat_rough
    if emit:
        b.inputs["Emission Color"].default_value = srgb(emit)
        b.inputs["Emission Strength"].default_value = emit_strength
    return m


def box(name, size, loc, material, bevel=0.0, segs=6):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        md = o.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = segs
        md.limit_method = "NONE"
    o.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return o


def disk(name, r, depth, loc, material, verts=96):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc, rotation=(math.radians(90), 0, 0), vertices=verts)
    o = bpy.context.active_object
    o.name = name
    md = o.modifiers.new("bevel", "BEVEL")
    md.width = min(0.25, depth * 0.3)
    md.segments = 4
    o.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return o


# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    scene.cycles.device = "GPU"
except Exception:
    scene.cycles.device = "CPU"
scene.cycles.samples = 384
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.render.resolution_x = SIZE
scene.render.resolution_y = SIZE
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.color_depth = "16"
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "Medium Contrast"

world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = srgb("#0c0b0a")
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35

# ---------------------------------------------------------------- materials
M_BODY = mat("body", "#161616", rough=0.42, coat=0.35, coat_rough=0.25)
M_TRAP = mat("trap", "#202020", rough=0.5, coat=0.2)
M_LABEL = mat("label", "#f2b84b", rough=0.5, coat=0.15)
M_LINE = mat("line", "#c98f2c", rough=0.6)
M_WIN = mat("window", "#0a0a0a", rough=0.08, coat=1.0, coat_rough=0.03)
M_REEL = mat("reel", "#ece9e1", rough=0.35, coat=0.3)
M_HUB = mat("hub", "#121212", rough=0.4)
M_TAPE = mat("tape", "#3b2a1c", rough=0.3, coat=0.5)
M_SCREW = mat("screw", "#b9b4aa", rough=0.25, metal=1.0)
M_DOT = mat("dot", "#f2b84b", rough=0.35, emit="#f2b84b", emit_strength=0.6)

# ---------------------------------------------------------------- cassette (front faces -Y)
box("body", (100, 12, 64), (0, 0, 0), M_BODY, bevel=4.2, segs=10)
box("label", (90, 1.0, 42), (0, -6.25, 6), M_LABEL, bevel=2.2, segs=6)
for z in (21.5, 17.5):
    box(f"line{z}", (72, 0.3, 0.7), (0, -6.85, z), M_LINE, bevel=0.15, segs=2)
box("window", (60, 1.0, 20), (0, -6.75, 4.5), M_WIN, bevel=3.4, segs=8)

for side in (-1, 1):
    x = side * 18.5
    disk(f"reel{side}", 7.8, 0.8, (x, -7.45, 4.5), M_REEL)
    disk(f"hub{side}", 3.6, 0.9, (x, -7.75, 4.5), M_HUB)
    disk(f"cap{side}", 1.1, 1.0, (x, -7.95, 4.5), M_REEL, verts=48)
    for k in range(6):
        a = math.radians(60 * k + 30)
        box(f"tooth{side}{k}", (0.9, 0.6, 1.3), (x + 2.6 * math.cos(a), -7.95, 4.5 + 2.6 * math.sin(a)), M_REEL, bevel=0.2, segs=2)
        bpy.context.active_object.rotation_euler = (0, -a + math.radians(90), 0)

if VARIANT == "smile":
    # the tape path under the reels, curved like a small smile (echoes the current icon)
    bpy.ops.curve.primitive_bezier_curve_add(location=(0, -7.6, 0))
    cv = bpy.context.active_object
    sp = cv.data.splines[0]
    p0, p1 = sp.bezier_points[0], sp.bezier_points[1]
    p0.co = (-9.0, 0, 0.6)
    p0.handle_left = (-11, 0, 1.4)
    p0.handle_right = (-4.5, 0, -2.6)
    p1.co = (9.0, 0, 0.6)
    p1.handle_left = (4.5, 0, -2.6)
    p1.handle_right = (11, 0, 1.4)
    cv.data.bevel_depth = 0.55
    cv.data.bevel_resolution = 6
    cv.data.materials.append(M_REEL)
else:
    box("tape", (26, 0.4, 0.9), (0, -7.45, -1.8), M_TAPE, bevel=0.2, segs=2)

# lower trapezoid with two amber capstan dots
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -6.6, -25.5))
trap = bpy.context.active_object
trap.name = "trap"
trap.scale = (70, 1.2, 12)
bpy.ops.object.transform_apply(scale=True)
for v in trap.data.vertices:
    if v.co.z > 0:
        v.co.x *= 0.80
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.object.mode_set(mode="OBJECT")
trap.data.update()
md = trap.modifiers.new("bevel", "BEVEL")
md.width = 1.6
md.segments = 6
trap.data.materials.append(M_TRAP)
bpy.ops.object.shade_smooth()
for side in (-1, 1):
    disk(f"dot{side}", 2.6, 0.8, (side * 20, -7.35, -25.5), M_DOT, verts=64)

for x, z in ((-44, 27), (44, 27), (-44, -27), (44, -27), (0, -28.5)):
    disk(f"screw{x}{z}", 1.5, 0.6, (x, -6.4 if abs(z) == 27 else -7.3, z), M_SCREW, verts=48)

# gentle tilt so the top edge shows depth
root = bpy.data.objects.new("root", None)
scene.collection.objects.link(root)
for o in list(scene.objects):
    if o is not root and o.parent is None:
        o.parent = root
root.rotation_euler = (math.radians(-16), 0, 0)

# ---------------------------------------------------------------- lights and camera
def area(name, loc, rot, size, energy, color):
    bpy.ops.object.light_add(type="AREA", location=loc, rotation=[math.radians(a) for a in rot])
    lt = bpy.context.active_object
    lt.name = name
    lt.data.size = size
    lt.data.energy = energy
    lt.data.color = srgb(color)[:3]
    return lt

area("key", (-90, -140, 110), (58, 0, -32), 120, 2.6e5, "#fff4e6")
area("fill", (110, -120, -20), (95, 0, 40), 140, 6.0e4, "#dfe6ff")
area("rim", (40, 120, 90), (-60, 0, 160), 80, 2.2e5, "#f2b84b")
area("top", (0, -30, 160), (10, 0, 0), 100, 8.0e4, "#ffffff")

bpy.ops.object.camera_add(location=(0, -520, 0), rotation=(math.radians(90), 0, 0))
cam = bpy.context.active_object
cam.data.lens = 152
cam.data.sensor_width = 36
scene.camera = cam

scene.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("RENDERED", OUT)

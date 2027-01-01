# Tattoos on made-up meshes, no Kenshi install needed: a PNG laid on a flat panel and round a cylinder, painted into the texture (multiply,
# over, strength, a second tattoo onto the same copy, the original kept), the far side and the uncovered skin untouched, written for Meitoos
# (ink alone, its .json), placing on the surface, over a chest's curve, a band wrapped round a torso's side, Hide body's masks, and the
# meshes a tattoo is refused for.
#   blender -b --factory-startup --python-exit-code 1 --python tests/test_tattoo.py
import bpy, sys, os, json, math, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import blendshi
blendshi.register()
from blendshi import tattoo
from mathutils import Vector
import numpy as np

FAIL = []
TMP = tempfile.mkdtemp(prefix='blendshi-tattoo-')


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what)
    if not ok: FAIL.append(what)


def png(name, w, h, paint):
    """A PNG written to the temporary folder: `paint(px)` fills its h x w x 4 pixels, rows bottom to top."""
    px = np.zeros((h, w, 4), np.float32); paint(px)
    im = bpy.data.images.new(name, w, h, alpha=True); im.pixels.foreach_set(px.ravel())
    path = os.path.join(TMP, name + '.png'); im.filepath_raw = path; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)
    return path


def red_square(px):
    h, w = px.shape[:2]; px[h // 4:3 * h // 4, w // 4:3 * w // 4] = (1, 0, 0, 1)


def skin(ob, name, size=128, grey=0.5):
    """Gives the mesh a material whose colour is a flat grey image, its alpha 0.8 (as a body's gloss)."""
    im = bpy.data.images.new(name, size, size, alpha=True)
    im.pixels.foreach_set(np.tile(np.array([grey, grey, grey, 0.8], np.float32), size * size))
    m = bpy.data.materials.new(name); m.use_nodes = True
    tex = m.node_tree.nodes.new('ShaderNodeTexImage'); tex.image = im
    m.node_tree.links.new(tex.outputs['Color'], m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    ob.data.materials.append(m)
    return im


def panel():
    """A 2 m square facing -Y (toward the front view), its UV map the whole texture."""
    bpy.ops.mesh.primitive_plane_add(size=2, rotation=(math.radians(90), 0, 0))
    ob = bpy.context.active_object; ob.name = 'Panel'
    bpy.ops.object.transform_apply(rotation=True)
    return ob


def at(px, u, v):
    h, w = px.shape[:2]; return px[min(int(v * h), h - 1), min(int(u * w), w - 1)]


def fresh():
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.images):
        for x in list(coll): coll.remove(x)


# Flat panel: multiply, over, strength
fresh()
square = png('square', 16, 16, red_square)
ob = panel(); im = skin(ob, 'human_male_body_diffuse')
check(tattoo.target_problem(ob) is None, 'a mesh with a UV map takes a tattoo')
d = tattoo.add(ob, square, size=1.0)
tattoo.place(d, Vector((0, 0, 0)), Vector((0, -1, 0)))
bpy.context.view_layer.update()
check(tattoo.target_problem(d) is not None, 'a tattoo is refused as a mesh to tattoo')
z = d.matrix_world.to_3x3() @ Vector((0, 0, 1)); y = d.matrix_world.to_3x3() @ Vector((0, 1, 0))
check(z.normalized().dot(Vector((0, -1, 0))) > 0.999 and y.normalized().dot(Vector((0, 0, 1))) > 0.999,
      'placed: it looks out along the surface, its top up')
layer = tattoo.ink(ob, [d], im.size)
check(layer[..., 3].max() > 0.99 and abs(layer[..., 3].sum() / (128 * 128) - 0.0625) < 0.01,
      f'the ink covers the image\'s square, a sixteenth of a 2 m panel under a 1 m tattoo ({layer[..., 3].sum() / (128 * 128):.4f})')
before = tattoo.pixels(im).copy()
painted = tattoo.apply_to_texture(ob, [d], 'MULTIPLY')
px = tattoo.pixels(painted)
check(painted.name == 'human_male_body_diffuse_tattooed' and tattoo.colour_image(ob) == painted and painted.packed_file is not None,
      'painted into a packed copy, which the material now uses')
check(np.allclose(tattoo.pixels(im), before), 'the original texture is untouched')
check(np.allclose(at(px, 0.5, 0.5), (0.5, 0, 0, 0.8), atol=0.02), f'multiply: grey times red under the square ({at(px, .5, .5)})')
check(np.allclose(at(px, 0.1, 0.1), (0.5, 0.5, 0.5, 0.8), atol=0.01), 'the skin outside it is untouched')
check(np.allclose(at(px, 0.4, 0.5), at(px, 0.6, 0.5), atol=0.02) and np.allclose(at(px, 0.5, 0.4), at(px, 0.5, 0.6), atol=0.02),
      'not mirrored or shifted: the square is centred')
over = tattoo.blend(before, layer, 'OVER'); half = tattoo.blend(before, layer, 'OVER', 0.5)
check(np.allclose(at(over, .5, .5)[:3], (1, 0, 0), atol=0.02) and np.allclose(at(half, .5, .5)[:3], (0.75, 0.25, 0.25), atol=0.02),
      'over lays the colour on; strength 0.5 lays half of it')
check(np.allclose(tattoo.blend(before, layer, 'MULTIPLY', 0.0), before), 'strength 0 leaves the skin')

# A second tattoo goes into the same copy
dot = png('dot', 8, 8, lambda p: p.__setitem__((slice(None), slice(None)), (0, 0, 1, 1)))
d2 = tattoo.add(ob, dot, size=0.2); tattoo.place(d2, Vector((0.6, 0, 0.6)), Vector((0, -1, 0))); bpy.context.view_layer.update()
again = tattoo.apply_to_texture(ob, [d2], 'OVER'); px2 = tattoo.pixels(again)
check(again == painted and len([i for i in bpy.data.images if i.name.endswith('_tattooed')]) == 1, 'a second tattoo paints the same copy')
check(np.allclose(at(px2, 0.8, 0.8)[:3], (0, 0, 1), atol=0.02) and np.allclose(at(px2, 0.5, 0.5), at(px, 0.5, 0.5), atol=1e-4),
      'it lands at its own spot, the first kept')

# Meitoos
pngpath, meta = tattoo.export_meitoos(ob, [d], os.path.join(TMP, 'out'), 'rose', 'BODY', 'MALE')
info = json.load(open(meta))
check(info == {'name': 'rose', 'image': 'rose.png', 'area': 'body', 'sex': 'male', 'blend': 'multiply', 'strength': 1.0, 'size': [128, 128]},
      f'the .json says how the mod lays it on ({info})')
out = bpy.data.images.load(pngpath); ink_px = tattoo.pixels(out)
check(out.size[:] == (128, 128) and ink_px[..., 3].max() > 0.99 and at(ink_px, 0.1, 0.1)[3] == 0 and np.allclose(at(ink_px, .5, .5), (1, 0, 0, 1), atol=0.02),
      'the .png is the ink alone over the texture layout, clear elsewhere')
check(tattoo.guess_area(im) == 'BODY' and tattoo.guess_sex(im) == 'MALE', 'area and sex read from the texture\'s name')
try: tattoo.export_meitoos(ob, [d], TMP, 'bad name'); check(False, 'a bad name is refused')
except ValueError: check(True, 'a bad name is refused')

# Round a cylinder: it bends round, the far side stays bare
fresh()
square = png('square', 16, 16, lambda p: p.__setitem__((slice(None), slice(None)), (0, 0, 0, 1)))
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.5, depth=2, calc_uvs=True)
cyl = bpy.context.active_object; im = skin(cyl, 'female_arm', size=256)
d = tattoo.add(cyl, square, size=0.8)
tattoo.place(d, Vector((0, -0.5, 0)), Vector((0, -1, 0)))
bpy.context.view_layer.update()
dc, _, _ = tattoo._triangles(d, bpy.context.evaluated_depsgraph_get())
r = np.linalg.norm(dc.reshape(-1, 3)[:, :2], axis=1)
check(np.abs(r - 0.5).max() < 0.01, f'the tattoo wraps onto the curve ({np.abs(r - 0.5).max():.4f} m off it at most)')
layer = tattoo.ink(cyl, [d], im.size)
corners, normals, uvs = tattoo._triangles(cyl, bpy.context.evaluated_depsgraph_get())
xs, ys, ps, ns, _ = tattoo._texels(corners, normals, uvs, 256, 256, (np.full(3, -9.0), np.full(3, 9.0)))
inked = layer[ys, xs, 3] > 0.5
angle = np.degrees(np.arctan2(ps[:, 0], -ps[:, 1]))
check(inked.any() and np.all(ps[inked, 1] < 0), 'no ink on the far side')
check(np.abs(angle[inked]).max() > 40, f'it reaches round the side ({np.abs(angle[inked]).max():.0f} degrees from the front)')
check(np.all(np.abs(ps[inked, 2]) < 0.45), 'none above or below it')
check(tattoo.guess_sex(im) == 'FEMALE', 'a female texture reads as women\'s')

# Curve: a wide, transparent PNG bent round a cylinder reaches round its sides, where a flat one can't, and its clear parts stay skin
fresh()
def stripes(px):
    h, w = px.shape[:2]
    for k in range(0, w, w // 8): px[h // 4:3 * h // 4, k:k + w // 16] = (0, 0, 0, 1)    # black bars, clear between and above and below
wide = png('wide', 96, 32, stripes)
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.5, depth=2, calc_uvs=True)
cyl = bpy.context.active_object; im = skin(cyl, 'human_male_body_diffuse', size=256)
d = tattoo.add(cyl, wide, size=0.5)
tattoo.place(d, Vector((0, -0.5, 0)), Vector((0, -1, 0)))
corners, normals, uvs = tattoo._triangles(cyl, bpy.context.evaluated_depsgraph_get())
xs, ys, ps, ns, _ = tattoo._texels(corners, normals, uvs, 256, 256, (np.full(3, -9.0), np.full(3, 9.0)))
angle = np.degrees(np.arctan2(ps[:, 0], -ps[:, 1]))
def reach():
    bpy.context.view_layer.update(); lay = tattoo.ink(cyl, [d], im.size); inked = lay[ys, xs, 3] > 0.5
    return lay, inked, (np.abs(angle[inked]).max() if inked.any() else 0)
check(d.kenshi_tattoo_curve == 0, 'a new tattoo lies flat')
_, _, flat_reach = reach()
d.kenshi_tattoo_curve = math.radians(170)
check(abs(d.kenshi_tattoo_curve - math.radians(170)) < 1e-5, 'the Curve slider sets the bend')
bpy.context.view_layer.update()
dc, _, _ = tattoo._triangles(d, bpy.context.evaluated_depsgraph_get())
r = np.linalg.norm(dc.reshape(-1, 3)[:, :2], axis=1)
check(np.abs(r - 0.5).max() < 0.01, f'curved, it still lies on the surface ({np.abs(r - 0.5).max():.4f} m off it at most)')
lay, inked, curved_reach = reach()
check(curved_reach > 70 and curved_reach > flat_reach + 15,
      f'curved, it reaches round the sides ({curved_reach:.0f} degrees from the front; flat {flat_reach:.0f})')
check(np.all(np.abs(angle[inked]) < 100), 'it stops where its width ends')
px = tattoo.pixels(tattoo.apply_to_texture(cyl, [d], 'MULTIPLY'))
front = (np.abs(angle) < 60) & (np.abs(ps[:, 2]) < 0.5 * 0.5 / 4 * 0.9)
dark = px[ys[front], xs[front], 0] < 0.1; bare = np.abs(px[ys[front], xs[front], 0] - 0.5) < 0.01
check(dark.any() and bare.any() and (dark | bare).mean() > 0.8, 'the bars are inked and the clear gaps between them stay skin')
above = np.abs(ps[:, 2]) > 0.2
check(np.allclose(px[ys[above], xs[above], :3], 0.5, atol=0.01), 'the clear rows above and below take no ink')
d.kenshi_tattoo_curve = 0
check(np.allclose([v.co.z for v in d.data.vertices], 0) and abs(max(v.co.x for v in d.data.vertices) - 1.5) < 1e-4,
      'back to 0 it is flat again, its full width')
d.kenshi_tattoo_curve = math.radians(1000)
check(abs(d.kenshi_tattoo_curve - tattoo.CURVE_MAX) < 1e-5, 'the curve stops at its most')

# Over a chest's curve: a flat tattoo lies on the outer side of the surface everywhere, none of it inside the body
fresh()
bpy.ops.mesh.primitive_grid_add(x_subdivisions=80, y_subdivisions=80, size=0.5, rotation=(math.radians(90), 0, 0))
chest = bpy.context.active_object; chest.name = 'Chest'; bpy.ops.object.transform_apply(rotation=True)
for v in chest.data.vertices:
    x, z = v.co.x, v.co.z
    v.co.y = -0.04 * (math.exp(-((x - 0.08) ** 2 + z ** 2) / 0.004) + math.exp(-((x + 0.08) ** 2 + z ** 2) / 0.004)) + 0.3 * x * x
bpy.ops.object.shade_smooth(); im = skin(chest, 'male_chest', size=256)
d = tattoo.add(chest, png('sun', 64, 64, red_square), size=0.15)
tattoo.place(d, Vector((0.03, -0.004, 0)), Vector((0, -1, 0)))
dg = bpy.context.evaluated_depsgraph_get(); dg.update()
from mathutils.bvhtree import BVHTree
tree = BVHTree.FromObject(chest.evaluated_get(dg), dg); ev = d.evaluated_get(dg)
above = []
for v in ev.data.vertices:
    q = ev.matrix_world @ v.co; loc, nor, _, _ = tree.find_nearest(q); above.append((q - loc).dot(nor))
above = np.array(above); lift = 0.15 * tattoo.LIFT
check(above.min() > lift * 0.5 and above.max() < lift * 2,
      f'a flat tattoo over a chest lies just outside the skin ({above.min() * 1000:.2f} to {above.max() * 1000:.2f} mm; {lift * 1000:.2f} asked)')

# A band wrapped from the back round the side of a torso: on the skin all along, and all of it inked
fresh()
bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1, depth=0.6, end_fill_type='NOTHING')
torso = bpy.context.active_object; torso.name = 'Torso'; torso.scale = (0.17, 0.11, 1); bpy.ops.object.transform_apply(scale=True)
uvl = torso.data.uv_layers.active.data
for poly in torso.data.polygons:                              # front and back apart, as Kenshi's bodies are laid out
    back = sum(torso.data.vertices[i].co.y for i in poly.vertices) > 0
    for li in poly.loop_indices:
        c = torso.data.vertices[torso.data.loops[li].vertex_index].co
        uvl[li].uv = ((c.x / 0.17 * 0.5 + 0.5) * 0.5 + (0.5 if back else 0), c.z / 0.6 + 0.5)
bpy.ops.object.shade_smooth(); im = skin(torso, 'male_torso', size=512)
d = tattoo.add(torso, png('band', 200, 50, lambda p: p.__setitem__((slice(None), slice(None)), (1, 0, 0, 1))), size=0.1)
a = math.radians(50)
tattoo.place(d, Vector((0.17 * math.cos(a), 0.11 * math.sin(a), 0)), Vector((math.cos(a) / 0.17, math.sin(a) / 0.11, 0)).normalized())
d.kenshi_tattoo_curve = math.radians(150)
dg = bpy.context.evaluated_depsgraph_get(); dg.update(); ev = d.evaluated_get(dg)
pts = np.array([tuple(ev.matrix_world @ v.co) for v in ev.data.vertices])
ring = np.abs(np.hypot(pts[:, 0] / 0.17, pts[:, 1] / 0.11) - 1)
check(ring.max() < 0.02, f'the band lies on the torso all along ({ring.max():.3f} off its outline at most)')
spans = np.degrees(np.arctan2(pts[:, 1] / 0.11, pts[:, 0] / 0.17))
check(spans.min() < 0 < spans.max(), f'it wraps from the back round past the side ({spans.min():.0f} to {spans.max():.0f} degrees)')
layer = tattoo.ink(torso, [d], im.size)
corners, normals, uvs = tattoo._triangles(torso, dg)
area = sum(np.linalg.norm(np.cross(c[1] - c[0], c[2] - c[0])) / 2 for c in corners)
want = 0.4 * 0.1 / area * 512 * 512                           # each half of the texture holds half the torso
got = (layer[..., 3] > 0.5).sum()
check(got > want * 0.9, f'all of the band is inked, the side too ({got} texels for about {want:.0f})')

# Hide body's masks: a tattoo turns them off on its mesh, and the ink reaches the skin they hide
fresh()
bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.5, depth=2, calc_uvs=True)
cyl = bpy.context.active_object; im = skin(cyl, 'male_body', size=128)
g = cyl.vertex_groups.new(name='upper'); g.add([v.index for v in cyl.data.vertices], 1.0, 'REPLACE')
mask = cyl.modifiers.new('upper', 'MASK'); mask.vertex_group = 'upper'; mask.invert_vertex_group = True
d = tattoo.add(cyl, png('dot', 16, 16, red_square), size=0.5)
check(not mask.show_viewport, 'adding a tattoo turns off the mesh\'s masks')
tattoo.place(d, Vector((0, -0.5, 0)), Vector((0, -1, 0)))
mask.show_viewport = True
layer = tattoo.ink(cyl, [d], im.size)
check((layer[..., 3] > 0.5).any() and mask.show_viewport, 'the ink reaches skin a mask hides, and the mask stays as it was')

# Refusals
bpy.ops.mesh.primitive_cube_add(); bare = bpy.context.active_object
bare.data.uv_layers.remove(bare.data.uv_layers[0])
check(tattoo.target_problem(bare) is not None and tattoo.target_problem(None) is not None, 'a mesh with no UV map, or none, is refused')
try: tattoo.apply_to_texture(bare, [d]); check(False, 'no colour texture refused')
except ValueError: check(True, 'a mesh with no colour texture is refused')

# The operators and the drop handler are there
check(all(hasattr(bpy.ops.blendshi, o) for o in ('tattoo_add', 'tattoo_place', 'tattoo_apply', 'tattoo_export')), 'the tattoo buttons register')
check('BLENDSHI_FH_tattoo' in dir(bpy.types), 'PNGs dropped on the 3D view go to Add tattoo image')

print('all ok' if not FAIL else f'{len(FAIL)} failed')
sys.exit(1 if FAIL else 0)

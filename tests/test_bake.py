# Bake textures and Bake from high poly on made-up models, no Kenshi install needed: a piece's own materials (a checker through a colour ramp
# with bump, a metal fed by nodes, a flat colour) into one material, a displacement bump, a high poly with a bump onto its low poly, UV maps kept
# or made, a missing image refused, a bound piece's armature left as it was, and the images as Export to Kenshi reads them.
#   blender -b --factory-startup --python-exit-code 1 --python tests/test_bake.py
import bpy, sys, os, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import blendshi
blendshi.register()
from blendshi import bake, glb, textures
import numpy as np

FAIL = []


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what)
    if not ok: FAIL.append(what)


def srgb(c): return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def pixels(im):
    px = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(px)
    return px.reshape(im.size[1], im.size[0], 4)


def images(m):
    """The baked material's colour, metal and normal images."""
    by = {n.image.name.rsplit('_', 1)[-1]: n.image for n in m.node_tree.nodes if n.type == 'TEX_IMAGE'}
    return by['colour'], by['metal'], by['normal']


def at_faces(ob, im):
    """The image's pixel under each face's middle, by the mesh's active UV map."""
    me = ob.data; uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
    px = pixels(im); h, w = px.shape[:2]
    return np.array([px[min(int(c[1] * h), h - 1), min(int(c[0] * w), w - 1)] for c in (uv[list(p.loop_indices)].mean(0) for p in me.polygons)])


def material(name, colour, metal=0.0, linked=False):
    m = bpy.data.materials.new(name)
    if bpy.app.version < (5, 0): m.use_nodes = True
    nt = m.node_tree; p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    if linked:
        rgb = nt.nodes.new('ShaderNodeRGB'); rgb.outputs[0].default_value = (*colour, 1); nt.links.new(rgb.outputs[0], p.inputs['Base Color'])
        v = nt.nodes.new('ShaderNodeValue'); v.outputs[0].default_value = metal; nt.links.new(v.outputs[0], p.inputs['Metallic'])
    else:
        p.inputs['Base Color'].default_value = (*colour, 1); p.inputs['Metallic'].default_value = metal
    return m


def sphere(name, radius, segments, rings):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=segments, ring_count=rings)
    ob = bpy.context.active_object; ob.name = name; bpy.ops.object.shade_smooth(); return ob


for o in list(bpy.data.objects): bpy.data.objects.remove(o)

# Its own materials: a checker through a colour ramp with bump, and a flat blue, on a grid with a UV map
bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8, size=1)
ob = bpy.context.active_object; ob.name = 'piece'
checker = material('checker', (1, 1, 1)); t = checker.node_tree; p = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
tex = t.nodes.new('ShaderNodeTexChecker'); tex.inputs['Scale'].default_value = 5
ramp = t.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].color = (0.4, 0.1, 0.05, 1); ramp.color_ramp.elements[1].color = (1, 0.5, 0.3, 1)
t.links.new(tex.outputs['Fac'], ramp.inputs['Fac']); t.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
bump = t.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 1
t.links.new(tex.outputs['Fac'], bump.inputs['Height']); t.links.new(bump.outputs['Normal'], p.inputs['Normal'])
blue = material('blue', (0.0, 0.1, 0.8))
ob.data.materials.append(checker); ob.data.materials.append(blue)
for f in ob.data.polygons: f.material_index = 1 if f.center.x > 0.25 else 0
mat = bake.bake(ob, size=128)
check(len(ob.material_slots) == 1 and ob.material_slots[0].material == mat, 'own: one material left on the piece')
colour, metal, normal = images(mat)
check(all(i.packed_file is not None for i in (colour, metal, normal)), 'own: the colour, metal and normal images packed into the file')
check([l.name for l in ob.data.uv_layers] == ['UVMap'], 'own: its UV map kept')
c = pixels(colour)[..., :3]
check(len(np.unique(np.round(c[16:-16, 16:-16] * 20).reshape(-1, 3), axis=0)) >= 3, 'own: the colour image holds the checker and the blue')
check((c[..., 2] > c[..., 0] + 0.2).any() and (c[..., 0] > c[..., 2] + 0.2).any(), 'own: blue from one material, red-orange from the other')
check(np.abs(pixels(normal)[..., :2] - 0.5).max() > 0.05, 'own: the normal map holds the bump')
check(checker.use_fake_user and blue.use_fake_user, 'own: the old materials stay in the file')
check(bpy.data.objects.get('piece (baking)') is None and bpy.data.materials.get('piece baking') is None, 'own: nothing left over from baking')

# Cloth and metal fed by nodes, no UV map: metal keeps its colour (not black) and goes into the metal map
ob = sphere('own', 1, 32, 16)
for layer in list(ob.data.uv_layers): ob.data.uv_layers.remove(layer)
red, steel = (0.8, 0.1, 0.1), (0.1, 0.2, 0.9)
ob.data.materials.append(material('cloth', red)); ob.data.materials.append(material('plate', steel, 1.0, linked=True))
side = np.array([p.center.x > 0 for p in ob.data.polygons]); ob.data.polygons.foreach_set('material_index', side.astype(np.int32)); ob.data.update()
colour, metal, normal = images(bake.bake(ob, size=256))
check([l.name for l in ob.data.uv_layers] == ['Baked'], 'metal: a piece with no UV map gets one')
want = np.where(side[:, None], [srgb(x) for x in steel], [srgb(x) for x in red])
right = (np.abs(at_faces(ob, colour)[:, :3] - want).max(1) < 0.06).mean()
check(right > 0.95, f'metal: each face takes its material\'s colour, the metal one too ({right:.0%} of faces)')
right = (np.abs(at_faces(ob, metal)[:, 2] - side) < 0.06).mean()
check(right > 0.95, f'metal: metal where the metal material was, none elsewhere ({right:.0%} of faces)')
check(np.abs(at_faces(ob, normal)[:, :3] - [0.5, 0.5, 1]).max(1).mean() < 0.03, 'metal: flat normals where nothing was bumped')

# Through the export's reading: the .glb Export pieces writes, read as Export to Kenshi reads it
out = os.path.join(tempfile.mkdtemp(prefix='blendshi-bake-'), 'own.glb')
for o in bpy.context.view_layer.objects: o.select_set(o == ob)
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=True)
look = glb.look(out)
check(all(look[k] for k in ('base_colour_image', 'metal_rough_image', 'normal_image')), 'export: the .glb holds the colour, metal and normal images')
share = (textures.bake(look, 256)[2][..., 0] > 200).mean()
check(0.2 < share < 0.8, f'export: the game\'s metal map is metal over part of the texture ({share:.0%})')

# A colour made in nodes and a bump through the material's displacement, as a sculpted model's material often is
flesh = sphere('flesh', 1, 32, 16); fm = material('flesh', (1, 1, 1)); nt = fm.node_tree
out_node = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 5; ramp = nt.nodes.new('ShaderNodeValToRGB')
disp = nt.nodes.new('ShaderNodeDisplacement'); disp.inputs['Scale'].default_value = 0.1
nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
nt.links.new(noise.outputs['Fac'], disp.inputs['Height']); nt.links.new(disp.outputs[0], out_node.inputs['Displacement'])
flesh.data.materials.append(fm)
fc, _, fn = images(bake.bake(flesh, size=256, uvs='KEEP'))
check(pixels(fc)[..., :3].std() > 0.03 and pixels(fn)[..., :2].std() > 0.02, 'own: a colour made in nodes and a displacement bump are baked')

# A high poly with a bump onto its low poly, bound to an armature, through the button
low = sphere('low', 1, 24, 12); high = sphere('high', 1.004, 96, 48)
hm = material('green metal', (0.1, 0.7, 0.2), 1.0); nt = hm.node_tree; p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
noise = nt.nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value = 5
bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 0.1
nt.links.new(noise.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], p.inputs['Normal'])
high.data.materials.append(hm); low.data.materials.append(material('placeholder', (1, 1, 1)))
arm = bpy.data.objects.new('rig', bpy.data.armatures.new('rig')); bpy.context.collection.objects.link(arm)
mod = low.modifiers.new('Armature', 'ARMATURE'); mod.object = arm
bpy.ops.object.select_all(action='DESELECT'); high.select_set(True); low.select_set(True); bpy.context.view_layer.objects.active = low
print(bpy.ops.blendshi.bake_from_high(size='1024', reach=0.02, uvs='KEEP'))
colour, metal, normal = images(low.data.materials[0])
check(low.data.materials[0].name == 'low baked' and [l.name for l in low.data.uv_layers] == ['UVMap'], 'high poly: baked onto the low poly\'s own UV map')
check(high.hide_get() and mod.show_viewport and mod.show_render, 'high poly: hidden after, the armature modifier back on')
check((np.abs(at_faces(low, colour)[:, :3] - [srgb(x) for x in (0.1, 0.7, 0.2)]).max(1) < 0.06).mean() > 0.9, 'high poly: its colour, though it is metal')
check((at_faces(low, metal)[:, 2] > 0.94).mean() > 0.9, 'high poly: its metal')
bumpy = pixels(normal)[..., :3].reshape(-1, 3)
plain_low, plain_high = sphere('plain low', 1, 24, 12), sphere('plain high', 1.004, 96, 48)
plain_high.data.materials.append(material('smooth metal', (0.1, 0.7, 0.2), 1.0)); plain_low.data.materials.append(material('placeholder', (1, 1, 1)))
plain = pixels(images(bake.bake(plain_low, size=1024, sources=[plain_high], uvs='KEEP'))[2])[..., :3].reshape(-1, 3)
check(bumpy[:, :2].std() > 2 * plain[:, :2].std() and (bumpy[:, 2] > 0.7).mean() > 0.99,
      f'high poly: its bump in the normals ({bumpy[:, :2].std():.3f} against {plain[:, :2].std():.3f} unbumped), facing out')
for o in bpy.context.view_layer.objects: o.select_set(o == plain_low)
bpy.context.view_layer.objects.active = plain_low
try: bpy.ops.blendshi.bake_from_high(size='512'); check(False, 'high poly: refused with nothing else selected')
except RuntimeError as e: check('Select the high poly' in str(e), 'high poly: refused with nothing else selected')

# UV maps: with every face on one spot, a piece's own bake keeps it (each spot takes the same look), a high poly's gets a new one
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8); grid = bpy.context.active_object
check(bake.usable_uvs(grid, overlap_ok=False), 'UV map: a clean one is usable')
uv = grid.data.uv_layers.active.data
for p in grid.data.polygons:
    for k, li in enumerate(p.loop_indices): uv[li].uv = ((0, 0), (1, 0), (1, 1), (0, 1))[k]
check(not bake.usable_uvs(grid, overlap_ok=False) and bake.usable_uvs(grid, overlap_ok=True), 'UV map: one with every face on one spot overlaps')
grid.data.materials.append(material('grid', (0.5, 0.5, 0.5)))
bake.bake(grid, size=128)
check([l.name for l in grid.data.uv_layers] == ['UVMap'], 'UV map: its own bake keeps the overlapping map')
over = sphere('over', 1.002, 32, 16); over.data.materials.append(material('over', (0.5, 0.5, 0.5)))
bake.bake(grid, size=128, sources=[over])
check([l.name for l in grid.data.uv_layers] == ['Baked'] and bake.usable_uvs(grid, overlap_ok=False), 'UV map: from a high poly, New if needed unwraps it again')

# A missing image is refused before anything changes
bpy.ops.mesh.primitive_plane_add(); gone = bpy.context.active_object
m = material('gone', (1, 1, 1)); im = bpy.data.images.new('hum2.jpg', 4, 4); im.source = 'FILE'; im.filepath = '//no/such/hum2.jpg'
node = m.node_tree.nodes.new('ShaderNodeTexImage'); node.image = im
m.node_tree.links.new(node.outputs['Color'], next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'])
gone.data.materials.append(m)
try: bake.bake(gone, size=32); check(False, 'a missing image refuses')
except ValueError as e: check('hum2.jpg' in str(e) and gone.data.materials[0] == m, f'a missing image refuses, the piece untouched: {e}')

blendshi.unregister()
print('FAILED: ' + '; '.join(FAIL) if FAIL else 'all ok')
if FAIL: sys.exit(1)

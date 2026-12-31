# Bake textures on a made-up piece, no Kenshi install needed: a grid with two procedural materials (a checker through a colour ramp with bump,
# and a flat colour) comes out with one material whose colour image holds both and whose normal map holds the bump; a missing image refuses.
#   blender -b --factory-startup --python-exit-code 1 --python tests/test_bake.py
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import blendshi
blendshi.register()
from blendshi import bake
import numpy as np

FAIL = []


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what)
    if not ok: FAIL.append(what)


def pixels(im):
    px = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(px)
    return px.reshape(im.size[1], im.size[0], 4)


for o in list(bpy.data.objects): bpy.data.objects.remove(o)
bpy.ops.mesh.primitive_grid_add(x_subdivisions=8, y_subdivisions=8, size=1)
ob = bpy.context.active_object; ob.name = 'piece'

checker = bpy.data.materials.new('checker'); checker.use_nodes = True
t = checker.node_tree; p = t.nodes['Principled BSDF']
tex = t.nodes.new('ShaderNodeTexChecker'); tex.inputs['Scale'].default_value = 5
ramp = t.nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].color = (0.4, 0.1, 0.05, 1); ramp.color_ramp.elements[1].color = (1, 0.5, 0.3, 1)
t.links.new(tex.outputs['Fac'], ramp.inputs['Fac']); t.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
bump = t.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 1
t.links.new(tex.outputs['Fac'], bump.inputs['Height']); t.links.new(bump.outputs['Normal'], p.inputs['Normal'])
blue = bpy.data.materials.new('blue'); blue.use_nodes = True
blue.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.0, 0.1, 0.8, 1)
ob.data.materials.append(checker); ob.data.materials.append(blue)
for f in ob.data.polygons: f.material_index = 1 if f.center.x > 0.25 else 0

mat = bake.bake(ob, size=128)
check(len(ob.material_slots) == 1 and ob.material_slots[0].material == mat, 'one material left on the piece')
colour = next(n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image.colorspace_settings.name != 'Non-Color')
normal = next(n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image.colorspace_settings.name == 'Non-Color')
check(colour.packed_file is not None and normal.packed_file is not None, 'both images packed into the file')
c = pixels(colour)[..., :3]
check(len(np.unique(np.round(c[16:-16, 16:-16] * 20).reshape(-1, 3), axis=0)) >= 3, 'the colour image holds the checker and the blue')
check((c[..., 2] > c[..., 0] + 0.2).any() and (c[..., 0] > c[..., 2] + 0.2).any(), 'blue from one material, red-orange from the other')
n = pixels(normal)[..., :3]
check(np.abs(n[..., :2] - 0.5).max() > 0.05, 'the normal map holds the bump')
check(checker.use_fake_user and blue.use_fake_user, 'the old materials stay in the file')

bpy.ops.mesh.primitive_plane_add(); gone = bpy.context.active_object
m = bpy.data.materials.new('gone'); m.use_nodes = True
im = bpy.data.images.new('hum2.jpg', 4, 4); im.source = 'FILE'; im.filepath = '//no/such/hum2.jpg'
node = m.node_tree.nodes.new('ShaderNodeTexImage'); node.image = im
m.node_tree.links.new(node.outputs['Color'], m.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
gone.data.materials.append(m)
try: bake.bake(gone, size=32); check(False, 'a missing image refuses')
except ValueError as e: check('hum2.jpg' in str(e), f'a missing image refuses: {e}')

print('FAILED: ' + '; '.join(FAIL) if FAIL else 'all ok')
if FAIL: sys.exit(1)

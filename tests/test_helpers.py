# Runs the Fix the model buttons and Load fitted piece on a rig file with a real model, and Export to Kenshi with glowing lenses:
#   blender -b <rig.blend> --python tests/test_helpers.py -- <T-posed cuirass .glb> <fitted helmet .json> <helmet .glb>
import bpy, sys, os, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import blendshi
blendshi.register()
from blendshi import convert, dds, game
import numpy as np

a = sys.argv[sys.argv.index('--') + 1:]
FAIL = []


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what)
    if not ok: FAIL.append(what)


def select(ob):
    for o in bpy.context.view_layer.objects: o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob


before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=a[0])
model = next(o for o in bpy.data.objects if o not in before and o.type == 'MESH'); select(model)
faces = len(model.data.polygons)
bpy.ops.blendshi.mirror_skirt(below=0.97, ahead=-0.03)
check(len(model.data.polygons) > faces, f'mirror skirt: {len(model.data.polygons) - faces} faces copied to the back')
z = [model.matrix_world @ v.co for v in model.data.vertices]
bpy.ops.blendshi.raise_sleeves(x0=0.31, x1=0.45, back=0.10, up=0.14)
moved = [(model.matrix_world @ v.co - p) for v, p in zip(model.data.vertices, z)]
check(all(abs(m.z - 0.14) < 1e-4 for m, p in zip(moved, z) if abs(p.x) > 0.45) and all(m.length < 1e-6 for m, p in zip(moved, z) if abs(p.x) < 0.31),
      'raise sleeves: past To raised 0.14 m, within From unmoved')
print(bpy.ops.blendshi.paint_metal())
check(any(n.type == 'TEX_IMAGE' for n in model.active_material.node_tree.nodes), 'paint metal: the material has a metal map')
n = len(bpy.data.objects); print(bpy.ops.blendshi.split_arms(chest=0.33, below=0, cuffs=True))
check(len(bpy.data.objects) == n + 3 and model.hide_get(), 'split arms: chest, upper and fore made, the model hidden')
helmet = bpy.data.objects.get(os.path.splitext(os.path.basename(a[1]))[0])
print(bpy.ops.blendshi.load_fit(filepath=a[1], model=a[2]))
piece = bpy.data.objects[os.path.splitext(os.path.basename(a[1]))[0]]
check('fit' in piece and piece.data.materials and len(piece.vertex_groups) >= 30, f'load fitted piece: {piece.name} skinned, with its material')
out = tempfile.mkdtemp(prefix='blendshi-helpers-')
select(piece)
print(bpy.ops.blendshi.to_kenshi(directory=out, item='helm', size='1024', glow='LENSES', glow_alpha=170))
n = dds.decode(os.path.join(out, 'helm_n.dds'))
lit = (n[..., 3] < 200).sum()
check(open(os.path.join(out, 'helm_n.dds'), 'rb').read()[84:88] == b'DXT5' and 0 < lit < n[..., 3].size // 4,
      f'glowing lenses: the normal map is DXT5 with {lit} glowing texels')
sys.exit(1 if FAIL else 0)

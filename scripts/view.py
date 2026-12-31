# Draws the man of a Blendshi rig file at rest with fitted pieces (scripts/fit.py's or Export pieces' .json), four views, to check a fit
# without opening Blender:
#   blender -b <rig.blend> --python scripts/view.py -- <a.json>[,<b.json>...] <out prefix> <view size, metres> <centre x,y,z>
import bpy, sys, json
from mathutils import Matrix, Vector

a = sys.argv[sys.argv.index('--') + 1:]
sc = bpy.context.scene
arm = bpy.data.objects['Skeleton']; body = bpy.data.objects['Body']
if arm.animation_data: arm.animation_data.action = None
for pb in arm.pose.bones: pb.matrix_basis = Matrix()                    # the bind pose, where the pieces' .json lie
for m in body.modifiers:
    if m.type == 'MASK': m.show_viewport = m.show_render = False
for o in sc.objects:
    if o.type == 'MESH' and o is not body: o.hide_render = True
for k, f in enumerate(a[0].split(',')):
    d = json.load(open(f)); vs = []; fs = []
    for t in d['tris']:
        fs.append([len(vs), len(vs) + 1, len(vs) + 2])
        for c in t: p = c['p']; vs.append((p[0] / 10, -p[2] / 10, p[1] / 10))
    me = bpy.data.meshes.new('view%d' % k); me.from_pydata(vs, [], fs); o = bpy.data.objects.new('view%d' % k, me); sc.collection.objects.link(o)
    m = bpy.data.materials.new('view%d' % k); m.diffuse_color = [(.55, .3, .15, 1), (.3, .4, .6, 1), (.3, .6, .3, 1)][k % 3]; me.materials.append(m)
w = bpy.data.worlds.new('view'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.6, .6, .6, 1)
cam = bpy.data.cameras.new('view'); co = bpy.data.objects.new('view camera', cam); sc.collection.objects.link(co); sc.camera = co
cam.type = 'ORTHO'; cam.ortho_scale = float(a[2])
sc.render.engine = 'BLENDER_WORKBENCH'; sc.display.shading.color_type = 'MATERIAL'
sc.render.resolution_x = 600; sc.render.resolution_y = 800
c = Vector([float(x) for x in a[3].split(',')])
for i, d in enumerate([(0, -1, 0), (1, 0, 0), (0, 1, 0), (-.6, -.8, .3)]):
    d = Vector(d).normalized(); co.location = c + d * 5; co.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = f'{a[1]}{i}.png'; bpy.ops.render.render(write_still=True)

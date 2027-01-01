# Import from Kenshi on a made-up install (fake_kenshi.py), no game needed: a worn item bends with the bones as the game skins it, a weapon
# sits on Bip01 Prop2 at its offset through a clip, hair comes with the look, the body hides what the items' `hide body` and the part map say,
# imported items can't be selected or exported, a look made on another machine finds its files here, a woman's look goes on the woman (who
# shows, and whose items hide and show with her), and wrong files are refused.
#   blender -b --factory-startup --python-exit-code 1 --python tests/test_import.py
import bpy, json, os, struct, sys, tempfile, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fake_kenshi
import blendshi
from blendshi import bind, check as armour, clips, export, look, rig, woman
from mathutils import Matrix, Vector

FAIL = []


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what)
    if not ok: FAIL.append(what)


def png(path, w, h, pixel):
    """An RGBA PNG whose pixel (x, y from the top) is pixel(x, y)."""
    rows = b''.join(b'\0' + bytes(c for x in range(w) for c in pixel(x, y)) for y in range(h))
    def chunk(kind, data): return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows))
                + chunk(b'IEND', b''))


def blender(p): return Vector((p[0] / 10, -p[2] / 10, p[1] / 10))


def evaluated(ob):
    dg = bpy.context.evaluated_depsgraph_get(); e = ob.evaluated_get(dg); me = e.to_mesh()
    out = [e.matrix_world @ v.co for v in me.vertices]; e.to_mesh_clear(); return out


def apart(a, b): return max(((x - y).length for x, y in zip(a, b)), default=0.0)


def matrices_apart(a, b): return max(abs(a[i][j] - b[i][j]) for i in range(4) for j in range(4))


root = tempfile.mkdtemp(prefix='blendshi-fake-kenshi-')
files = fake_kenshi.write_install(root)
part_map = os.path.join(root, 'data', 'character', 'test_partmap.png')
png(part_map, 16, 4, lambda x, y: (255, 0, 0, 255) if x < 8 else (0, 0, 0, 255))      # red (hide parts 0x2) over the left half of u
OFFSET = {'position': [0.3, 1.2, -0.4], 'rotation': [0.9659258, 0.0, 0.0, 0.2588190]}    # 30 degrees about z


def look_file(path, **change):
    data = {'format': 'blendshi-look', 'version': 1, 'meitou': 'test', 'kenshi': root, 'mods': [],
            'race': {'id': 'test', 'name': 'Greenlander', 'sex': 'male', 'skeleton': files['skeleton']},
            'parts': [
                {'kind': 'skinned', 'item': 'Test Cuirass', 'itemId': '1-test.mod', 'slot': 'shirt', 'mesh': files['cuirass'], 'submeshes': None,
                 'textures': {'diffuse': files['diffuse'], 'normal': files['normal'], 'metal': None}, 'tint': None, 'bone': None, 'point': None,
                 'position': None, 'rotation': None, 'hideParts': 2, 'hideBody': ['pelvis']},
                {'kind': 'attached', 'item': 'Test Katana', 'itemId': '2-test.mod', 'slot': 'weapon', 'mesh': files['blade'], 'submeshes': None,
                 'textures': {'diffuse': files['diffuse'], 'normal': None, 'metal': None}, 'tint': [0.5, 0.5, 1.0], 'bone': 'Bip01 Prop2',
                 'point': 'hands', **OFFSET, 'hideParts': 0, 'hideBody': []},
                {'kind': 'body', 'item': None, 'itemId': None, 'slot': 'hair', 'mesh': files['hair'], 'submeshes': None,
                 'textures': {'diffuse': None, 'normal': None, 'metal': None}, 'tint': None, 'bone': None, 'point': None, 'position': None,
                 'rotation': None, 'hideParts': 0, 'hideBody': []}],
            'hiddenRegions': ['pelvis'], 'partMap': part_map, 'hiddenParts': 2}
    data.update(change)
    with open(path, 'w') as f: json.dump(data, f)
    return path


bpy.ops.wm.read_factory_settings(use_empty=True)
blendshi.register()
arm = rig.build(root)
check(arm.get(look.RIG_SKELETON) == 'male_skeleton.skeleton', 'the rig remembers its skeleton')
path = look_file(os.path.join(root, 'look.json'))
added, lines = look.import_look(path, root)
for line in lines: print('     ' + line)
by = {o[look.LOOK]: o for o in added}
check(set(by) == {'Test Cuirass', 'Test Katana', 'hair'}, f'three parts imported: {sorted(by)}')
col = bpy.data.collections[look.COLLECTION]
check(set(col.objects) == set(added), 'they are in the Kenshi look collection')
check(all(o.hide_select for o in added) and not set(added) & set(export.pieces()), 'they can\'t be selected and nothing exports them')

# The worn item in the bind pose stands where the game stores it, and bends through a clip as the game skins it
cuirass = by['Test Cuirass']
model = look.model_of(files['cuirass'], files['skeleton'])
bind_pose = clips.read(files['skeleton'], specs=())['bind']
arm.animation_data.action = bpy.data.actions['A-pose']; arm.data.pose_position = 'REST'; bpy.context.view_layer.update()
rest = evaluated(cuirass)
check(apart(rest, [blender(v * 10) for v in model.verts]) < 1e-5, f'the worn item stands where the game stores it ({apart(rest, [blender(v * 10) for v in model.verts]):.2e} m)')
arm.data.pose_position = 'POSE'
walk = clips.read(files['skeleton'], specs=('walk lower+walk upper',))['clips']['walk lower+walk upper']['frames']
arm.animation_data.action = bpy.data.actions['walk']
frame = 15
bpy.context.scene.frame_set(frame + 1)
posed = evaluated(cuirass)
moves = {n: look.bind_matrix(walk[frame][n]) @ look.bind_matrix(bind_pose[n]).inverted() for n in model.skeleton.names}
want = []
for v, joints, weights in zip(model.verts, model.joints, model.weights):
    g = Vector(v * 10); p = Vector()
    for j, w in zip(joints, weights):
        if w > 0: p += float(w) * (moves[model.skeleton.names[j]] @ g)
    want.append(blender(p))
check(apart(posed, rest) > 0.01, f'the clip moves the worn item ({apart(posed, rest):.3f} m)')
check(apart(posed, want) < 1e-4, f'it bends as the game skins it ({apart(posed, want):.2e} m)')

# The weapon sits on Bip01 Prop2 at its offset, in the bind pose and through the clip
katana = by['Test Katana']
check(katana.parent_type == 'BONE' and katana.parent_bone == 'Bip01 Prop2', 'the weapon hangs on Bip01 Prop2')
on_bone = arm.matrix_world @ look.to_blender(look.bind_matrix(walk[frame]['Bip01 Prop2']) @ look.game_matrix(OFFSET['position'], OFFSET['rotation']))
check(matrices_apart(katana.matrix_world, on_bone) < 1e-4, f'through the clip it stays at its offset ({matrices_apart(katana.matrix_world, on_bone):.2e})')
arm.data.pose_position = 'REST'; bpy.context.view_layer.update()
at_rest = arm.matrix_world @ look.attached_matrix(bind_pose, {'bone': 'Bip01 Prop2', **OFFSET})
check(matrices_apart(katana.matrix_world, at_rest) < 1e-5, 'in the bind pose it sits at its offset')
blade = look.model_of(files['blade'], None)
tip = max(range(len(blade.verts)), key=lambda i: blade.verts[i][1])
game_tip = look.bind_matrix(bind_pose['Bip01 Prop2']) @ look.game_matrix(OFFSET['position'], OFFSET['rotation']) @ Vector(blade.verts[tip] * 10)
check((evaluated(katana)[tip] - blender(game_tip)).length < 1e-5, 'its vertices stand where the game draws them')
arm.data.pose_position = 'POSE'

# The materials: the game's textures, the tint, the normal map's green turned the right way up
mat = cuirass.data.materials[0]
images = {n.image.name for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE'}
check({'test_d.dds', 'test_n.dds'} <= images, f'the worn item shows its textures ({sorted(images)})')
check(any(n.type == 'NORMAL_MAP' for n in mat.node_tree.nodes), 'with its normal map')
check(any(n.type == 'MIX' and n.blend_type == 'MULTIPLY' for n in katana.data.materials[0].node_tree.nodes), 'the weapon\'s tint is applied')

# The Body hides what the worn item hides: its hide body regions, and the part map's red under hide parts 0x2
body = bpy.data.objects['Body']
regions = body.data.attributes[bind.REGION_OF].data
hidden = {i for i in range(len(body.data.vertices)) if any(g.group == body.vertex_groups[bind.HIDDEN_REGIONS].index for g in body.data.vertices[i].groups)}
pelvis = bind.BODY_REGIONS.index('pelvis')
check(hidden and all(regions[i].value == pelvis for i in hidden), f'hide body pelvis hides the pelvis ({len(hidden)} vertices)')
mask = body.vertex_groups[look.PARTS_MASK].index
masked = {i for i, v in enumerate(body.data.vertices) if any(g.group == mask for g in v.groups)}
left = {i for i, (u, _) in enumerate(look.body_uvs(body)) if u < 0.5}
check(masked == left and masked, f'the part map hides its red half ({len(masked)} of {len(body.data.vertices)} vertices)')
check(body.modifiers[look.PARTS_MASK].invert_vertex_group, 'by a Mask modifier')

# Again, replacing: the same three; without hair: two
added, _ = look.import_look(path, root)
check(len(bpy.data.collections[look.COLLECTION].objects) == 3, 'importing again replaces the last look')
added, _ = look.import_look(path, root, hair=False)
check(sorted(o[look.LOOK] for o in added) == ['Test Cuirass', 'Test Katana'], 'hair can be left out')

# A look made on another machine finds its files in this Kenshi folder
far = os.path.join(root, 'far.json')
def far_path(p): return 'D:\\Steam\\steamapps\\common\\Kenshi\\' + os.path.relpath(p, root).replace('/', '\\')
look_file(far, race={'id': 'test', 'name': 'Greenlander', 'sex': 'male', 'skeleton': far_path(files['skeleton'])},
          parts=[{'kind': 'body', 'slot': 'hair', 'mesh': far_path(files['hair'])}], partMap=None, hiddenParts=0)
added, _ = look.import_look(far, root)
check([o[look.LOOK] for o in added] == ['hair'], 'a look from another machine finds its files here')

# A missing file is skipped with a line; the rest comes in
gone = look_file(os.path.join(root, 'gone.json'), parts=[{'kind': 'skinned', 'item': 'Lost', 'mesh': os.path.join(root, 'nowhere.mesh')},
                                                          {'kind': 'body', 'slot': 'hair', 'mesh': files['hair']}])
added, lines = look.import_look(gone, root)
check(len(added) == 1 and any('Lost' in l and 'not found' in l for l in lines), 'a missing mesh is skipped and named')
bad_bone = look_file(os.path.join(root, 'bone.json'), parts=[{'kind': 'attached', 'item': 'Odd', 'mesh': files['blade'], 'bone': 'Bip01 Tail',
                                                              'position': [0, 0, 0], 'rotation': [1, 0, 0, 0]}])
added, lines = look.import_look(bad_bone, root)
check(not added and any('Bip01 Tail' in l for l in lines), 'a bone the rig lacks is skipped and named')


# A weapon's own scale (the look tool writes Meitou's): along its blade twice as long, its tip where the game draws it
scaled = look_file(os.path.join(root, 'scaled.json'), parts=[{'kind': 'attached', 'item': 'Long', 'mesh': files['blade'], 'bone': 'Bip01 Prop2',
                                                             **OFFSET, 'scale': [1, 2, 1]}])
added, _ = look.import_look(scaled, root)
arm.data.pose_position = 'REST'; bpy.context.view_layer.update()
game_tip = look.bind_matrix(bind_pose['Bip01 Prop2']) @ look.game_matrix(OFFSET['position'], OFFSET['rotation']) @ \
    Matrix.Diagonal((1, 2, 1, 1)) @ Vector(blade.verts[tip] * 10)
check((evaluated(added[0])[tip] - blender(game_tip)).length < 1e-5, 'a weapon\'s own scale is kept')
arm.data.pose_position = 'POSE'

# The race's own body draws its head (at the game's v -1..0) from the head textures
from blendshi import dds
import numpy as np
head_dds = os.path.join(root, 'data', 'character', 'test_head_d.dds')
dds.write(np.full((8, 8, 4), 90, np.uint8), head_dds, True)
own = look_file(os.path.join(root, 'own.json'), parts=[{'kind': 'body', 'slot': 'body', 'mesh': files['hair'],
                                                        'textures': {'diffuse': files['diffuse'], 'normal': None, 'headDiffuse': head_dds}}])
added, _ = look.import_look(own, root, own_body=True)
nodes = added[0].data.materials[0].node_tree.nodes
images = {n.image.name: n for n in nodes if n.type == 'TEX_IMAGE'}
check(set(images) == {'test_d.dds', 'test_head_d.dds'}, f'the body has its own and its head\'s texture ({sorted(images)})')
head_in = images['test_head_d.dds'].inputs['Vector'].links
check(head_in and head_in[0].from_node.type == 'VECT_MATH' and head_in[0].from_node.operation == 'SUBTRACT', 'the head\'s is read one up')
picks = [n for n in nodes if n.type == 'MIX' and n.inputs['Factor'].links and n.inputs['Factor'].links[0].from_node.type == 'MATH']
check(len(picks) == 2 and all(n.inputs['Factor'].links[0].from_node.operation == 'GREATER_THAN' for n in picks),
      'colour and alpha switch to the head\'s above y 1')
check(bpy.data.objects['Body'].hide_get() and bpy.data.objects['Body'].get(look.OWN_BODY), 'the race\'s own body hides the man\'s')

def refused(path, words, what):
    try: look.import_look(path, root); check(False, what)
    except ValueError as e: check(all(w in str(e) for w in words), f'{what}: {e}')


refused(look_file(os.path.join(root, 'other.json'), format='something'), ['not a look file'], 'another file is refused')
refused(look_file(os.path.join(root, 'newer.json'), version=2), ['newer', 'update Blendshi'], 'a newer look file is refused')
refused(look_file(os.path.join(root, 'nobone.json'), parts=[{'kind': 'attached', 'mesh': files['blade']}]), ['bone'], 'an attached part without a bone is refused')
refused(look_file(os.path.join(root, 'badscale.json'), parts=[{'kind': 'attached', 'mesh': files['blade'], 'bone': 'Bip01 Prop2', **OFFSET,
                                                               'scale': [1, 2]}]), ['scale'], 'a scale that isn\'t [x, y, z] is refused')
robot = os.path.join(root, 'data', 'character', 'meshes', 'robot_skeleton', 'robot_skeleton.skeleton')
fake_kenshi.write_skeleton(robot)
refused(look_file(os.path.join(root, 'robot.json'), race={'id': 'test', 'name': 'Robot', 'sex': 'male', 'skeleton': robot}),
        ['robot_skeleton', 'male_skeleton', 'female_skeleton'], 'a character on neither body\'s skeleton is refused')

# A woman's look goes on the woman, who shows: her worn item bends with her bones, her weapon sits on her Bip01 Prop2, her body hides what
# they hide, and the man's body the last look hid is shown again
her_look = look_file(os.path.join(root, 'woman.json'), race={'id': 'test', 'name': 'Greenlander', 'sex': 'female', 'skeleton': files['woman_skeleton']},
                     parts=[{'kind': 'skinned', 'item': 'Her Cuirass', 'slot': 'shirt', 'mesh': files['woman_cuirass'],
                             'textures': {'diffuse': files['diffuse'], 'normal': None}, 'hideBody': ['pelvis']},
                            {'kind': 'attached', 'item': 'Her Katana', 'slot': 'weapon', 'mesh': files['blade'], 'bone': 'Bip01 Prop2', **OFFSET}])
check(not bind.woman_shows(), 'the man shows before')
added, lines = look.import_look(her_look, root)
for line in lines: print('     ' + line)
her, her_body = bpy.data.objects[bind.WOMAN_SKELETON], bpy.data.objects[bind.WOMAN_BODY]
by = {o[look.LOOK]: o for o in added}
check(bind.woman_shows() and bind.shown_rig() == (her, her_body), 'importing a woman\'s look shows the woman')
check(set(by) == {'Her Cuirass', 'Her Katana'} and all(o.parent == her for o in added), f'her items are on her skeleton ({sorted(by)})')
check(set(bpy.data.collections[look.COLLECTION].objects) == set(added), 'they replace the last look')
man_body = bpy.data.objects['Body']
check(not man_body.hide_get() and look.OWN_BODY not in man_body, 'the man\'s body the last look hid is shown again (behind the switch)')
her_cuirass, her_katana = by['Her Cuirass'], by['Her Katana']
her_model = look.model_of(files['woman_cuirass'], files['woman_skeleton'])
her_bind = clips.read(files['woman_skeleton'], specs=())['bind']
her.data.pose_position = 'REST'; bpy.context.view_layer.update()
rest = evaluated(her_cuirass); want = [her.matrix_world @ blender(v * 10) for v in her_model.verts]
check(apart(rest, want) < 1e-5, f'her worn item stands where the game stores it ({apart(rest, want):.2e} m)')
at_rest = her.matrix_world @ look.attached_matrix(her_bind, {'bone': 'Bip01 Prop2', **OFFSET})
check(matrices_apart(her_katana.matrix_world, at_rest) < 1e-5, 'her weapon sits on her Bip01 Prop2 at its offset')
her.data.pose_position = 'POSE'
her_walk = clips.read(files['woman_skeleton'], specs=('walk lower+walk upper',))['clips']['walk lower+walk upper']['frames']
her.animation_data.action = bpy.data.actions['walk female']; bpy.context.scene.frame_set(frame + 1)
moves = {n: look.bind_matrix(her_walk[frame][n]) @ look.bind_matrix(her_bind[n]).inverted() for n in her_model.skeleton.names}
want = []
for v, joints, weights in zip(her_model.verts, her_model.joints, her_model.weights):
    g = Vector(v * 10); p = Vector()
    for j, w in zip(joints, weights):
        if w > 0: p += float(w) * (moves[her_model.skeleton.names[j]] @ g)
    want.append(her.matrix_world @ blender(p))
posed = evaluated(her_cuirass)
check(apart(posed, rest) > 0.01 and apart(posed, want) < 1e-4, f'it bends with her clip as the game skins it ({apart(posed, want):.2e} m)')
regions = her_body.data.attributes[bind.REGION_OF].data
group = her_body.vertex_groups[bind.HIDDEN_REGIONS].index
hidden = {i for i, v in enumerate(her_body.data.vertices) if any(g.group == group for g in v.groups)}
check(hidden and all(regions[i].value == pelvis for i in hidden), f'her body hides the pelvis her item hides ({len(hidden)} vertices)')
mask = her_body.vertex_groups[look.PARTS_MASK].index
masked = {i for i, v in enumerate(her_body.data.vertices) if any(g.group == mask for g in v.groups)}
left = {i for i, (u, _) in enumerate(look.body_uvs(her_body)) if u < 0.5}
check(masked == left and masked, f'and the part map\'s red half ({len(masked)} of {len(her_body.data.vertices)} vertices)')
found, _, _ = armour.check(bpy.context, step=10)
check(set(found.checked) == {'Her Cuirass', 'Her Katana'}, f'Check the armour checks her items on her ({found.checked})')

# Her items hide with her and show again with her
woman.show('male', root)
check(all(o.hide_viewport and o.hide_render for o in added) and not man_body.hide_viewport, 'showing the man hides her items')
woman.show('female', root)
check(not any(o.hide_viewport or o.hide_render for o in added) and not any(woman.HER_HIDDEN in o for o in bpy.data.objects),
      'showing her again shows them, no marks left')

# A man's look again: the man shows, her items are gone and her body hides nothing the look hid
added, _ = look.import_look(path, root)
check(not bind.woman_shows() and all(o.parent == arm for o in added), 'a man\'s look shows the man again, on him')
check('Her Cuirass' not in bpy.data.objects and not any(her_body.vertex_groups[look.PARTS_MASK].index == g.group
      for v in her_body.data.vertices for g in v.groups), 'her items are gone, and her part-map mask is cleared')

# A rig built before the woman gets her from a woman's look
for n in (bind.WOMAN_BODY, bind.WOMAN_SKELETON): bpy.data.objects.remove(bpy.data.objects[n])
added, _ = look.import_look(her_look, root)
check(bind.woman_shows() and all(o.parent == bpy.data.objects[bind.WOMAN_SKELETON] for o in added) and len(added) == 2,
      'a rig without the woman gets her, dressed')

blendshi.unregister()
print(f'{len(FAIL)} failed' if FAIL else 'all passed')
sys.exit(1 if FAIL else 0)

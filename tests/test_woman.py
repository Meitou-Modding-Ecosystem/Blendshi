# The woman beside the man, on a made-up install (fake_kenshi.py), no game needed: the rig has her body on her own skeleton, hidden, with her
# A-pose, T-pose and clips; her body rests where the game's file has it and her clips put her bones where the game does; the Switch button
# hides the man (viewport and renders) and everything on him, shows her playing his clip's counterpart, puts each bound piece on her exactly as
# Export to Kenshi writes its woman's mesh, and masks her body as his; switching back shows just what was shown, and drops the copies.
#   blender -b --factory-startup --python-exit-code 1 --python tests/test_woman.py
import bpy, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import fake_kenshi
import blendshi
from blendshi import bind, clips, convert, export, game, rig, woman
from blendshi.motionlab.ogre.load import load_mesh

FAIL = []


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what); sys.stdout.flush()
    if not ok: FAIL.append(what)


def in_blender(verts): return np.stack([verts[:, 0] / 10, -verts[:, 2] / 10, verts[:, 1] / 10], 1)


def farthest(a, b):
    """The largest distance from a point of `a` to the nearest of `b`."""
    return max(float(np.linalg.norm(b - p, axis=1).min()) for p in a)


blendshi.register()
bpy.ops.wm.read_factory_settings(use_empty=True)
root = tempfile.mkdtemp(prefix='fake-kenshi-')
fake_kenshi.write_install(root)
os.environ['KENSHI_PATH'] = root                  # the Switch button reads the install from the preferences, else here
man = rig.build(root)
her = bpy.data.objects.get(bind.WOMAN_SKELETON); her_body = bpy.data.objects.get(bind.WOMAN_BODY)
check(her is not None and her_body is not None and her_body.parent == her, 'the rig has the woman: her body on her own skeleton')
check(her.hide_viewport and her_body.hide_viewport and her_body.hide_render and not bind.woman_shows(), 'she is hidden at first')
check(man.animation_data.action.name == 'A-pose' and bpy.context.view_layer.objects.active == man, 'the man shows in the A-pose, active')
check(all(f'{n} female' in bpy.data.actions for n in ('A-pose', 'T-pose', 'walk', 'jog', 'run', 'crouch walk', 'sitting chair', 'idle_stand_normal')),
      'her poses and clips are actions named <name> female')
check({b.name for b in her.data.bones} == set(fake_kenshi.WOMAN_NAMES), 'her skeleton has her bones (no jaw, two of her own)')

skeleton = game.path(root, game.FEMALE_SKELETON)
rest = in_blender(load_mesh(game.path(root, game.FEMALE_MESH), skeleton, units_per_metre=1.0).verts)
mine = np.array([tuple(her_body.matrix_world @ v.co) for v in her_body.data.vertices])
check(len(mine) == len(rest) and farthest(mine, rest) < 1e-5, f'her body rests where the game\'s file has it ({farthest(mine, rest):.2e} m)')

bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.2, depth=0.3, location=(0, 0, 1.25)); piece = bpy.context.object; piece.name = 'Chest'
bpy.ops.object.select_all(action='DESELECT'); piece.select_set(True); bpy.context.view_layer.objects.active = piece
man.animation_data.action = bpy.data.actions['A-pose']; bpy.context.scene.frame_set(1)
check(bpy.ops.kenshi.bind(how='body') == {'FINISHED'} and 'fit' in piece, 'a chest piece bound on the man')
piece['hide body'] = 'pelvis'
man.animation_data.action = bpy.data.actions['walk']

check(bpy.ops.blendshi.switch_body() == {'FINISHED'} and bind.woman_shows(), 'the Switch button shows the woman')
hidden = [o for o in (man, bpy.data.objects['Body'], piece) if not (o.hide_viewport and o.hide_render)]
check(not hidden, f'the man, his body and his pieces are hidden, in renders too ({[o.name for o in hidden]})')
check(not her.hide_viewport and not her_body.hide_viewport and not her_body.hide_render, 'her skeleton and body show')
check(her.animation_data.action.name == 'walk female' and bpy.context.view_layer.objects.active == her, 'she plays walk female, active')
check(bind.shown_rig() == (her, her_body), 'the rig shown is hers (Check the armour, Export clip)')
ref = clips.read(skeleton, specs=('walk lower+walk upper',))['clips']['walk lower+walk upper']['frames']
her.animation_data.action = bpy.data.actions['walk female']; worst = 0.0
for f in range(len(ref)):
    bpy.context.scene.frame_set(f + 1)
    for pb in her.pose.bones:
        if pb.name in ref[f]: worst = max(worst, ((her.matrix_world @ pb.head) - rig.blender(ref[f][pb.name][:3])).length)
check(worst < 1e-4, f'walk female puts her bones where the game\'s clip does ({worst:.2e} m)')
her.animation_data.action = bpy.data.actions['A-pose female']; bpy.context.scene.frame_set(1)          # shown: hidden, she isn't posed
hand = her.pose.bones['Bip01 L Hand']
check(hand.head.z - hand.bone.head_local.z > 0.1, f'her A-pose raises her arms ({hand.bone.head_local.z:.2f} m to {hand.head.z:.2f} m)')

her.animation_data.action = bpy.data.actions['walk female']
copy = bpy.data.objects.get('Chest (woman)')
check(copy is not None and copy.parent == her and any(m.type == 'ARMATURE' and m.object == her for m in copy.modifiers),
      'the piece shows on her, skinned to her skeleton')
region = bpy.data.objects['Body female'].data.attributes[bind.REGION_OF].data
masked = {i for g in her_body.vertex_groups if g.name == bind.HIDDEN_REGIONS for i in range(len(her_body.data.vertices))
          if any(x.group == g.index for x in her_body.data.vertices[i].groups)}
check(masked and all(region[i].value == bind.BODY_REGIONS.index('pelvis') for i in masked), f'her body hides what the piece hides ({len(masked)} vertices)')

out = tempfile.mkdtemp(prefix='woman-')
bpy.ops.blendshi.switch_body()
export.export(out, {piece})
convert.convert('chest', out, 64, [(os.path.join(out, 'Chest.json'), os.path.join(out, 'Chest.glb'))], root, log=lambda line: None)
bpy.ops.blendshi.switch_body(); copy = bpy.data.objects['Chest (woman)']
written = in_blender(load_mesh(os.path.join(out, 'chest_female.mesh'), skeleton, units_per_metre=1.0).verts)
shown = np.array([tuple(copy.matrix_world @ v.co) for v in copy.data.vertices])
check(farthest(shown, written) < 1e-4 and farthest(written, shown) < 1e-4,
      f'the piece on her is where Export to Kenshi writes her mesh ({farthest(shown, written):.2e} m)')

check(bpy.ops.blendshi.switch_body() == {'FINISHED'} and not bind.woman_shows(), 'switching again shows the man')
check(not man.hide_viewport and not piece.hide_viewport and not piece.hide_render and her.hide_viewport and her_body.hide_render,
      'he and his piece show, she is hidden')
check(man.animation_data.action.name == 'walk' and bpy.context.view_layer.objects.active == man, 'he plays walk again, active')
check('Chest (woman)' not in bpy.data.objects and woman.COPIES not in bpy.data.collections, 'the copies are dropped')
check(not any(woman.HIDDEN in o for o in bpy.data.objects), 'no marks left on his objects')

for n in (bind.WOMAN_BODY, bind.WOMAN_SKELETON): bpy.data.objects.remove(bpy.data.objects[n])
check(woman.show('female', root).startswith('Showing the woman') and bpy.data.objects.get(bind.WOMAN_SKELETON),
      'a rig built before the woman gets her at the first switch')

print(f'{len(FAIL)} failed' if FAIL else 'all passed')
sys.stdout.flush()
os._exit(1 if FAIL else 0)

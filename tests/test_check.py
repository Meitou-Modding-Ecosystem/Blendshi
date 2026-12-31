# Check the armour on a made-up install (fake_kenshi.py), no game needed. A clip that swings the left arm into a plate riding the chest flags
# the plate as sinking on exactly those frames; a strap from the chest to the arm stretches on the same frames; a clip that swings the right
# arm across the body flags the blade in hand as passing through the right thigh on exactly those frames; the rig's walk flags nothing;
# skin the game hides is no fault; the look's items are told apart (armour, weapon, hair).
#   blender -b --factory-startup --python-exit-code 1 --python tests/test_check.py
import bpy, json, math, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fake_kenshi
import blendshi
from blendshi import bind, check, look, rig
from mathutils import Matrix, Vector

FAIL = []


def ok(good, what):
    print(('ok   ' if good else 'FAIL ') + what, flush=True)        # flushed, so a crash still shows the last check
    if not good: FAIL.append(what)


def blender(p): return Vector((p[0] / 10, -p[2] / 10, p[1] / 10))


TRIS = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]


def box(name, lo, hi, bone_of):
    """A box between two game-space corners, its faces outward, each corner on the bone bone_of(corner) gives, skinned to the rig."""
    corners = [[(lo, hi)[i >> k & 1][k] for k in range(3)] for i in range(8)]
    me = bpy.data.meshes.new(name); me.from_pydata([blender(c) for c in corners], [], TRIS); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    for i, c in enumerate(corners):
        b = bone_of(c)
        (ob.vertex_groups.get(b) or ob.vertex_groups.new(name=b)).add([i], 1.0, 'REPLACE')
    ob.parent = arm; ob.matrix_parent_inverse = Matrix(); ob.matrix_basis = Matrix()
    ob.modifiers.new('Skeleton', 'ARMATURE').object = arm
    return ob


def on_bone(name, lo, hi, bone):
    """A box held on a bone (a weapon in hand), standing where the corners say in the bind pose."""
    corners = [[(lo, hi)[i >> k & 1][k] for k in range(3)] for i in range(8)]
    me = bpy.data.meshes.new(name); me.from_pydata([blender(c) for c in corners], [], TRIS); me.update()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    arm.data.pose_position = 'REST'; bpy.context.view_layer.update()
    ob.parent = arm; ob.parent_type = 'BONE'; ob.parent_bone = bone
    bpy.context.view_layer.update(); ob.matrix_world = Matrix()
    arm.data.pose_position = 'POSE'
    return ob


def swung(bone, axis, degrees):
    """The bone's pose (rotation_quaternion) that turns it, and all below it, about the world axis through its head."""
    B = arm.data.bones[bone].matrix_local; h = B.translation
    turn = Matrix.Translation(h) @ Matrix.Rotation(math.radians(degrees), 4, axis) @ Matrix.Translation(-h)
    return (B.inverted() @ turn @ B).to_quaternion()


def test_clip():
    """Frames 1-30: the left arm swung forward 20 degrees on 11-15, the right arm swung in across the body 10 degrees on 21-25, at rest
    otherwise. Keys are constant, so the frames between are exactly one or the other."""
    act = bpy.data.actions.new('check test'); arm.animation_data.action = act
    keys = {1: {}, 11: {'Bip01 L UpperArm': ('X', -20)}, 16: {}, 21: {'Bip01 R UpperArm': ('Y', -10)}, 26: {}, 30: {}}
    for f, turned in keys.items():
        for pb in arm.pose.bones:
            pb.rotation_mode = 'QUATERNION'; pb.location = (0, 0, 0)
            pb.rotation_quaternion = swung(pb.name, *turned[pb.name]) if pb.name in turned else (1, 0, 0, 0)
            pb.keyframe_insert('rotation_quaternion', frame=f); pb.keyframe_insert('location', frame=f)
    for fc in fcurves(act):
        for k in fc.keyframe_points: k.interpolation = 'CONSTANT'
    return act


def fcurves(act):
    """The action's curves: Blender 4.2's own list, or the channel bag of the Skeleton's slot (4.4 on)."""
    if hasattr(act, 'fcurves') and len(act.fcurves): return act.fcurves
    from bpy_extras import anim_utils
    return anim_utils.action_get_channelbag_for_slot(act, arm.animation_data.action_slot).fcurves


root = tempfile.mkdtemp(prefix='blendshi-fake-kenshi-')
files = fake_kenshi.write_install(root)
bpy.ops.wm.read_factory_settings(use_empty=True)
blendshi.register()
arm = rig.build(root)
walk = bpy.data.actions['walk']
body = bpy.data.objects['Body']
masks = {m.name: m.show_viewport for m in body.modifiers if m.type == 'MASK'}
for m in body.modifiers:
    if m.type == 'MASK': m.show_viewport = False       # the whole man shown, as with Hide body's part-map masks switched off

# A plate 1 cm in front of the left upper arm, riding the chest: the arm swung forward goes into it.
plate = box('Plate', (1.6, 13.0, 0.45), (2.1, 14.0, 0.55), lambda c: 'Bip01 Spine2')
# A strap beside the arm, clear of the skin, its top on the chest and its bottom on the arm: the swing stretches it.
strap = box('Strap', (2.6, 11.8, -0.1), (2.8, 12.0, 0.1), lambda c: 'Bip01 Spine2' if c[1] > 11.9 else 'Bip01 L UpperArm')
# A blade in the right hand, hanging down its side clear of the thigh: the arm swung in across the body puts it through the thigh.
blade = on_bone('Blade', (-2.1, 2.0, 0.25), (-1.9, 8.4, 0.35), 'Bip01 Prop2')
act = test_clip()

armour, weapons, skin = check.gather(arm)
ok(set(armour) == {plate, strap} and weapons == [blade] and [o.name for o in skin] == ['Body'],
   f'it checks the pieces and the weapon in hand against the Body: {[o.name for o in armour]}, {[o.name for o in weapons]}')

found, checked, frames = check.check(bpy.context)
said = check.lines(found, 2.0)
for line in said: print('     ' + line)
ok(checked == act and frames == (1, 30), f'it plays the Skeleton\'s action, frames {frames}')
ok(found.frames('Plate', 'sinks') == list(range(11, 16)), f'the plate sinks on frames 11-15 only: {found.frames("Plate", "sinks")}')
worst = max(v[0] for v in found.get(('Plate', 'sinks'), {0: (0,)}).values())
ok(worst > bind.SINK, f'by more than 3 mm: {worst * 1000:.1f} mm')
ok(not found.frames('Plate', 'stretches'), 'the plate, on one bone, never stretches')
ok(found.frames('Strap', 'stretches') == list(range(11, 16)), f'the strap stretches on frames 11-15 only: {found.frames("Strap", "stretches")}')
ok(not found.frames('Strap', 'sinks'), 'the strap, clear of the skin, never sinks')
ok(found.frames('Blade', 'through') == list(range(21, 26)), f'the blade passes through the body on frames 21-25 only: {found.frames("Blade", "through")}')
bones = {b for v in found.get(('Blade', 'through'), {}).values() for b in v[2]}
ok(bones == {'Bip01 R Thigh'}, f'through the right thigh, the hand holding it left out: {bones}')
ok(any(l.startswith('Plate: sinks into the body on frames 11-15') for l in said), 'the list says the plate sinks on frames 11-15')
ok(any(l.startswith('Blade: passes through the body on frames 21-25 (R Thigh)') for l in said), 'the list names the thigh')
ok(bpy.context.scene.frame_current == 1 and arm.animation_data.action == act, 'the frame and action are left as they were')
ok(not found.masks, 'with no mask on, no skin is left out')

check.select_faults(found)
ok(sum(v.select for v in plate.data.vertices) == 8, 'all the plate\'s corners are selected (each sinks)')
ok(sum(v.select for v in blade.data.vertices) > 0, 'the blade\'s vertices at fault are selected')
ok(not any(e.select for e in plate.data.edges) and not any(f.select for f in plate.data.polygons),
   'only vertices: no edge or face is selected (writing an edge\'s selection crashes Blender 5.0.1)')
ok(check.first_fault(found) == 11, f'it shows the worst sinking frame, the first of equals: {check.first_fault(found)}')
ok(check.runs([3, 4, 5, 9, 12, 13]) == '3-5, 9, 12-13' and check.runs([2, 4, 6], 2) == '2-6', 'frames read as runs')

# The same clip with the left upper arm's skin hidden (as armour hides it in game): the plate sinks into nothing shown.
g = body.vertex_groups.new(name='test hidden')
heavy = check.heaviest(body, arm)
g.add([i for i, b in enumerate(heavy) if b == 'Bip01 L UpperArm'], 1.0, 'REPLACE')
m = body.modifiers.new('test hidden', 'MASK'); m.vertex_group = g.name; m.invert_vertex_group = True
found, *_ = check.check(bpy.context)
ok(not found.frames('Plate', 'sinks'), 'skin the game hides is no fault')
ok(found.masks == ['test hidden'], f'and the masks that hid it are named: {found.masks}')
ok(m.show_viewport and all(not x.show_viewport for x in body.modifiers if x.type == 'MASK' and x != m), 'the Body\'s masks are put back')
body.modifiers.remove(m)

# The rig's walk, which swings the right arm forward, bends the spine and lifts the left thigh: nothing at fault.
arm.animation_data.action = walk
found, *_ = check.check(bpy.context)
ok(not found, f'the walk flags nothing: {check.lines(found, 2.0)}')
check.select_faults(found)
ok(not any(v.select for o in (plate, strap, blade) for v in o.data.vertices), 'with nothing at fault, nothing is left selected')

# Every other frame: the same frames found among those checked.
arm.animation_data.action = act
found, *_ = check.check(bpy.context, step=2)
ok(found.frames('Plate', 'sinks') == [11, 13, 15], f'every other frame: {found.frames("Plate", "sinks")}')

# A look's items: its worn armour is checked, its weapon in hand too, its hair is not.
for o in (plate, strap, blade): bpy.data.objects.remove(o)
lp = os.path.join(root, 'look.json')
with open(lp, 'w') as f:
    json.dump({'format': 'blendshi-look', 'version': 1, 'race': {'name': 'Greenlander', 'sex': 'male', 'skeleton': files['skeleton']},
               'parts': [{'kind': 'skinned', 'item': 'Test Cuirass', 'slot': 'body', 'mesh': files['cuirass']},
                         {'kind': 'attached', 'item': 'Test Katana', 'slot': 'weapon', 'mesh': files['blade'], 'bone': 'Bip01 Prop2',
                          'position': [0, 0, 0], 'rotation': [1, 0, 0, 0]},
                         {'kind': 'body', 'slot': 'hair', 'mesh': files['hair']}]}, f)
added, _ = look.import_look(lp, root)
by = {o[look.LOOK]: o for o in added}
ok(by['Test Cuirass'][look.LOOK_KIND] == 'skinned' and by['hair'][look.LOOK_SLOT] == 'hair', 'imported parts carry their kind and slot')
armour, weapons, skin = check.gather(arm)
ok(armour == [by['Test Cuirass']] and weapons == [by['Test Katana']], f'the look\'s armour and weapon are checked, its hair is not: '
   f'{[o.name for o in armour]}, {[o.name for o in weapons]}')
arm.animation_data.action = walk
found, *_ = check.check(bpy.context)
print('     ' + '\n     '.join(check.lines(found, 2.0) or ['nothing at fault']))
ok(not found.frames('Test Cuirass', 'stretches'), 'the look\'s cuirass, on the chest, doesn\'t stretch in the walk')

bpy.ops.blendshi.check_armour()
ok(check.TEXT in bpy.data.texts and bpy.data.texts[check.TEXT].as_string().startswith('Check the armour: walk'), 'the operator writes the list')
blendshi.unregister()

print(f'{len(FAIL)} failed' if FAIL else 'all passed')
sys.exit(1 if FAIL else 0)

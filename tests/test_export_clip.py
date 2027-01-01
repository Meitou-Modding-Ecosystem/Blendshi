# Export clip to Kenshi on a made-up install (fake_kenshi.py), no game needed, with PZA's Kenshi Motion Lab from MOTIONLAB (CI clones it): the
# rig's walk written as keyed plays back in the written .skeleton exactly as the rig's own clip, under the clip's name; `hit` markers inside the
# action are its blows, in seconds from its first frame; a mod built from it carries them; and a folder without Motion Lab isn't taken for one.
#   MOTIONLAB=<Motion Lab clone> blender -b --factory-startup --python-exit-code 1 --python tests/test_export_clip.py
import bpy, json, os, struct, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import fake_kenshi
import blendshi
from blendshi import clip_export, clips, rig

FAIL = []


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what)
    if not ok: FAIL.append(what)


def glb_animations(path):
    with open(path, 'rb') as f: data = f.read()
    length = struct.unpack_from('<I', data, 12)[0]
    return [a.get('name') for a in json.loads(data[20:20 + length]).get('animations', [])], struct.unpack_from('<I', data, 8)[0] == len(data)


def played_back(skeleton, name, reference, fps=30.0):
    """The largest distance, in game units, between a bone in the written clip and in the reference frames. Bip01 Prop2 is left out: the
    made-up skeleton holds it at the wrist, which Motion Lab's writer moves to a weapon's hold on purpose (the game's skeleton doesn't)."""
    sys.path.insert(0, lab)
    from motionlab import kenshi_export as ke
    names, _, sample, _ = ke.sampler(skeleton, name)
    worst = (0.0, '', 0)
    for f, frame in enumerate(reference):
        W = sample(f / fps)
        for i, n in enumerate(names):
            if n in frame and n != 'Bip01 Prop2': worst = max(worst, (float(np.linalg.norm(W[i][:3, 3] * 10 - np.array(frame[n][:3]))), n, f))
    return worst[0]


blendshi.register()
bpy.ops.wm.read_factory_settings(use_empty=True)
lab = clip_export.find('')
check(lab is not None, f'Motion Lab found (MOTIONLAB={os.environ.get("MOTIONLAB")})')
if lab is None: print('test_export_clip: set MOTIONLAB to a Motion Lab clone'); sys.stdout.flush(); os._exit(1)
check(not clip_export.is_motionlab(tempfile.mkdtemp()), 'an empty folder is not Motion Lab')

root = tempfile.mkdtemp(prefix='fake-kenshi-')
files = fake_kenshi.write_install(root)
arm = rig.build(root)
scene = bpy.context.scene
walk = bpy.data.actions['walk']
start, end = clip_export.frames(walk)
for frame in (start + 9, start + 19): scene.timeline_markers.new('hit', frame=frame)
scene.timeline_markers.new('hit', frame=end + 30)        # after the action: not one of its blows
scene.timeline_markers.new('step', frame=start + 5)      # another name: not a blow
check(clip_export.hits(scene, walk) == [round(9 / 30, 4), round(19 / 30, 4)], f'hit markers inside the action are its blows: {clip_export.hits(scene, walk)}')

out = tempfile.mkdtemp(prefix='clip-')
was = arm.animation_data.action
result, lines = clip_export.export(walk, out, 'test_walk', lab, root, races=('human_male',), mode='keyed')
for line in lines: print('     ' + line)
check(arm.animation_data.action == was, 'the rig plays what it played before')
names, whole = glb_animations(os.path.join(out, 'test_walk.glb'))
check(names == ['test_walk'] and whole, f'the saved .glb holds one clip named test_walk ({names}), its length field right')
skeleton = result['races']['human_male']['skeleton']
check(os.path.isfile(skeleton) and skeleton.endswith(os.path.join('human_male', 'test_walk.skeleton')), f'wrote {skeleton}')
reference = clips.read(files['skeleton'], specs=('walk lower+walk upper',))['clips']['walk lower+walk upper']['frames']
worst = played_back(skeleton, 'test_walk', reference)
check(worst < 1e-3, f'the written clip plays as the rig\'s, every bone within {worst:.6f} game units')
check(result['hits_s'] == [round(9 / 30, 4), round(19 / 30, 4)], 'the result lists the blows')
check(os.path.isfile(os.path.join(out, 'test_walk.clip.json')), 'test_walk.clip.json written')

try:
    result, lines = clip_export.export(walk, out, 'test_walk', lab, root, races=('human_male',), mode='keyed',
                                       package={'mod_name': 'TestMoves', 'weapon_kind': 'katana', 'heavy': False})
    mod = result.get('mod') or ''
    contract = json.load(open(os.path.join(mod, 'combat_contract.json'))) if os.path.isfile(os.path.join(mod, 'combat_contract.json')) else {}
    move = (contract.get('moves') or [{}])[0]
    check(os.path.isfile(os.path.join(mod, 'TestMoves.mod')) and os.path.isfile(os.path.join(mod, 'meitou.json')), f'the mod is in {mod}')
    check(move.get('hit_time_s') == round(9 / 30, 3) and len(move.get('hits') or []) == 2, f'the mod\'s move takes the markers\' blows: {move.get("hit_time_s")}, {move.get("hits")}')
except RuntimeError as e:
    check(False, f'Make a mod: {e}')

try:
    clip_export.export(walk, out, 'bad', lab, root, races=('elf',), mode='keyed')
    check(False, 'an unknown race is refused')
except RuntimeError as e:
    check('unknown race' in str(e), f'an unknown race is refused: {e}')

print(f'{len(FAIL)} failed' if FAIL else 'all passed')
sys.stdout.flush()
os._exit(1 if FAIL else 0)

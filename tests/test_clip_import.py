# Import clips from a .skeleton on a made-up install (fake_kenshi.py), no game needed: a mod's file with its own bones, and files of clips
# alone for the man and the woman (their tracks name bones by handle, and hers differ from his), become actions that put the bones where the
# file does; the woman's go on her Skeleton as <clip> female; a word list takes some clips only; the preferences' Extra clip files come with a
# rig built; and files that can't be read are refused or skipped with the reason.
#   blender -b --factory-startup --python-exit-code 1 --python tests/test_clip_import.py
import bpy, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fake_kenshi
from fake_kenshi import quat, NAMES, WOMAN_BONES, WOMAN_NAMES, BONES
import blendshi
from blendshi import bind, clip_import, clips, game, rig, woman

FAIL = []


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what); sys.stdout.flush()
    if not ok: FAIL.append(what)


def swing(names, bone, degrees):
    """A clip turning one bone forward and back over a second."""
    return {names.index(bone): [(0, quat((1, 0, 0), 0)), (0.5, quat((1, 0, 0), degrees)), (1, quat((1, 0, 0), 0))]}


def worst(arm, action, path, clip, base=None):
    """The largest distance between a bone as the action plays it and as the file has it (the arm shown, so posed)."""
    frames = clips.read(path, specs=(clip,), bones_from=base)['clips'][clip]['frames']
    arm.animation_data.action = bpy.data.actions[action]; far = 0.0
    for f, frame in enumerate(frames):
        bpy.context.scene.frame_set(f + 1)
        for pb in arm.pose.bones:
            if pb.name in frame: far = max(far, ((arm.matrix_world @ pb.head) - rig.blender(frame[pb.name][:3])).length)
    return far


blendshi.register()
bpy.ops.wm.read_factory_settings(use_empty=True)
root = tempfile.mkdtemp(prefix='fake-kenshi-'); fake_kenshi.write_install(root)
os.environ['KENSHI_PATH'] = root
mods = tempfile.mkdtemp(prefix='mod-')
own = os.path.join(mods, 'mod_anims_male.skeleton')
fake_kenshi.write_skeleton(own, BONES, {'mod_wave': swing(NAMES, 'Bip01 R UpperArm', -80), 'mod_kick': swing(NAMES, 'Bip01 L Thigh', -70)})
him = os.path.join(mods, 'mod_dance_m.skeleton')
fake_kenshi.write_skeleton(him, BONES, {'mod_bow': swing(NAMES, 'Bip01 Spine1', 40)}, own_bones=False)
her_file = os.path.join(mods, 'mod_dance_f.skeleton')
fake_kenshi.write_skeleton(her_file, WOMAN_BONES, {'mod_curtsy': swing(WOMAN_NAMES, 'Bip01 L Calf', 50)}, own_bones=False)

check(clip_import.sex_of(own, NAMES) == 'male' and clip_import.sex_of(her_file, []) == 'female' and clip_import.sex_of(him, []) == 'male'
      and clip_import.sex_of('x_female.skeleton', []) == 'female' and clip_import.sex_of('x_male.skeleton', []) == 'male',
      'the body is told by the bones, else by the name')
check(clip_import.wanted(['kr_wave', 'kr_kick', 'idle'], 'wave, IDLE') == ['kr_wave', 'idle'] and clip_import.wanted(['a', 'b'], '') == ['a', 'b'],
      'the word list takes the clips containing any word; none takes all')

man = rig.build(root)
sex, added = clip_import.load(own, root, only='wave')
check(sex == 'male' and added == ['mod_wave'] and 'mod_kick' not in bpy.data.actions, f'a file with bones: the clips asked for, the man\'s ({added})')
check(man.animation_data.action.name == 'A-pose', 'the man keeps playing what he played')
far = worst(man, 'mod_wave', own, 'mod_wave')
check(far < 1e-4, f'mod_wave puts his bones where the file does ({far:.2e} m)')
check(bpy.ops.blendshi.import_clips(filepath=him) == {'FINISHED'} and 'mod_bow' in bpy.data.actions, 'a file of clips alone for the man, by the button')
far = worst(man, 'mod_bow', him, 'mod_bow', game.path(root, game.MALE_SKELETON))
check(far < 1e-4, f'mod_bow, read with his skeleton, puts his bones where the game would ({far:.2e} m)')

sex, added = clip_import.load(her_file, root)
check(sex == 'female' and added == ['mod_curtsy female'], f'a file of clips alone for the woman: her clip, named <clip> female ({added})')
her = bpy.data.objects[bind.WOMAN_SKELETON]
woman.show('female', root)
far = worst(her, 'mod_curtsy female', her_file, 'mod_curtsy', game.path(root, game.FEMALE_SKELETON))
check(far < 1e-4, f'mod_curtsy, read with her skeleton (her handles), puts her bones where the game would ({far:.2e} m)')
scrambled = clips.read(her_file, specs=('mod_curtsy',), bones_from=game.path(root, game.MALE_SKELETON))['clips']['mod_curtsy']['frames']
right = clips.read(her_file, specs=('mod_curtsy',), bones_from=game.path(root, game.FEMALE_SKELETON))['clips']['mod_curtsy']['frames']
moved = lambda frames, bone: max(abs(f[bone][1] - frames[0][bone][1]) for f in frames)
check(moved(right, 'Bip01 L Foot') > 0.5 and moved(scrambled, 'Bip01 L Foot') < 0.5, 'read with his handles her clip would turn other bones: the body matters')
woman.show('male', root)

for path, why in ((os.path.join(mods, 'none.skeleton'), 'No file'), (own, 'matches')):
    try: clip_import.load(path, root, only='nothing at all' if path == own else ''); check(False, f'{why}: refused')
    except ValueError as e: check(why in str(e), f'refused: {e}')

bpy.ops.wm.read_factory_settings(use_empty=True)
man = rig.build(root)
said = []
clip_import.load_extra(f'{own}; {her_file}\n{os.path.join(mods, "gone.skeleton")}', root, man, log=said.append)
check('mod_wave' in bpy.data.actions and 'mod_kick' in bpy.data.actions and 'mod_curtsy female' in bpy.data.actions,
      'Extra clip files: every clip of each file, the woman\'s on her')
check(len(said) == 3 and 'skipped' in said[2], f'a file that can\'t be read is skipped, with the reason ({said[2] if len(said) > 2 else said})')

print(f'{len(FAIL)} failed' if FAIL else 'all passed')
sys.stdout.flush()
os._exit(1 if FAIL else 0)

# The scene scripts/build_scene.py saves, from a made-up install (fake_kenshi.py), no game needed: the rig in the A-pose and selected, frames
# 1 to 30, the timeline turned into the Action Editor, and all of it still so when the file is opened again.
#   blender -b --factory-startup --python-exit-code 1 --python tests/test_scene.py
import bpy, sys, os, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import fake_kenshi

FAIL = []


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what)
    if not ok: FAIL.append(what)


tmp = tempfile.mkdtemp(prefix='blendshi-scene-')
root = os.path.join(tmp, 'Kenshi'); fake_kenshi.write_install(root)
out = os.path.join(tmp, 'rig.blend')
script = os.path.join(os.path.dirname(HERE), 'scripts', 'build_scene.py')
blender = [bpy.app.binary_path, '-b', '--factory-startup', '--python-exit-code', '1', '--python'] if bpy.app.binary_path else [sys.executable]
p = subprocess.run(blender + [script, '--', out, root], capture_output=True, text=True)      # bpy as a Python module has no Blender to start
check(p.returncode == 0 and os.path.isfile(out), 'build_scene.py saves the scene' + ('' if p.returncode == 0 else ':\n' + p.stdout[-2000:] + p.stderr[-2000:]))
if os.path.isfile(out):
    bpy.ops.wm.open_mainfile(filepath=out, load_ui=True)
    sc = bpy.context.scene; arm = bpy.data.objects.get('Skeleton')
    check(arm is not None and 'Body' in bpy.data.objects, 'the Skeleton and the Body are there')
    her = bpy.data.objects.get('Skeleton female')
    check(her is not None and her.hide_viewport and 'walk female' in bpy.data.actions, 'the woman is there, hidden, with her clips')
    check(arm.animation_data.action.name == 'A-pose', f'it opens in the A-pose ({arm.animation_data.action.name})')
    check(sc.frame_start == 1 and sc.frame_end == 30 and sc.render.fps == 30, f'frames 1 to 30 at 30 a second ({sc.frame_start}-{sc.frame_end})')
    check(bpy.context.view_layer.objects.active == arm and arm.select_get(), 'the Skeleton is selected, so the Action Editor shows its action')
    check(not any(o.type in ('CAMERA', 'LIGHT') or o.name == 'Cube' for o in bpy.data.objects), 'no start-up cube, light or camera')
    layout = bpy.data.screens['Layout']
    sheets = [a.spaces.active.ui_mode for a in layout.areas if a.type == 'DOPESHEET_EDITOR']
    check(sheets == ['ACTION'], f'the Layout\'s bottom timeline is the Action Editor ({sheets})')
    clips = [a.name for a in bpy.data.actions if a.name not in ('A-pose', 'T-pose')]
    check(len(clips) >= 1 and 'T-pose' in bpy.data.actions, f'the T-pose and the game\'s clips are there to pick ({len(clips)} clips)')

print('all ok' if not FAIL else f'{len(FAIL)} failed')
sys.exit(1 if FAIL else 0)

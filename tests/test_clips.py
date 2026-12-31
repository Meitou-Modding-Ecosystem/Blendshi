# Checks the clip reader against a clips file written by another tool (Chocolate Robotics Expansion's `ArmourImport clips`, the same six clips
# at 30 frames a second): every bone in the bind pose and at every frame stands in the same place, turned the same way.
#   blender -b --factory-startup --python tests/test_clips.py -- <clips.json> [<Kenshi folder>]
import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from blendshi import clips, game
from mathutils import Quaternion, Vector

a = sys.argv[sys.argv.index('--') + 1:]
want = json.load(open(a[0]))
kenshi = game.find(a[1] if len(a) > 1 else '')
got = clips.read(game.path(kenshi, game.MALE_SKELETON))


def apart(x, y):
    qx, qy = Quaternion((x[6], x[3], x[4], x[5])), Quaternion((y[6], y[3], y[4], y[5]))
    turn = qx.rotation_difference(qy).angle
    return (Vector(x[:3]) - Vector(y[:3])).length, min(turn, 6.283185307179586 - turn)   # q and -q are one turn


worst = [0.0, 0.0]; frames = 0
for pose_got, pose_want in [(got['bind'], want['bind'])] + [(g, w) for c in want['clips'] for g, w in zip(got['clips'][c]['frames'], want['clips'][c]['frames'])]:
    frames += 1
    assert set(pose_got) == set(pose_want)
    for bone in pose_want:
        d, t = apart(pose_got[bone], pose_want[bone]); worst = [max(worst[0], d), max(worst[1], t)]
counts = all(len(got['clips'][c]['frames']) == len(want['clips'][c]['frames']) for c in want['clips'])
ok = counts and worst[0] < 1e-3 and worst[1] < 1e-3
print(('ok   ' if ok else 'FAIL ') + f'clips: {frames} poses, frame counts {"match" if counts else "differ"}, worst {worst[0]:.6f} units apart, '
      f'{worst[1]:.6f} rad turned')
sys.exit(0 if ok else 1)

# Converts exported pieces with Blendshi and compares the result with the same pieces converted by another tool (Chocolate Robotics
# Expansion's ArmourImport): the same vertices and triangles, each vertex in the same place with the same bones, and textures alike.
#   blender -b --factory-startup --python tests/test_convert.py -- <reference folder> <name> <size> <piece.json> <model.glb> [...]
import bpy, sys, os, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from blendshi import convert, dds, game
from blendshi.motionlab.ogre import mesh_read

a = sys.argv[sys.argv.index('--') + 1:]
ref, name, size = a[0], a[1], int(a[2])
out = tempfile.mkdtemp(prefix='blendshi-convert-')
convert.convert(name, out, size, list(zip(a[3::2], a[4::2])), game.find())
FAIL = []


def check(ok, what):
    print(('ok   ' if ok else 'FAIL ') + what)
    if not ok: FAIL.append(what)


def mesh(path):
    m = mesh_read.read(path); s = m['subs'][0]; g = s['geometry']
    pos = np.array([mesh_read.element(g, i, g['elements'][0])[:3] for i in range(g['count'])])
    uv = np.array([mesh_read.element(g, i, g['elements'][2])[:2] for i in range(g['count'])])
    bones = {}
    for v, b, w in s['bones']: bones.setdefault(v, {})[b] = w
    return pos, uv, np.array(s['indices']).reshape(-1, 3), bones, m['skeleton']


for sex in ('male', 'female'):
    f = f'{name}_{sex}.mesh'
    P, UV, T, B, S = mesh(os.path.join(out, f)); RP, RUV, RT, RB, RS = mesh(os.path.join(ref, f))
    check(len(P) == len(RP) and len(T) == len(RT) and S == RS, f'{f}: {len(P)} vertices and {len(T)} triangles (reference {len(RP)}, {len(RT)}), skeleton {S}')
    if len(P) == len(RP):
        d = np.linalg.norm(P - RP, axis=1)
        check(d.max() < 0.01, f'{f}: every vertex where the reference has it (worst {d.max():.4f} units, mean {d.mean():.5f})')
        check(np.abs(UV - RUV).max() < 1e-4 and (T == RT).all(), f'{f}: same UVs and triangles')
        bw = max(abs(B[v].get(b, 0) - RB[v].get(b, 0)) for v in RB for b in set(B[v]) | set(RB[v]))
        check(bw < 1e-4, f'{f}: same bones and weights (worst {bw:.6f})')
for k in ('d', 'n'):
    f = f'{name}_{k}.dds'
    x, y = dds.decode(os.path.join(out, f)).astype(int), dds.decode(os.path.join(ref, f)).astype(int)
    head = open(os.path.join(out, f), 'rb').read(128) == open(os.path.join(ref, f), 'rb').read(128)
    check(head, f'{f}: the same DDS header (format, size, mip levels)')
    same = x.shape == y.shape
    err = np.abs(x - y).mean((0, 1)) if same else None
    check(same and err.max() < 6, f'{f}: {x.shape[1]}x{x.shape[0]} (reference {y.shape[1]}x{y.shape[0]}), mean difference per channel {np.round(err, 2) if same else "-"}')
sys.exit(1 if FAIL else 0)

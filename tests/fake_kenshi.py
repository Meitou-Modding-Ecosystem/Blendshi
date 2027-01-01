# A made-up Kenshi install for the tests that need no game: a man of boxes on a skeleton with the game's 30 bone names (made-up places, a few
# bones turned so the tests see turns carried through), a smaller woman on her own skeleton, the rig's nine clips, and the files a look names:
# a worn item (and the woman's), a weapon, hair, their textures and a part map. Nothing in it is the game's.
import math, os, struct, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from blendshi import dds, ogre_mesh

BONES = (   # name, parent, world position (game units, y up, the man facing +z, his left +x)
    ('Bip01', None, (0, 10, 0)), ('Bip01 Pelvis', 'Bip01', (0, 10, 0)),
    ('Bip01 L Thigh', 'Bip01 Pelvis', (1, 9.5, 0)), ('Bip01 L Calf', 'Bip01 L Thigh', (1, 5, 0)), ('Bip01 L Foot', 'Bip01 L Calf', (1, 0.8, 0)),
    ('Bip01 L Toe0', 'Bip01 L Foot', (1, 0.2, 1.5)), ('Bip01 L Toe0Nub', 'Bip01 L Toe0', (1, 0.2, 2.2)),
    ('Bip01 R Thigh', 'Bip01 Pelvis', (-1, 9.5, 0)), ('Bip01 R Calf', 'Bip01 R Thigh', (-1, 5, 0)), ('Bip01 R Foot', 'Bip01 R Calf', (-1, 0.8, 0)),
    ('Bip01 R Toe0', 'Bip01 R Foot', (-1, 0.2, 1.5)), ('Bip01 R Toe0Nub', 'Bip01 R Toe0', (-1, 0.2, 2.2)),
    ('Bip01 Spine', 'Bip01 Pelvis', (0, 10.5, 0)), ('Bip01 Spine1', 'Bip01 Spine', (0, 12, 0)), ('Bip01 Spine2', 'Bip01 Spine1', (0, 13.5, 0)),
    ('Bip01 L Clavicle', 'Bip01 Spine2', (0.3, 15, 0)), ('Bip01 L UpperArm', 'Bip01 L Clavicle', (1.8, 15, 0)),
    ('Bip01 L Forearm', 'Bip01 L UpperArm', (1.9, 12, 0)), ('Bip01 L Hand', 'Bip01 L Forearm', (2, 9.2, 0)), ('Bip01 Prop1', 'Bip01 L Hand', (2, 8.4, 0.3)),
    ('Bip01 Neck', 'Bip01 Spine2', (0, 15.5, 0)), ('Bip01 Head', 'Bip01 Neck', (0, 16.5, 0)), ('Bip01 HeadNub', 'Bip01 Head', (0, 18.5, 0)),
    ('Bip01 Jaw', 'Bip01 Head', (0, 16.3, 0.5)), ('Bip01 JawNub', 'Bip01 Jaw', (0, 15.9, 1.3)),
    ('Bip01 R Clavicle', 'Bip01 Spine2', (-0.3, 15, 0)), ('Bip01 R UpperArm', 'Bip01 R Clavicle', (-1.8, 15, 0)),
    ('Bip01 R Forearm', 'Bip01 R UpperArm', (-1.9, 12, 0)), ('Bip01 R Hand', 'Bip01 R Forearm', (-2, 9.2, 0)), ('Bip01 Prop2', 'Bip01 R Hand', (-2, 8.4, 0.3)))
NAMES = [b[0] for b in BONES]
WOMAN_BONES = (('L Boob', 'Bip01 Spine2', (0.6, 13.6, 0.6)), ('R Boob', 'Bip01 Spine2', (-0.6, 13.6, 0.6))) + tuple(
    (n, parent, (p[0] * 0.9, p[1] * 0.93, p[2] * 0.9)) for n, parent, p in BONES if 'Jaw' not in n)
"""The woman's skeleton: smaller, no jaw, two bones of her own, and every bone at another handle than the man's (as the game's)."""
WOMAN_NAMES = [b[0] for b in WOMAN_BONES]
CLIPS = ('jog lower', 'jog upper', 'run lower', 'run upper', 'walk lower', 'walk upper', 'crouch walk', 'sitting chair', 'idle_stand_normal')


def quat(axis, degrees):
    """x y z w, as Ogre stores them."""
    a = np.asarray(axis, float); a = a / np.linalg.norm(a); h = math.radians(degrees) / 2
    return (*(a * math.sin(h)), math.cos(h))


def qmul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz)


def qinv(q): return (-q[0], -q[1], -q[2], q[3])


def qrot(q, v):
    x, y, z, _ = qmul(qmul(q, (*v, 0)), qinv(q)); return np.array((x, y, z))


WORLD_TURNS = {'Bip01 R Hand': quat((1, 0, 0), 30), 'Bip01 Prop2': qmul(quat((1, 0, 0), 30), quat((0, 1, 0), 90)), 'Bip01 Spine2': quat((0, 0, 1), 10)}
"""Bones not lined up with the world, so a place on them is not a plain shift."""


def world_turn(name): return WORLD_TURNS.get(name, (0.0, 0.0, 0.0, 1.0))


#region Writing a .skeleton

def _string(s): return (s + '\n').encode('latin-1')


def _chunk(cid, body): return struct.pack('<HI', cid, 6 + len(body)) + body


def locals_(bones=BONES):
    """Each bone's place and turn from its parent, as the file stores them."""
    at = {n: np.array(p, float) for n, _, p in bones}
    out = []
    for h, (n, parent, _) in enumerate(bones):
        if parent is None: out.append((n, h, tuple(at[n]), world_turn(n))); continue
        pq = world_turn(parent)
        out.append((n, h, tuple(qrot(qinv(pq), at[n] - at[parent])), qmul(qinv(pq), world_turn(n))))
    return out


def clip_tracks(names=NAMES):
    """Each clip's keys: its upper half swings the right arm forward and bends the spine; its lower half lifts the left thigh."""
    upper = {names.index('Bip01 R UpperArm'): [(0, quat((1, 0, 0), 0)), (0.5, quat((1, 0, 0), -50)), (1, quat((1, 0, 0), 0))],
             names.index('Bip01 Spine1'): [(0, quat((1, 0, 0), 0)), (0.5, quat((1, 0, 0), 20)), (1, quat((1, 0, 0), 0))]}
    lower = {names.index('Bip01 L Thigh'): [(0, quat((1, 0, 0), 0)), (0.5, quat((1, 0, 0), -30)), (1, quat((1, 0, 0), 0))]}
    return {c: lower if 'lower' in c else upper if 'upper' in c else {**upper, **lower} for c in CLIPS}


def write_skeleton(path, bones=BONES, clips=None, own_bones=True):
    """A .skeleton of the bones and their clips (`clips`: {name: {handle: [(time, quaternion)]}}, the rig's nine by default). Without
    `own_bones`, a file of clips alone, as mods ship: its tracks name the bones by handle."""
    names = [b[0] for b in bones]
    body = b''
    if own_bones:
        for n, h, pos, q in locals_(bones): body += _chunk(0x2000, _string(n) + struct.pack('<H3f4f', h, *pos, *q))
        for h, (n, parent, _) in enumerate(bones):
            if parent: body += _chunk(0x3000, struct.pack('<HH', h, names.index(parent)))
    for name, tracks in (clips or clip_tracks(names)).items():
        anim = b''
        for h, keys in tracks.items():
            anim += _chunk(0x4100, struct.pack('<H', h) + b''.join(_chunk(0x4110, struct.pack('<f4f3f', t, *q, 0, 0, 0)) for t, q in keys))
        body += _chunk(0x4000, _string(name) + struct.pack('<f', 1.0) + anim)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f: f.write(struct.pack('<H', 0x1000) + _string('[Serializer_v1.80]') + body)

#endregion


#region Meshes

def box(lo, hi, bone_weights, u):
    """A box's 8 corners (positions, normals out from its middle, all at UV (u, 0.5)), its 12 triangles, each corner's weights."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    P = np.array([[(lo, hi)[i >> k & 1][k] for k in range(3)] for i in range(8)], float)
    mid = (lo + hi) / 2; N = (P - mid) / np.linalg.norm(P - mid, axis=1, keepdims=True)
    T = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]
    return P, N, np.tile([u, 0.5], (8, 1)), T, [bone_weights] * 8


def write_mesh(path, boxes, skeleton='male_skeleton.skeleton', names=NAMES):
    """Boxes as one mesh: [(lo, hi, [(bone name, weight)], u)], skinned when any box has weights."""
    P, N, UV, I, W = [], [], [], [], []
    for lo, hi, ws, u in boxes:
        p, n, uv, t, w = box(lo, hi, [(names.index(b), x) for b, x in ws], u)
        I += [len(np.concatenate(P)) + i if P else i for tri in t for i in tri]; P.append(p); N.append(n); UV.append(uv); W += w
    os.makedirs(os.path.dirname(path), exist_ok=True)
    skinned = any(ws for _, _, ws, _ in boxes)
    ogre_mesh.write(path, np.concatenate(P), np.concatenate(N), np.concatenate(UV), I, skeleton if skinned else None, W if skinned else None)


def body_boxes(bones=BONES):
    """A box round each bone from its head to its first child's (a small cube on an end bone), weighted fully to it, each at its own u."""
    at = {n: np.array(p, float) for n, _, p in bones}
    child = {}
    for n, parent, _ in bones:
        if 'Boob' not in n: child.setdefault(parent, n)
    out = []
    for i, (n, _, _) in enumerate(bones):
        a, b = at[n], at.get(child.get(n), at[n] + 0.4)
        lo, hi = np.minimum(a, b) - 0.35, np.maximum(a, b) + 0.35
        out.append((lo, hi, [(n, 1.0)], (i + 0.5) / len(bones)))
    return out

#endregion


def write_install(root):
    """The made-up install under the folder; returns the paths a look names."""
    meshes = os.path.join(root, 'data', 'character', 'meshes')
    write_skeleton(os.path.join(meshes, 'male_skeleton', 'male_skeleton.skeleton'))
    write_mesh(os.path.join(meshes, 'human', 'human_male.mesh'), body_boxes())
    write_skeleton(os.path.join(meshes, 'female_skeleton', 'female_skeleton.skeleton'), WOMAN_BONES)
    write_mesh(os.path.join(meshes, 'human', 'human_female.mesh'), body_boxes(WOMAN_BONES), 'female_skeleton.skeleton', WOMAN_NAMES)
    items = os.path.join(root, 'data', 'items')
    cuirass = os.path.join(items, 'test_cuirass.mesh')
    write_mesh(cuirass, [((-1.2, 11.2, -0.8), (1.2, 14.4, 0.8), [('Bip01 Spine1', 0.5), ('Bip01 Spine2', 0.5)], 0.25)])
    woman_cuirass = os.path.join(items, 'test_cuirass_female.mesh')
    write_mesh(woman_cuirass, [((-1.1, 10.4, -0.7), (1.1, 13.4, 0.7), [('Bip01 Spine1', 0.5), ('Bip01 Spine2', 0.5)], 0.25)],
               'female_skeleton.skeleton', WOMAN_NAMES)
    blade = os.path.join(items, 'test_blade.mesh')
    write_mesh(blade, [((-0.1, -0.2, -0.05), (0.1, 7.0, 0.05), [], 0.75)])
    hair = os.path.join(root, 'data', 'character', 'hair', 'test_hair.mesh')
    write_mesh(hair, [((-0.6, 17.6, -0.6), (0.6, 18.8, 0.6), [('Bip01 Head', 1.0)], 0.5)])
    colour = np.zeros((8, 8, 4), np.uint8); colour[..., 0] = 200; colour[..., 1] = 40; colour[..., 2] = 20; colour[..., 3] = 255
    normal = np.zeros((8, 8, 4), np.uint8); normal[..., :3] = (128, 128, 255); normal[..., 3] = 255
    diffuse_dds, normal_dds = os.path.join(items, 'test_d.dds'), os.path.join(items, 'test_n.dds')
    dds.write(colour, diffuse_dds, True); dds.write(normal, normal_dds, False)
    return {'skeleton': os.path.join(meshes, 'male_skeleton', 'male_skeleton.skeleton'), 'cuirass': cuirass, 'blade': blade, 'hair': hair,
            'diffuse': diffuse_dds, 'normal': normal_dds,
            'woman_skeleton': os.path.join(meshes, 'female_skeleton', 'female_skeleton.skeleton'), 'woman_cuirass': woman_cuirass}

# Turns exported pieces (Export pieces' <piece>.json and <piece>.glb) into a worn item's files for the game: <name>_male.mesh and
# <name>_female.mesh skinned to the game's skeletons, <name>_d.dds and <name>_n.dds. The pieces share one texture: each model's textures side by
# side, pieces exported from one model sharing its place. For the woman each vertex moves with its bones from the man's bind pose to hers, and
# the torso moves out as far as needed for her skin not to show through.
import json, os, struct
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from . import dds, game, glb, ogre_mesh, textures
from .motionlab.ogre import skeleton_read
from .motionlab.ogre.load import load_mesh

LEAST = 0.25
"""The least room between the torso and the skin, in game units: what a heavier build's body takes (its poses reach 0.18)."""


class Skeleton:
    """A skeleton file's bones: names by handle and each bone's world transform in the bind pose."""
    def __init__(self, path):
        self.file = os.path.basename(path)
        _, bones, parents, _ = skeleton_read.read(path)
        self.names = {h: b[0] for h, b in bones.items()}
        self.handles = {b[0]: h for h, b in bones.items()}
        self.world = {}
        def of(h):
            if h in self.world: return self.world[h]
            name, pos, q, sc = bones[h]
            local = Matrix.Translation(pos) @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4() @ Matrix.Diagonal((*sc, 1))
            self.world[h] = of(parents[h]) @ local if h in parents else local
            return self.world[h]
        for h in bones: of(h)


class Body:
    """A game body's triangles in its bind pose, to find how far its skin lies from a point."""
    def __init__(self, path):
        m = load_mesh(path, units_per_metre=1.0)
        self.tris = m.verts[m.tris]                                   # (n, 3, 3)
        self.low, self.high = self.tris[..., 1].min(1), self.tris[..., 1].max(1)

    def skin(self, start, towards, most):
        """How far the skin is from `start`, inside the body, along the level direction `towards` (length 1); None within `most`."""
        near = (self.low <= start[1]) & (self.high >= start[1])
        t = self.tris[near]
        if not len(t): return None
        one, two = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        across = np.cross(towards, two); size = (one * across).sum(1)
        ok = np.abs(size) >= 1e-9; size = np.where(ok, size, 1)
        s = start - t[:, 0]
        u = (s * across).sum(1) / size; turned = np.cross(s, one)
        v = (turned @ towards) / size; far = (two * turned).sum(1) / size
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (far > 0) & (far < most)
        return float(far[hit].min()) if hit.any() else None


def _off(body, p):
    axis = np.array([0.0, p[1], -0.4])
    across = np.array([p[0], 0.0, p[2] - axis[2]]); out = np.linalg.norm(across)
    if out < 1e-3: return None, None
    across /= out
    skin = body.skin(axis, across, 6)
    return (None, None) if skin is None else (out - skin, across)


def clearance(on_man, at, bodies, sex, bones):
    """How far a torso vertex must move out for skin not to show through: as far off the wearer's skin as it is off the man's (the fit made in
    Blender), and at least LEAST, across the body from the spine, by as much as the vertex follows the torso."""
    torso = sum(w for b, w in bones if not any(k in b for k in ('Arm', 'Forearm', 'Hand', 'Thigh', 'Head')))
    if torso <= 0 or on_man[1] < 9 or on_man[1] > 16: return np.zeros(3)
    man, _ = _off(bodies['male'], on_man)
    now, way = _off(bodies[sex], at)
    if man is None or now is None or man < -0.5: return np.zeros(3)          # inside the body: a strap or a lining, left be
    want = max(man, LEAST)
    return np.zeros(3) if now >= want else way * ((want - now) * torso)


class Wearers:
    """The man and the woman as the game has them (skeletons and bodies), to place a vertex of a piece made on the man on either."""
    def __init__(self, kenshi):
        self.male = Skeleton(game.path(kenshi, game.MALE_SKELETON)); self.female = Skeleton(game.path(kenshi, game.FEMALE_SKELETON))
        meshes = os.path.join(kenshi, 'data', 'character', 'meshes', 'human')
        self.bodies = {s: Body(os.path.join(meshes, f'human_{s}.mesh')) for s in ('male', 'female')}
        self.undo = {h: m.inverted() for h, m in self.male.world.items()}
        self.skeletons = {'male': self.male, 'female': self.female}

    def place(self, p, n, bones, spans, sex):
        """A vertex at `p` with normal `n` (game units, the man's bind pose) and weights `bones` [(bone, weight)] on the wearer: for the woman
        it moves with its bones' blend of her bind pose over his; then the torso moves out by clearance(). Returns (position, normal)."""
        p, n = Vector(p), Vector(n)
        if sex == 'male': at, normal = p, n.normalized()
        else:
            move = Matrix(((0,) * 4,) * 4)
            for b, w in bones:
                move = move + (self.female.world[self.female.handles[b]] @ self.undo[self.male.handles[b]]) * w
            at = move @ p; normal = (move.to_3x3() @ n).normalized()
        clear = clearance(np.array(p), np.array(at), self.bodies, sex, bones)
        if spans: clear[0] = 0                     # a piece hanging in front of both legs moves out only forward
        return np.array(at) + clear, normal


def glass(rgb, kind):
    """Where the colour map is green glass, as a boolean mask: patches of 60 pixels or more (smaller specks are paint and rust). `lenses`: a
    deep green; `vials`: a bright yellow-green."""
    r, g, b = (rgb[..., k].astype(int) for k in range(3))
    mask = (g > r + 8) & (g > b + 40) & (g > 100) if kind == 'vials' else (g > r + 12) & (g > b + 4)
    keep = np.zeros_like(mask); seen = np.zeros_like(mask); h, w = mask.shape
    for y0, x0 in zip(*np.nonzero(mask)):
        if seen[y0, x0]: continue
        stack, patch = [(y0, x0)], []; seen[y0, x0] = True
        while stack:
            y, x = stack.pop(); patch.append((y, x))
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not seen[yy, xx]: seen[yy, xx] = True; stack.append((yy, xx))
        if len(patch) >= 60:
            ys, xs = zip(*patch); keep[list(ys), list(xs)] = True
    return keep


def convert(name, folder, size, pieces, kenshi, log=print, glow=None, glow_alpha=170):
    """Writes the item's meshes and textures into the folder. `pieces`: (piece .json, model .glb) pairs. `glow` ('lenses' or 'vials') makes
    the colour map's green glass glow: the normal map is then BC3 with alpha `glow_alpha` there (lower glows more, 128 to 254) and 255
    elsewhere, which glows on a material of type 4 (EMISSIVE). Returns the `hide body` lists the pieces carry, by piece."""
    os.makedirs(folder, exist_ok=True)
    fits, models, looks, hides = [], [], [], {}
    for fit_path, model in pieces:
        model = os.path.abspath(model)
        if model not in models: models.append(model); looks.append(glb.look(model))
        fit = json.load(open(fit_path))
        fits.append((fit['tris'], models.index(model), bool(fit.get('spans legs'))))
        if fit.get('hide body'): hides[os.path.basename(fit_path)] = fit['hide body']
    wear = Wearers(kenshi)
    for sex in ('male', 'female'):
        skeleton = wear.skeletons[sex]
        known, P, N, UV, W, I = {}, [], [], [], [], []
        for tris, slot, spans in fits:
            for tri in tris:
                for c in tri:
                    bones = [(b, float(w)) for b, w in c['w']]
                    at, normal = wear.place(c['p'], c['n'], bones, spans, sex)
                    uv = ((slot + c['uv'][0]) / len(looks), c['uv'][1])
                    vertex = np.array([*at, *normal, *uv], np.float32)
                    key = vertex.tobytes()
                    if key not in known:
                        known[key] = len(P); P.append(vertex[:3]); N.append(vertex[3:6]); UV.append(vertex[6:])
                        W.append([(skeleton.handles[b], w) for b, w in bones])
                    I.append(known[key])
        file = f'{name}_{sex}.mesh'
        lo, hi = ogre_mesh.write(os.path.join(folder, file), P, N, UV, I, skeleton.file, W)
        log(f'{file}: {len(P)} vertices, {len(I) // 3} triangles, {tuple(round(float(x), 2) for x in lo)} to {tuple(round(float(x), 2) for x in hi)}')
    baked = [textures.bake(l, size) for l in looks]
    dds.write(textures.atlas([textures.metal_alpha(d, m) for d, _, m in baked]), os.path.join(folder, f'{name}_d.dds'), True)
    normal = textures.atlas([n for _, n, _ in baked])
    if glow:
        if not 128 <= glow_alpha < 255: raise ValueError('glow alpha: 128 to 254 (below 128 older engines cut the glass out as holes)')
        lit = glass(textures.resized(textures.atlas([d for d, _, _ in baked]), normal.shape[1], normal.shape[0]), glow)
        if not lit.any(): raise ValueError('no green glass in the colour map to glow')
        normal = normal.copy(); normal[..., 3] = np.where(lit, glow_alpha, 255)
        log(f'{int(lit.sum())} glowing texels at alpha {glow_alpha}: give the item\'s material type 4 (EMISSIVE)')
    dds.write(normal, os.path.join(folder, f'{name}_n.dds'), bool(glow))
    log(f'{name}_d.dds, {name}_n.dds')
    for piece, h in hides.items(): log(f'{piece}: hide body "{h}"')
    return hides

# The game's animations as every bone's place frame by frame, for the rig to play on the man: read from a .skeleton with Motion Lab's reader.
# Each bone's world transform is in the game's units and axes: position, then a quaternion x y z w. A clip named `lower+upper` takes the trunk
# and arms from the second, as the game plays a movement.
from mathutils import Quaternion, Vector
from .motionlab.ogre import skeleton_read

UPPER_BONES = ('Spine', 'Clavicle', 'Arm', 'Hand', 'Finger', 'Neck', 'Head', 'Prop', 'Jaw')
"""The bones a clip's upper half moves (`jog upper` and the like); the lower half moves the rest."""

RIG_CLIPS = ('jog lower+jog upper', 'run lower+run upper', 'walk lower+walk upper', 'crouch walk', 'sitting chair', 'idle_stand_normal')
"""The clips the rig gets: the ones Ease where the clips stretch and Keep out of the body play."""


def _q(x_y_z_w):
    x, y, z, w = x_y_z_w
    return Quaternion((w, x, y, z))


def _sample(keys, time):
    """A track at the time: the key frames either side blended (turn by slerp, move linearly). Each key is (time, quaternion, move, scale)."""
    if time <= keys[0][0]: return _q(keys[0][1]), Vector(keys[0][2])
    for a, b in zip(keys, keys[1:]):
        if time > b[0]: continue
        u = (time - a[0]) / max(1e-6, b[0] - a[0])
        return _q(a[1]).slerp(_q(b[1]), u), Vector(a[2]).lerp(Vector(b[2]), u)
    return _q(keys[-1][1]), Vector(keys[-1][2])


def names(skeleton_path):
    """(bone names, clip names) of a .skeleton."""
    _, bones, _, anims = skeleton_read.read(skeleton_path)
    return [b[0] for b in bones.values()], [a[0] for a in anims]


def read(skeleton_path, specs=RIG_CLIPS, fps=30.0, bones_from=None):
    """{ bind, clips }: each bone's world transform in the bind pose and at each frame of each clip (a step of 1 / fps seconds). A file of
    clips alone (no bones: its tracks name bones by handle) takes its bones from `bones_from`, the game skeleton it was made for."""
    _, bones, parents, anims = skeleton_read.read(skeleton_path)
    if not bones and bones_from: _, bones, parents, _ = skeleton_read.read(bones_from)
    by_name = {a[0]: a for a in anims}

    def pose(local):
        world, out = {}, {}
        def of(h):
            if h in world: return world[h]
            turn, at = local(bones[h][0], h)
            if h in parents:
                pq, pp = of(parents[h]); turn, at = pq @ turn, pp + pq @ at
            world[h] = (turn, at); out[bones[h][0]] = [at.x, at.y, at.z, turn.x, turn.y, turn.z, turn.w]
            return world[h]
        for h in bones: of(h)
        return out

    def rest(h): return _q(bones[h][2]), Vector(bones[h][1])
    clips = {}
    for spec in specs:
        halves = []
        for n in spec.split('+'):
            if n not in by_name: raise ValueError(f"no clip '{n}' in {skeleton_path}")
            halves.append(by_name[n])
        count = max(1, round(max(h[1] for h in halves) * fps))
        frames = []
        for f in range(count):
            time = f / fps
            def local(name, h):
                clip = halves[1] if len(halves) > 1 and any(u in name for u in UPPER_BONES) else halves[0]
                keys = clip[2].get(h)
                if not keys: return rest(h)
                turn, shift = _sample(keys, time % clip[1])
                q, at = rest(h)
                return (q @ turn).normalized(), at + shift
            frames.append(pose(local))
        clips[spec] = {'fps': fps, 'frames': frames}
    return {'bind': pose(lambda _, h: rest(h)), 'clips': clips}

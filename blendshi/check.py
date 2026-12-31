# Check the armour: plays the Skeleton's action and lists the frames where an armour piece sinks into the body or stretches past Ease's
# limit, or a weapon in hand passes through the body, then selects the vertices at fault. It checks what is shown: the bound pieces and the
# items Import from Kenshi brought in. Armour is measured against the skin the game shows (the Body with Hide body's masks on, or the
# race's own body when the look brought it), each piece against where it stands in the game's bind pose, so a lining already under the
# skin there is no fault; a weapon against the skin but the hands', which hold it. Nothing is changed but the vertices' selection.
import bpy, numpy
from mathutils.bvhtree import BVHTree
from . import bind, look

TEXT = 'Kenshi check'
"""The text block the full list goes into (Scripting workspace, or any Text Editor)."""
REACH = 0.05
"""How far from the skin a vertex is measured: further off it is outside, and one further in has neighbours nearer the skin that are."""
HELD = ('Hand', 'Finger', 'Prop')
"""Bones a weapon is held on (`Bip01 Prop2` in the game), and whose skin it may pass through: the hand round its grip."""
KINDS = ('sinks', 'stretches', 'through')


#region What is checked

def rigged(ob, arm): return any(m.type == 'ARMATURE' and m.object == arm for m in ob.modifiers)


def held(ob, arm): return ob.parent == arm and ob.parent_type == 'BONE' and any(k in ob.parent_bone for k in HELD)


def gather(arm):
    """The shown armour (meshes skinned to the rig: bound pieces and the look's worn items), the shown weapons in hand, and the skin."""
    body = bpy.data.objects.get('Body')
    armour, weapons, own = [], [], []
    for o in bpy.data.objects:
        if o.type != 'MESH' or o == body or not o.visible_get(): continue
        if o.get(look.LOOK_KIND) == 'body':
            if (o.get(look.LOOK_SLOT) or '').lower() not in look.HAIR_SLOTS: own.append(o)
        elif held(o, arm): weapons.append(o)
        elif rigged(o, arm) and not (o.parent == arm and o.parent_type == 'BONE'): armour.append(o)
    skin = [body] if body and body.visible_get() else own
    return armour, weapons, skin

#endregion


#region The skin

class Skin:
    """The skin the game shows, as one surface: which of its faces are hidden (Hide body's masks) and which are the hands'."""

    def __init__(self, objs, arm):
        self.objs = objs; self.faces = []; hidden, hands, bones = [], [], []
        self.masks = [m.name for o in objs for m in o.modifiers if m.type == 'MASK' and m.show_viewport]
        base = 0
        for o in objs:
            shown = shown_vertices(o)
            bone = heaviest(o, arm)
            for p in o.data.polygons:
                vs = list(p.vertices)
                self.faces.append([base + v for v in vs])
                hidden.append(not all(shown[v] for v in vs))
                hands.append(any(bone[v] and any(k in bone[v] for k in HELD) for v in vs))
                bones.append(bone[vs[0]])
            base += len(o.data.vertices)
        self.hidden, self.hands, self.bones = numpy.array(hidden, bool), numpy.array(hands, bool), bones

    def tree(self, context):
        """The skin as the pose shows it (masks off, so no vertex goes missing)."""
        pos = []
        for o in self.objs:
            at = posed(o, context)
            if at is None: raise ValueError(f'{o.name}: a modifier changes its vertex count, so it can\'t be measured against')
            pos += at
        return BVHTree.FromPolygons(pos, self.faces)


def shown_vertices(ob):
    """Whether the game shows each vertex: none of the object's switched-on Mask modifiers takes it away."""
    n = len(ob.data.vertices); shown = numpy.ones(n, bool)
    for m in ob.modifiers:
        if m.type != 'MASK' or not m.show_viewport or m.mode != 'VERTEX_GROUP' or m.vertex_group not in ob.vertex_groups: continue
        g = ob.vertex_groups[m.vertex_group].index
        inside = numpy.zeros(n, bool)
        for v in ob.data.vertices:
            if any(x.group == g and x.weight > m.threshold for x in v.groups): inside[v.index] = True
        shown &= ~inside if m.invert_vertex_group else inside
    return shown


def heaviest(ob, arm):
    """Each vertex's heaviest bone, or None."""
    names = {g.index: g.name for g in ob.vertex_groups if g.name in arm.data.bones}
    return [max(((x.weight, names[x.group]) for x in v.groups if x.group in names), default=(0, None))[1] for v in ob.data.vertices]


def masks_off(objs):
    """Switches the objects' Mask modifiers off; returns how to put them back."""
    was = [(m, m.show_viewport) for o in objs for m in o.modifiers if m.type == 'MASK']
    for m, _ in was: m.show_viewport = False
    return was

#endregion


#region Measures

def posed(ob, context):
    """Every vertex where the pose shows it, in world space, or None where a modifier changes the vertex count."""
    ev = ob.evaluated_get(context.evaluated_depsgraph_get()); me = ev.to_mesh()
    out = [ev.matrix_world @ v.co for v in me.vertices] if len(me.vertices) == len(ob.data.vertices) else None
    ev.to_mesh_clear()
    return out


def depths(points, tree, skin):
    """How far under the shown skin each point lies (below 0: outside, or nearest to skin the game hides or too far off to tell)."""
    out = numpy.full(len(points), -1.0)
    for i, p in enumerate(points):
        at, normal, f, _ = tree.find_nearest(p, REACH)
        if at is None or skin.hidden[f]: continue
        out[i] = -(p - at).dot(normal)
    return out


def edges(ob, rest):
    """The piece's edges and their lengths in the bind pose, leaving out those of no length (stacked vertices)."""
    E = numpy.array([e.vertices[:] for e in ob.data.edges], int).reshape(-1, 2)
    A = numpy.array(rest); L0 = numpy.linalg.norm(A[E[:, 0]] - A[E[:, 1]], axis=1) if len(E) else numpy.zeros(0)
    keep = L0 > 1e-5
    return E[keep], L0[keep]


def stretch(points, E, L0, n):
    """Each vertex's worst stretch against the bind pose: the most any of its edges grows or shrinks (2 = to double or half)."""
    worst = numpy.ones(n)
    if not len(E): return worst
    P = numpy.array(points); r = numpy.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1) / L0
    r = numpy.maximum(r, 1 / numpy.maximum(r, 1e-6))
    numpy.maximum.at(worst, E[:, 0], r); numpy.maximum.at(worst, E[:, 1], r)
    return worst


def through(ob, points, tree, skin):
    """Where the weapon's faces cross the shown skin but the hands': the weapon's vertices there and the bones whose skin it crosses."""
    mine = [list(p.vertices) for p in ob.data.polygons]
    if not mine: return set(), set()
    pairs = BVHTree.FromPolygons(points, mine).overlap(tree)
    verts, bones = set(), set()
    for a, b in pairs:
        if skin.hidden[b] or skin.hands[b]: continue
        verts.update(mine[a]); bones.add(skin.bones[b])
    return verts, bones

#endregion


#region The check

class Findings(dict):
    """(piece name, kind) -> {frame: (worst, vertex indices, bones crossed)}; kind is sinks, stretches or through. `checked`: the names
    of the pieces and weapons checked; `masks`: the skin's masks that were on (what they hide was left out)."""
    checked, masks = (), ()

    def frames(self, name, kind): return sorted(self.get((name, kind), {}))


def check(context, limit=None, step=1):
    """Plays the Skeleton's action frame by frame and measures every shown piece and weapon. Returns (findings, action, frame range)."""
    arm = bind.skeleton()
    if not arm: raise ValueError('Build the rig first')
    act = arm.animation_data.action if arm.animation_data else None
    if not act: raise ValueError('Give the Skeleton an action to check (the Action Editor)')
    armour, weapons, skins = gather(arm)
    if not armour and not weapons: raise ValueError('Nothing to check: bind a piece or Import from Kenshi, and show it')
    if not skins: raise ValueError('No body to measure against: show the Body')
    limit = limit or context.scene.kenshi_ease
    first, last = (int(round(x)) for x in act.frame_range)
    sc = context.scene; keep = (sc.frame_current, arm.data.pose_position)
    skin = Skin(skins, arm); found = Findings()
    found.checked = [o.name for o in armour + weapons]; found.masks = skin.masks if skin.hidden.any() else []
    was = masks_off(skins)
    try:
        arm.data.pose_position = 'REST'; context.view_layer.update()
        tree = skin.tree(context); base = {}
        for ob in armour:
            rest = posed(ob, context)
            if rest is None: continue
            base[ob] = depths(rest, tree, skin), *edges(ob, rest)
        arm.data.pose_position = 'POSE'
        for f in range(first, last + 1, max(1, step)):
            sc.frame_set(f)
            measure_frame(f, context, skin, base, weapons, limit, found)
    finally:
        arm.data.pose_position = keep[1]
        for m, on in was: m.show_viewport = on
        sc.frame_set(keep[0])
    return found, act, (first, last)


def measure_frame(f, context, skin, base, weapons, limit, found):
    """One frame's faults into the findings."""
    tree = skin.tree(context)
    for ob, (rest_depth, E, L0) in base.items():
        at = posed(ob, context)
        d = depths(at, tree, skin)
        sunk = numpy.nonzero((d > bind.SINK) & (rest_depth <= bind.SINK))[0]
        if len(sunk): found.setdefault((ob.name, 'sinks'), {})[f] = (float(d[sunk].max()), set(int(i) for i in sunk), set())
        s = stretch(at, E, L0, len(at))
        far = numpy.nonzero(s > limit)[0]
        if len(far): found.setdefault((ob.name, 'stretches'), {})[f] = (float(s[far].max()), set(int(i) for i in far), set())
    for ob in weapons:
        verts, bones = through(ob, posed(ob, context), tree, skin)
        if verts: found.setdefault((ob.name, 'through'), {})[f] = (float(len(bones)), verts, bones)

#endregion


#region Telling it

def runs(frames, step=1):
    """Frames as runs: 3-7, 12."""
    out = []
    for f in frames:
        if out and f - out[-1][1] == step: out[-1][1] = f
        else: out.append([f, f])
    return ', '.join(f'{a}-{b}' if b > a else f'{a}' for a, b in out)


def bone_name(b): return (b or 'skin')[6:] if (b or '').startswith('Bip01 ') else (b or 'skin')


def lines(found, limit, step=1):
    """A line per piece and fault, pieces in name order."""
    out = []
    for (name, kind) in sorted(found, key=lambda k: (k[0], KINDS.index(k[1]))):
        by = found[(name, kind)]; frames = sorted(by)
        worst = max(frames, key=lambda f: by[f][0]); verts = set().union(*(by[f][1] for f in frames))
        if kind == 'sinks':
            out.append(f'{name}: sinks into the body on frames {runs(frames, step)} (up to {by[worst][0] * 1000:.0f} mm, frame {worst}), '
                       f'{len(verts)} vertices')
        elif kind == 'stretches':
            out.append(f'{name}: stretches past {limit:g}x on frames {runs(frames, step)} (up to {by[worst][0]:.1f}x, frame {worst}), '
                       f'{len(verts)} vertices')
        else:
            bones = sorted({bone_name(b) for f in frames for b in by[f][2]})
            out.append(f'{name}: passes through the body on frames {runs(frames, step)} ({", ".join(bones)})')
    return out


def select_faults(found):
    """Selects each checked piece's vertices at fault (over every frame) and nothing else of it."""
    for name in found.checked:
        ob = bpy.data.objects.get(name)
        if not ob: continue
        bad = numpy.zeros(len(ob.data.vertices), bool)
        for (n, _), by in found.items():
            if n != name: continue
            for _, verts, _ in by.values(): bad[list(verts)] = True
        ob.data.vertices.foreach_set('select', bad)
        unselect_edges_and_faces(ob.data)
        ob.data.update()


def unselect_edges_and_faces(me):
    """No edge or face selected: their selection layers dropped. Writing an edge's `select` crashes Blender 5.0.1 (a read of address 0 in
    rna_MeshEdge_select_set), and a mesh without the layers has nothing of them selected."""
    for layer in ('.select_edge', '.select_poly'):
        a = me.attributes.get(layer)
        if a: me.attributes.remove(a)


def first_fault(found):
    """The frame to show: the worst sinking (the first such frame) if any piece sinks, else the first frame at fault."""
    sinks = [(by[f][0], f) for (_, k), by in found.items() if k == 'sinks' for f in by]
    if sinks: return max(sinks, key=lambda df: (df[0], -df[1]))[1]
    return min((f for by in found.values() for f in by), default=None)


def write_text(said):
    t = bpy.data.texts.get(TEXT) or bpy.data.texts.new(TEXT)
    t.clear(); t.write('\n'.join(said) + '\n')
    return t

#endregion


class BLENDSHI_OT_check_armour(bpy.types.Operator):
    bl_idname = 'blendshi.check_armour'; bl_label = 'Check the armour'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Plays the Skeleton\'s action and lists the frames where a shown piece (bound or imported from Kenshi) sinks more than '
                      '3 mm into the body or stretches past the Ease limit, or a weapon in hand passes through the body. Selects the vertices '
                      'at fault and goes to the worst frame; the full list is in the text "Kenshi check"')
    step: bpy.props.IntProperty(name='Every nth frame', default=1, min=1, max=10, description='1 checks every frame; more is quicker')

    def execute(self, context):
        if context.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
        try: found, act, (a, b) = check(context, step=self.step)
        except ValueError as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        limit = context.scene.kenshi_ease
        said = lines(found, limit, self.step)
        head = f'Check the armour: {act.name}, frames {a}-{b}'
        if found.masks: head += f'; skin the Body hides is left out ({", ".join(found.masks)})'
        if not said:
            said = [f'Nothing sinks more than {bind.SINK * 1000:.0f} mm into the body or stretches past {limit:g}x, and no weapon passes '
                    'through the body']
        write_text([head] + said)
        select_faults(found)
        f = first_fault(found)
        if f is not None: context.scene.frame_set(f)
        for line in said: self.report({'WARNING'} if found else {'INFO'}, line)
        return {'FINISHED'}


CLASSES = (BLENDSHI_OT_check_armour,)

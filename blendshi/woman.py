# The woman beside the man: the game's woman (Body female) skinned to her own skeleton (Skeleton female, whose rest is her bind pose), with
# her A-pose, T-pose and the game's clips from female_skeleton as actions named `<clip> female`. The Switch button shows one or the other.
# Everything is made and bound on the man; showing the woman hides him and puts each bound piece on her as Export to Kenshi writes it for
# her (convert.Wearers: moved with its bones from his bind pose to hers, the torso out of her skin), in the collection `Kenshi woman`. Those
# copies are only to look at: they are made again at each switch, and dropped when the man shows again. What else is on her (the items Import
# from Kenshi put on her) shows with her and hides with her.
import bpy, os
from . import bind, clips, convert, export, game, rig

SUFFIX = ' female'
"""The woman's actions are the man's names with this after them (`walk female`, `A-pose female`)."""
COPIES = 'Kenshi woman'
HIDDEN = 'kenshi hidden for the woman'
"""On the man's objects the switch hid, so showing him again shows just those: whether each was left out of renders before."""
HER_HIDDEN = 'kenshi hidden for the man'
"""The same on what else is on the woman (items Import from Kenshi put on her), hidden while the man shows."""


def has_files(kenshi):
    return all(os.path.isfile(game.path(kenshi, p)) for p in (game.FEMALE_MESH, game.FEMALE_SKELETON))


def add(kenshi, man):
    """Adds the woman's skeleton, body and actions from the Kenshi folder, hidden. Returns her skeleton (None without her files)."""
    if not has_files(kenshi): return None
    for n in (bind.WOMAN_SKELETON, bind.WOMAN_BODY):
        if n in bpy.data.objects: raise RuntimeError(f'This file already has {n}')
    mesh, skeleton = game.path(kenshi, game.FEMALE_MESH), game.path(kenshi, game.FEMALE_SKELETON)
    data = clips.read(skeleton)
    glb = rig.body_glb_from_game(mesh, skeleton)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb)
    try: os.remove(glb); os.rmdir(os.path.dirname(glb))
    except OSError: pass
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == 'ARMATURE'); arm.name = bind.WOMAN_SKELETON
    arm['kenshi skeleton'] = os.path.basename(skeleton)
    arm.matrix_world = man.matrix_world
    bodies = [o for o in new if o.type == 'MESH']
    for o in bodies: o.name = bind.WOMAN_BODY; o.hide_select = True
    body = bpy.data.objects[bind.WOMAN_BODY]
    rig.game_skin(body, mesh)
    bind.hidden_regions(body, arm)
    kept = man.animation_data.action if man.animation_data else None
    apose = rig.add_pose(arm, 'A-pose' + SUFFIX, rig.APOSE_DOWN, rig.APOSE_FORWARD, follow_arms=True)
    rig.add_pose(arm, 'T-pose' + SUFFIX, follow_arms=True)
    for name, clip in data['clips'].items():
        rig.add_clip(arm, name, clip, data['bind'], SUFFIX)
    arm.animation_data.action = apose
    if kept: man.animation_data.action = kept
    for o in (arm, *bodies): o.hide_viewport = o.hide_render = True
    return arm


def counterpart(name, to):
    """The action the other body plays in place of `name`: the same clip or pose, else the A-pose."""
    if to == 'female':
        want = name + SUFFIX if name and not name.endswith(SUFFIX) else name
        return want if want in bpy.data.actions else 'A-pose' + SUFFIX
    want = name[:-len(SUFFIX)] if name and name.endswith(SUFFIX) else name
    return want if want in bpy.data.actions else 'A-pose'


def mans_objects(man):
    """The man and what he shows: his Skeleton, his Body, and every object parented or skinned to him (bound pieces, imported items). Also
    serves for the woman's skeleton."""
    out = [man]
    for o in bpy.data.objects:
        if o == man: continue
        p = o.parent
        while p and p != man: p = p.parent
        if p == man or any(m.type == 'ARMATURE' and m.object == man for m in getattr(o, 'modifiers', ())): out.append(o)
    return out


def hide(objs, mark):
    """Hides the shown objects, in renders too, marking each with whether it was left out of renders before."""
    for o in objs:
        if not o.hide_viewport: o[mark] = o.hide_render; o.hide_viewport = o.hide_render = True


def unhide(mark):
    """Shows again the objects `hide` marked, as they were."""
    for o in bpy.data.objects:
        if mark in o: o.hide_viewport = False; o.hide_render = bool(o[mark]); del o[mark]


def drop_copies():
    col = bpy.data.collections.get(COPIES)
    if not col: return
    for o in list(col.objects):
        me = o.data; bpy.data.objects.remove(o)
        if me and me.users == 0: bpy.data.meshes.remove(me)
    bpy.data.collections.remove(col)


def copy_piece(ob, man, arm, wear, col):
    """The bound piece on the woman, as Export to Kenshi writes it for her, skinned to her skeleton."""
    place = man.matrix_world.inverted() @ ob.matrix_world
    weights, _, _ = export.vertex_weights(ob, place, bool(ob.get('spans legs')))
    me = ob.data.copy(); me.name = f'{ob.name} (woman)'
    copy = bpy.data.objects.new(me.name, me); col.objects.link(copy)
    if copy.data.shape_keys: copy.shape_key_clear()
    turn = place.to_3x3().inverted().transposed()
    for v in me.vertices:
        p, n = place @ v.co, (turn @ v.normal).normalized()
        at, _ = wear.place(export.game(p), [n.x, n.z, -n.y], [(b, w) for b, w in weights[v.index]], bool(ob.get('spans legs')), 'female')
        v.co = rig.blender(at)
    if me.has_custom_normals:                      # the piece's own normals point as on the man
        with bpy.context.temp_override(object=copy, active_object=copy, selected_objects=[copy]):
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
    copy.vertex_groups.clear()
    groups = {}
    for vi, ws in weights.items():
        for b, w in ws:
            if b not in groups: groups[b] = copy.vertex_groups.new(name=b)
            groups[b].add([vi], w, 'REPLACE')
    copy.parent = arm; copy.matrix_world = arm.matrix_world
    copy.modifiers.new('Skeleton', 'ARMATURE').object = arm
    if ob.get(bind.HIDE_BODY): copy[bind.HIDE_BODY] = ob[bind.HIDE_BODY]
    copy.hide_select = True
    return copy


def show(to, kenshi=None):
    """Shows the woman ('female') or the man ('male') in the viewport; the other's objects are hidden. The Skeleton shown plays the other's
    clip or pose and is made active. Returns a line about it."""
    man = bind.skeleton()
    if not man: raise ValueError('Build the rig first')
    arm = bpy.data.objects.get(bind.WOMAN_SKELETON)
    if not arm:
        if not kenshi: raise ValueError('No Kenshi install found: set its folder in Blendshi\'s preferences')
        arm = add(kenshi, man)
        if not arm: raise ValueError('The Kenshi install has no woman (human_female.mesh, female_skeleton.skeleton)')
    woman_body = bpy.data.objects.get(bind.WOMAN_BODY)
    if bpy.context.object and bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    now = man.animation_data.action.name if to == 'female' and man.animation_data and man.animation_data.action else \
        arm.animation_data.action.name if arm.animation_data and arm.animation_data.action else ''
    drop_copies()
    line = ''
    if to == 'female':
        if not kenshi: raise ValueError('No Kenshi install found: set its folder in Blendshi\'s preferences')
        pieces = [o for o in export.pieces() if o.visible_get()]
        hide(mans_objects(man), HIDDEN)
        for o in (arm, woman_body): o.hide_viewport = o.hide_render = False
        unhide(HER_HIDDEN)
        man_body = bpy.data.objects.get('Body')
        for n in bind.REGIONS:
            if man_body and n in man_body.modifiers and n in woman_body.modifiers:
                woman_body.modifiers[n].show_viewport = woman_body.modifiers[n].show_render = man_body.modifiers[n].show_viewport
        if pieces:
            col = bpy.data.collections.new(COPIES); bpy.context.scene.collection.children.link(col)
            wear = convert.Wearers(kenshi)
            for o in pieces: copy_piece(o, man, arm, wear, col)
        line = f'Showing the woman, {len(pieces)} piece(s) on her as exported'
        active = arm
    else:
        hide([o for o in mans_objects(arm) if o not in (arm, woman_body)], HER_HIDDEN)
        for o in (arm, woman_body): o.hide_viewport = o.hide_render = True
        unhide(HIDDEN)
        line = 'Showing the man'
        active = man
    active.animation_data_create(); active.animation_data.action = bpy.data.actions.get(counterpart(now, to))
    for o in bpy.context.view_layer.objects: o.select_set(False)
    active.hide_select = False; active.select_set(True); bpy.context.view_layer.objects.active = active
    bind.refresh_hidden()
    return line


class BLENDSHI_OT_switch_body(bpy.types.Operator):
    bl_idname = 'blendshi.switch_body'; bl_label = 'Switch man / woman'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Shows the game\'s woman in place of the man, or the man again. On the woman each bound piece shows as Export to Kenshi '
                      'writes it for her (only to look at: bind and edit on the man), and her Skeleton plays her version of the clip')

    @classmethod
    def poll(cls, context): return bind.skeleton() is not None

    def execute(self, context):
        from . import kenshi_folder
        try: line = show('male' if bind.woman_shows() else 'female', kenshi_folder(context))
        except (ValueError, RuntimeError) as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        self.report({'INFO'}, line); return {'FINISHED'}


CLASSES = (BLENDSHI_OT_switch_body,)

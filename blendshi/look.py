# Import from Kenshi: a character's worn items put on the rig as the game draws them, read from a look file (look.json). The mod template's
# tools\Export-Look.ps1 writes it: it loads the game and the chosen mods through Meitou, dresses a race and sex, and asks Meitou where each part
# goes, so items a code mod makes while the game loads are there too. Worn items that share the body's skeleton bend with its bones; a weapon
# or another attached item sits on its bone at Meitou's offset. Each item keeps the game's textures. A man's look goes on the man, a woman's on
# the woman (woman.py), and the body it is for is shown. Imported items are only to look at and animate around: they can't be selected, and
# nothing exports them.
import bpy, json, os, re
from mathutils import Matrix, Quaternion, Vector
from . import bind, clips, game, woman

FORMAT, VERSION = 'blendshi-look', 1
COLLECTION = 'Kenshi look'
LOOK = 'kenshi look'
"""Custom property on each imported object: the item (or body part) it shows."""
LOOK_KIND, LOOK_SLOT = 'kenshi look kind', 'kenshi look slot'
"""Custom properties on each imported object: its part's kind (body, skinned, attached) and slot (Check the armour tells them apart)."""
PARTS_MASK = 'kenshi look parts'
"""The Body's vertex group and Mask modifier for what the look's part map hides."""
OWN_BODY = 'kenshi hidden by the look'
"""On a body the look hid for the race's own (The race's own body): shown again when a look without it comes in or replaces it."""
KINDS = ('body', 'skinned', 'attached')
HAIR_SLOTS = ('hair', 'beard')
RIG_SKELETON = 'kenshi skeleton'
"""Custom property on the rig's Skeleton: the file name of the game skeleton it was built from."""
PART_COLOURS = {(255, 255, 255): 0x1, (255, 0, 0): 0x2, (0, 255, 0): 0x4, (0, 0, 255): 0x8, (255, 255, 0): 0x10, (255, 0, 255): 0x20,
                (0, 255, 255): 0x40, (255, 128, 0): 0x80, (128, 0, 255): 0x100, (0, 128, 128): 0x200}
"""A part map's colours and the `hide parts` bit each stands for (MeitouClient docs/characters.md, "Hidden body parts")."""
METAL_NONE, METAL_ALL = 0.06, 0.5
"""A worn plate item's diffuse alpha where it starts to be metal and where it is fully metal (textures.metal_alpha writes it so)."""
C = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))
"""The game's axes (y up) to Blender's (z up)."""


#region Reading the file

def read(path):
    """The look file as a dict, checked: its format and version, and each part's kind, mesh, and for an attached part its bone and place."""
    try:
        with open(path, encoding='utf-8-sig') as f: look = json.load(f)
    except (OSError, ValueError) as e: raise ValueError(f'{os.path.basename(path)}: not readable as a look file ({e})')
    if not isinstance(look, dict) or look.get('format') != FORMAT:
        raise ValueError(f'{os.path.basename(path)}: not a look file (make one with the mod template\'s tools\\Export-Look.ps1)')
    if not isinstance(look.get('version'), int) or look['version'] > VERSION:
        raise ValueError(f'{os.path.basename(path)}: a look file of version {look.get("version")}, newer than this Blendshi reads ({VERSION}): '
                         'update Blendshi')
    race, parts = look.get('race'), look.get('parts')
    if not isinstance(race, dict) or not isinstance(parts, list): raise ValueError(f'{os.path.basename(path)}: no race or no parts')
    for i, p in enumerate(parts):
        what = f'{os.path.basename(path)}: part {i + 1} ({label(p) if isinstance(p, dict) else "?"})'
        if not isinstance(p, dict) or p.get('kind') not in KINDS: raise ValueError(f'{what}: kind must be one of {", ".join(KINDS)}')
        if not isinstance(p.get('mesh'), str) or not p['mesh']: raise ValueError(f'{what}: no mesh')
        if p['kind'] == 'attached':
            if not isinstance(p.get('bone'), str): raise ValueError(f'{what}: an attached part needs its bone')
            if not _numbers(p.get('position'), 3) or not _numbers(p.get('rotation'), 4):
                raise ValueError(f'{what}: an attached part needs position [x, y, z] and rotation [w, x, y, z]')
            if p.get('scale') is not None and not _numbers(p['scale'], 3): raise ValueError(f'{what}: scale must be [x, y, z]')
    return look


def _numbers(v, n): return isinstance(v, list) and len(v) == n and all(isinstance(x, (int, float)) for x in v)


def label(part): return part.get('item') or part.get('slot') or os.path.splitext(os.path.basename(part.get('mesh', '')))[0]


def local(path, kenshi):
    """The file on this machine: the path as written, or, for a look made on another machine, its part from `data` on taken into this
    Kenshi folder. None when neither exists."""
    if not path: return None
    if os.path.isfile(path): return path
    m = re.search(r'[\\/](data[\\/].*)$', path, re.IGNORECASE)
    if kenshi and m:
        moved = os.path.join(kenshi, *re.split(r'[\\/]', m.group(1)))
        if os.path.isfile(moved): return moved
    return None

#endregion


#region Placing parts

def game_matrix(position, rotation_wxyz):
    """A transform in the game's units and axes from a position and a quaternion w x y z."""
    return Matrix.Translation(Vector(position)) @ Quaternion(rotation_wxyz).normalized().to_matrix().to_4x4()


def bind_matrix(t):
    """A bone's bind-pose world transform from clips.read's [x, y, z, qx, qy, qz, qw]."""
    return game_matrix(t[:3], (t[6], t[3], t[4], t[5]))


def to_blender(g):
    """A transform in the game's units and axes as one in Blender's (metres, z up), for a mesh whose own coordinates were converted alike."""
    t = g.translation
    return Matrix.Translation(Vector((t.x / 10, -t.z / 10, t.y / 10))) @ (C @ g.to_3x3() @ C.transposed()).to_4x4()


def attached_matrix(bind_pose, part):
    """Where an attached part sits in the rig's bind pose, in Blender's space: its bone's place, then its offset from the bone (and its own
    scale, when the look gives one)."""
    scale = Matrix.Diagonal((*part['scale'], 1)) if part.get('scale') else Matrix()
    return to_blender(bind_matrix(bind_pose[part['bone']]) @ game_matrix(part['position'], part['rotation']) @ scale)

#endregion


#region Building objects

def model_of(mesh, skeleton):
    """The mesh read with Motion Lab's reader: positions in metres in the game's axes, its submeshes as parts, and its bone weights when the
    skeleton is given and the mesh has them."""
    from .motionlab.ogre.load import load_mesh
    return load_mesh(mesh, skeleton)


def mesh_object(name, model, submeshes=None, skinned=True):
    """A Blender mesh object from a read model, in Blender's axes: its UVs, its own normals and, when skinned, a vertex group per bone."""
    parts = model.parts if submeshes is None else [p for i, p in enumerate(model.parts) if i in set(submeshes)]
    tris = [model.tris[p['tri_start']:p['tri_start'] + p['tri_count']] for p in parts]
    faces = [tuple(int(i) for i in t) for block in tris for t in block]
    verts = [(v[0], -v[2], v[1]) for v in model.verts]
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    uv = me.uv_layers.new(name='UVMap')
    for loop in me.loops:
        u, v = model.uvs[loop.vertex_index]; uv.data[loop.index].uv = (u, 1 - v)
    me.shade_smooth()
    me.normals_split_custom_set([Vector((n[0], -n[2], n[1])).normalized() for n in (model.normals[l.vertex_index] for l in me.loops)])
    ob = bpy.data.objects.new(name, me)
    if skinned and model.skeleton is not None:
        groups = [ob.vertex_groups.new(name=n) for n in model.skeleton.names]
        for vi, (joints, weights) in enumerate(zip(model.joints, model.weights)):
            for j, w in zip(joints, weights):
                if w > 0: groups[int(j)].add([vi], float(w), 'ADD')
    return ob


def image(path, colour):
    """The texture, as Blender reads it (it reads the game's DDS); None when it can't be read."""
    if not path: return None
    try: im = bpy.data.images.load(path, check_existing=True)
    except RuntimeError: return None
    im.alpha_mode = 'CHANNEL_PACKED'
    if not colour: im.colorspace_settings.name = 'Non-Color'
    return im


def texture(nt, textures, key, colour):
    """The texture's colour and alpha outputs, or None. A race's body also has a head texture (`headDiffuse`, `headNormal`): its head sits at
    the game's v -1..0, Blender's y 1..2, and is drawn from the head texture there."""
    def node(im, vector=None):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = im
        if vector: nt.links.new(vector, t.inputs['Vector'])
        return t
    body = image(textures.get(key), colour); head = image(textures.get('head' + key[:1].upper() + key[1:]), colour)
    if not head:
        if not body: return None
        t = node(body); return t.outputs['Color'], t.outputs['Alpha']
    uv = nt.nodes.new('ShaderNodeTexCoord').outputs['UV']
    split = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(uv, split.inputs[0])
    above = nt.nodes.new('ShaderNodeMath'); above.operation = 'GREATER_THAN'; above.inputs[1].default_value = 1
    nt.links.new(split.outputs['Y'], above.inputs[0])
    down = nt.nodes.new('ShaderNodeVectorMath'); down.operation = 'SUBTRACT'; down.inputs[1].default_value = (0, 1, 0)
    nt.links.new(uv, down.inputs[0])
    h = node(head, down.outputs['Vector']); b = node(body, uv) if body else None
    out = []
    for kind, socket in (('RGBA', 'Color'), ('FLOAT', 'Alpha')):
        mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = kind; nt.links.new(above.outputs[0], mix.inputs['Factor'])
        if b: nt.links.new(b.outputs[socket], mix.inputs['A'])
        nt.links.new(h.outputs[socket], mix.inputs['B']); out.append(mix.outputs['Result'])
    return tuple(out)


def material(name, textures, tint=None, metal=False):
    """A material that shows the item with the game's textures: the diffuse (times the tint), its alpha as metal for a worn plate item, and
    the normal map, whose green the game stores the other way up from Blender's."""
    m = bpy.data.materials.new(name)
    if bpy.app.version < (5, 0): m.use_nodes = True
    nt = m.node_tree; bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); textures = textures or {}
    diffuse = texture(nt, textures, 'diffuse', True)
    if diffuse:
        colour, alpha = diffuse
        if tint:
            mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 1
            mix.inputs['B'].default_value = (*tint[:3], 1); nt.links.new(colour, mix.inputs['A']); colour = mix.outputs['Result']
        nt.links.new(colour, bsdf.inputs['Base Color'])
        if metal:
            ramp = nt.nodes.new('ShaderNodeMapRange'); ramp.inputs['From Min'].default_value = METAL_NONE
            ramp.inputs['From Max'].default_value = METAL_ALL; nt.links.new(alpha, ramp.inputs['Value'])
            nt.links.new(ramp.outputs['Result'], bsdf.inputs['Metallic'])
    elif tint: bsdf.inputs['Base Color'].default_value = (*tint[:3], 1)
    normal = texture(nt, textures, 'normal', False)
    if normal:
        split = nt.nodes.new('ShaderNodeSeparateColor'); join = nt.nodes.new('ShaderNodeCombineColor')
        flip = nt.nodes.new('ShaderNodeMath'); flip.operation = 'SUBTRACT'; flip.inputs[0].default_value = 1
        nt.links.new(normal[0], split.inputs['Color'])
        nt.links.new(split.outputs['Red'], join.inputs['Red']); nt.links.new(split.outputs['Green'], flip.inputs[1])
        nt.links.new(flip.outputs[0], join.inputs['Green']); nt.links.new(split.outputs['Blue'], join.inputs['Blue'])
        nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(join.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    return m

#endregion


#region The Body under the look

def part_bits(image_path, uvs):
    """Each Body vertex's part-map bit as the game reads it: the texel at the vertex's UV (the game's v, from the top), an exact table colour
    with alpha above 0, else none."""
    im = bpy.data.images.load(image_path, check_existing=False)
    try:
        w, h = im.size
        if not w or not h: raise ValueError(f'{os.path.basename(image_path)}: Blender can\'t read this part map')
        px = list(im.pixels)
    finally: bpy.data.images.remove(im)
    out = []
    for u, v in uvs:
        x = min(max(int(w * u), 0), w - 1); y = min(max(int(h * (1 - v)), 0), h - 1)    # v here is Blender's, from the bottom
        i = ((h - 1 - y) * w + x) * 4
        r, g, b, a = (round(c * 255) for c in px[i:i + 4])
        out.append(PART_COLOURS.get((r, g, b), 0) if a > 0 else 0)
    return out


def body_uvs(body):
    """Each vertex's UV in the Body's active map (its first corner's)."""
    me = body.data; uv = me.uv_layers.active.data; out = [(0.0, 0.0)] * len(me.vertices)
    for loop in reversed(me.loops): out[loop.vertex_index] = tuple(uv[loop.index].uv)
    return out


def hide_parts(body, image_path, hidden):
    """Masks the Body where the look's part map marks a part the worn armour hides (`hide parts`); clears the mask when nothing is hidden."""
    if PARTS_MASK not in body.vertex_groups: body.vertex_groups.new(name=PARTS_MASK)
    g = body.vertex_groups[PARTS_MASK]; g.remove(list(range(len(body.data.vertices))))
    if PARTS_MASK not in body.modifiers:
        m = body.modifiers.new(PARTS_MASK, 'MASK'); m.vertex_group = PARTS_MASK; m.invert_vertex_group = True
    if not hidden or not image_path: return 0
    idx = [i for i, bit in enumerate(part_bits(image_path, body_uvs(body))) if bit & hidden]
    if idx: g.add(idx, 1.0, 'REPLACE')
    body.data.update()
    return len(idx)

#endregion


#region Importing

def collection(replace):
    """The scene's Kenshi look collection, emptied first when replacing."""
    col = bpy.data.collections.get(COLLECTION)
    if not col:
        col = bpy.data.collections.new(COLLECTION); bpy.context.scene.collection.children.link(col)
    if replace:
        for o in list(col.objects): bpy.data.objects.remove(o)
    return col


def rig_skeleton(arm):
    default = game.FEMALE_SKELETON[-1] if arm.name == bind.WOMAN_SKELETON else game.MALE_SKELETON[-1]
    return arm.get(RIG_SKELETON, default)


def body_of(arm): return bpy.data.objects.get(bind.WOMAN_BODY if arm.name == bind.WOMAN_SKELETON else 'Body')


def check_race(look, kenshi):
    """(skeleton, the race's skeleton file on this machine): the man's for a look on his skeleton, the woman's for one on hers (added to a
    rig built before she was), refused on any other skeleton."""
    race = look['race']
    path = local(race.get('skeleton', ''), kenshi)
    if not path: raise ValueError(f'The look\'s skeleton {race.get("skeleton")} is not on this machine: set the Kenshi folder in Blendshi\'s preferences')
    name, man = os.path.basename(path).lower(), bind.skeleton()
    her = bpy.data.objects.get(bind.WOMAN_SKELETON)
    if name == rig_skeleton(man).lower(): return man, path
    if her and name == rig_skeleton(her).lower(): return her, path
    if not her and name == game.FEMALE_SKELETON[-1] and kenshi:
        her = woman.add(kenshi, man)
        if her: return her, path
    raise ValueError(f'The look is a {race.get("sex", "")} {race.get("name", "")} on {os.path.basename(path)}, but the rig has the man on '
                     f'{rig_skeleton(man)} and the woman on {rig_skeleton(her) if her else game.FEMALE_SKELETON[-1]}: dress a character '
                     'of either')


def show_body(arm, kenshi):
    """Shows the body the look is for (the Switch button's way), when the other shows."""
    if (arm.name == bind.WOMAN_SKELETON) != bind.woman_shows(): woman.show('female' if arm.name == bind.WOMAN_SKELETON else 'male', kenshi)


def reset_bodies(keep):
    """After the last look is removed: each body but `keep` shown again if the look had hidden it, and its part-map mask cleared."""
    for body in filter(None, map(bpy.data.objects.get, bind.BODIES)):
        if body == keep: continue
        if body.get(OWN_BODY): body.hide_set(False); del body[OWN_BODY]
        if PARTS_MASK in body.vertex_groups: body.vertex_groups[PARTS_MASK].remove(list(range(len(body.data.vertices)))); body.data.update()


def wanted(part, hair, own_body):
    if part['kind'] != 'body': return True
    return own_body or hair and (part.get('slot') or '').lower() in HAIR_SLOTS


def add_part(part, mesh, skeleton, arm, bind_pose, col):
    """One part as an object on the rig, or a line saying why it isn't."""
    attached = part['kind'] == 'attached'
    if attached and part['bone'] not in arm.data.bones: return None, f'{label(part)}: the rig has no bone {part["bone"]}, skipped'
    if attached and part['bone'] not in bind_pose: return None, f'{label(part)}: the skeleton has no bone {part["bone"]}, skipped'
    model = model_of(mesh, None if attached else skeleton)
    if not attached and model.skeleton is None: return None, f'{label(part)}: {os.path.basename(mesh)} has no bone weights, skipped'
    ob = mesh_object(label(part), model, part.get('submeshes'), skinned=not attached)
    col.objects.link(ob)
    ob.data.materials.append(material(label(part), part.get('textures'), part.get('tint'), metal=part['kind'] == 'skinned'))
    if attached:
        ob.parent = arm; ob.parent_type = 'BONE'; ob.parent_bone = part['bone']
        bpy.context.view_layer.update(); ob.matrix_world = arm.matrix_world @ attached_matrix(bind_pose, part)
    else:
        ob.parent = arm; ob.matrix_parent_inverse = Matrix(); ob.matrix_basis = Matrix()
        ob.modifiers.new('Skeleton', 'ARMATURE').object = arm
    ob[LOOK] = label(part); ob[LOOK_KIND] = part['kind']; ob[LOOK_SLOT] = part.get('slot') or ''
    if part.get('hideBody'): ob[bind.HIDE_BODY] = ', '.join(part['hideBody'])
    ob.hide_select = True
    return ob, f'{label(part)}: {os.path.basename(mesh)}' + (f' on {part["bone"]}' if attached else '')


def import_look(path, kenshi, hair=True, own_body=False, replace=True):
    """Puts the look file's parts on the skeleton of its character (the man's or the woman's) and shows that body. Returns (objects,
    lines): what was added, and a line about each part."""
    if not bind.skeleton(): raise ValueError('Build the rig first')
    look = read(path)
    if bpy.context.object and bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    arm, skeleton = check_race(look, kenshi)
    bind_pose = clips.read(skeleton, specs=())['bind']
    col = collection(replace)
    show_body(arm, kenshi)
    was = arm.data.pose_position; arm.data.pose_position = 'REST'; bpy.context.view_layer.update()
    added, lines = [], []
    try:
        for part in look['parts']:
            if not wanted(part, hair, own_body): continue
            mesh = local(part['mesh'], kenshi)
            if not mesh: lines.append(f'{label(part)}: {part["mesh"]} not found, skipped'); continue
            ob, line = add_part(part, mesh, skeleton, arm, bind_pose, col); lines.append(line)
            if ob: added.append(ob)
    finally:
        arm.data.pose_position = was
    body = body_of(arm)
    if replace: reset_bodies(body)
    if body and own_body: body.hide_set(True); body[OWN_BODY] = True
    elif body:
        if body.get(OWN_BODY): body.hide_set(False); del body[OWN_BODY]
        n = hide_parts(body, local(look.get('partMap') or '', kenshi), look.get('hiddenParts') or 0)
        if n: lines.append(f'{body.name}: {n} vertices hidden by the part map (hide parts {look["hiddenParts"]:#x})')
        bind.refresh_hidden()
    bpy.context.scene[LOOK] = os.path.abspath(path)
    return added, lines

#endregion


class BLENDSHI_OT_import_look(bpy.types.Operator):
    bl_idname = 'blendshi.import_look'; bl_label = 'Import from Kenshi'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Puts a character\'s worn items on the rig as the game draws them, from a look file: armour bends with the bones, a weapon '
                      'sits on its bone. A man\'s look goes on the man, a woman\'s on the woman, and that body shows. Make the file with the mod '
                      'template\'s tools\\Export-Look.ps1. The items can\'t be selected or exported')
    filepath: bpy.props.StringProperty(subtype='FILE_PATH')
    filter_glob: bpy.props.StringProperty(default='*.json', options={'HIDDEN'})
    hair: bpy.props.BoolProperty(name='Hair and beard', default=True, description='The race\'s hair and beard as the look has them')
    own_body: bpy.props.BoolProperty(name='The race\'s own body', default=False,
        description='The race\'s body and head in place of the rig\'s man or woman (hidden). The look\'s hidden body parts then show on neither')
    replace: bpy.props.BoolProperty(name='Replace the last look', default=True, description='Remove what was imported before')

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self); return {'RUNNING_MODAL'}

    def execute(self, context):
        from . import kenshi_folder
        try: added, lines = import_look(bpy.path.abspath(self.filepath), kenshi_folder(context), self.hair, self.own_body, self.replace)
        except ValueError as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        for line in lines: self.report({'INFO'}, line)
        self.report({'INFO'} if added else {'WARNING'}, f'Imported {len(added)} parts' if added else 'Nothing imported'); return {'FINISHED'}


CLASSES = (BLENDSHI_OT_import_look,)

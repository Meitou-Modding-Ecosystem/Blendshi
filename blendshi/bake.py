# Bake textures: a piece's look baked with Cycles into the images Export to Kenshi reads (colour, metal and normals), packed into the .blend and
# given to the piece as one plain material. Export takes only image textures wired straight into the material, and only a piece's first
# material, so a look built from nodes (procedural textures, colour ramps, bump) or spread over several materials must be baked first. The look
# comes from the piece's own materials, or from other models onto it (a high poly onto its low poly). Colour and metal are baked as light: each
# shader's colour, then its metal, put out as emission for the bake, since Cycles' diffuse colour leaves metal black.
import bpy, math, os
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty

SIZES = ('512', '1024', '2048', '4096')

SHADERS = {'BSDF_PRINCIPLED': ('Base Color', 'Metallic'), 'BSDF_DIFFUSE': ('Color', None)}
"""The shaders whose colour and metal are read, by node type: (colour input, metal input or None for none)."""

OVERLAP = 0.01
"""The share of a UV map's faces that may overlap others when baking from other models: a baked texel holds one spot of their surface."""


#region What it bakes from

def missing_images(materials):
    """The names of the images the materials (and their node groups) read whose files are gone and not packed: Blender bakes them magenta."""
    out, seen = [], set()
    def walk(tree):
        if tree is None or tree in seen: return
        seen.add(tree)
        for n in tree.nodes:
            if n.type == 'GROUP': walk(n.node_tree)
            im = n.image if n.type == 'TEX_IMAGE' else None
            if im and im.source == 'FILE' and not im.packed_file and not os.path.isfile(bpy.path.abspath(im.filepath, library=im.library)) \
                    and im.name not in out:
                out.append(im.name)
    for m in materials: walk(m.node_tree)
    return out


def materials_of(objects):
    """The node materials the objects use, each once."""
    out = []
    for o in objects:
        for s in o.material_slots:
            if s.material and s.material.node_tree and s.material not in out: out.append(s.material)
    return out


def _as_light(materials, metal):
    """Puts each shader's colour (or its metal) out as emission in its place, other light off; returns what _put_back undoes."""
    undo = []
    for m in materials:
        nt = m.node_tree
        for node in list(nt.nodes):
            if node.type == 'EMISSION':
                s = node.inputs['Strength']; undo.append(('strength', s, s.default_value)); s.default_value = 0
                continue
            if node.type not in SHADERS: continue
            name = SHADERS[node.type][1 if metal else 0]
            em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = 1
            colour = em.inputs['Color']
            if name and node.inputs[name].is_linked: nt.links.new(node.inputs[name].links[0].from_socket, colour)
            elif name:
                v = node.inputs[name].default_value
                colour.default_value = (*v[:3], 1) if hasattr(v, '__len__') else (v, v, v, 1)
            else: colour.default_value = (0, 0, 0, 1)
            into = [l.to_socket for l in node.outputs[0].links]
            for s in into: nt.links.new(em.outputs[0], s)
            undo.append(('node', nt, node, em, into))
    return undo


def _put_back(undo):
    for u in reversed(undo):
        if u[0] == 'strength': u[1].default_value = u[2]; continue
        _, nt, node, em, into = u
        for s in into: nt.links.new(node.outputs[0], s)
        nt.nodes.remove(em)

#endregion

#region UV map

def overlapping(ob):
    """The share of the mesh's faces whose UVs overlap another's (Blender's Select Overlap)."""
    me = ob.data; layer = bpy.context.view_layer
    ts = bpy.context.tool_settings; sync = ts.use_uv_select_sync; ts.use_uv_select_sync = True
    kept = [o for o in layer.objects if o.select_get()], layer.objects.active
    try:
        _select([ob], ob)
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='DESELECT'); bpy.ops.uv.select_overlap()
        bpy.ops.object.mode_set(mode='OBJECT')
    finally: ts.use_uv_select_sync = sync; _select(*kept)
    picked = np.zeros(len(me.polygons), bool); me.polygons.foreach_get('select', picked)
    return float(picked.mean()) if len(picked) else 0.0


def usable_uvs(ob, overlap_ok):
    """Whether the mesh's UV map can hold its baked texture: it has one, inside the square, and (unless `overlap_ok`) few faces overlapping."""
    me = ob.data
    if not me.uv_layers: return False
    uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv)
    if len(uv) and (uv.min() < -0.001 or uv.max() > 1.001): return False
    return overlap_ok or overlapping(ob) <= OVERLAP


def new_uvs(ob):
    """Gives the mesh one new UV map, Smart UV Project's, in place of the others."""
    me = ob.data
    for layer in list(me.uv_layers): me.uv_layers.remove(layer)
    layer = me.uv_layers.new(name='Baked'); me.uv_layers.active = layer; layer.active_render = True
    _select([ob], ob); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003)
    bpy.ops.object.mode_set(mode='OBJECT')

#endregion

#region Bake

def _images(name, size, normals):
    """New images to bake into, by kind, each in its colour space."""
    out = {}
    for kind, space in (('colour', 'sRGB'), ('metal', 'Non-Color'), ('normal', 'Non-Color')):
        if kind == 'normal' and not normals: continue
        im = bpy.data.images.new(f'{name}_{kind}', size, size, alpha=False); im.colorspace_settings.name = space; out[kind] = im
    return out


def _material(name, images, roughness):
    """The piece's new material, as the export reads it: colour, metal through the blue channel, normals through a normal map."""
    mat = bpy.data.materials.new(f'{name} baked')
    if bpy.app.version < (5, 0): mat.use_nodes = True
    t = mat.node_tree; p = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Roughness'].default_value = roughness
    def tex(kind, y):
        n = t.nodes.new('ShaderNodeTexImage'); n.image = images[kind]; n.location = (-700, y); return n
    t.links.new(tex('colour', 300).outputs['Color'], p.inputs['Base Color'])
    split = t.nodes.new('ShaderNodeSeparateColor'); split.location = (-350, 0)
    t.links.new(tex('metal', 0).outputs['Color'], split.inputs[0]); t.links.new(split.outputs['Blue'], p.inputs['Metallic'])
    if 'normal' in images:
        nm = t.nodes.new('ShaderNodeNormalMap'); nm.location = (-350, -300)
        t.links.new(tex('normal', -300).outputs['Color'], nm.inputs['Color']); t.links.new(nm.outputs['Normal'], p.inputs['Normal'])
    return mat


def _roughness(materials):
    """The first shader's roughness where it is a plain value (the game reads none: it is for the look in Blender), else 0.6."""
    for m in materials:
        p = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if p and not p.inputs['Roughness'].is_linked: return p.inputs['Roughness'].default_value
    return 0.6


class _Scene:
    """Cycles on the CPU with the scene's settings and selection kept, the models shown and their armatures off (a bound piece bakes in its
    own shape, not the pose showing)."""
    def __init__(self, objects, samples):
        self.objects, self.samples = objects, samples

    def __enter__(self):
        sc, layer = bpy.context.scene, bpy.context.view_layer; cy = sc.cycles
        self.kept = dict(engine=sc.render.engine, samples=cy.samples, device=cy.device, active=layer.objects.active,
                         selected=[o for o in layer.objects if o.select_get()])
        sc.render.engine = 'CYCLES'; cy.samples = self.samples; cy.device = 'CPU'
        self.mods = [(m, m.show_viewport, m.show_render) for o in self.objects for m in o.modifiers if m.type == 'ARMATURE']
        for m, _, _ in self.mods: m.show_viewport = m.show_render = False
        self.shown = [(o, o.hide_get(), o.hide_render) for o in self.objects]
        for o in self.objects: o.hide_set(False); o.hide_render = False
        return self

    def __exit__(self, *_):
        sc, layer, k = bpy.context.scene, bpy.context.view_layer, self.kept
        sc.render.engine = k['engine']; sc.cycles.samples = k['samples']; sc.cycles.device = k['device']
        for m, v, r in self.mods: m.show_viewport, m.show_render = v, r
        for o, h, r in self.shown: o.hide_set(h); o.hide_render = r
        for o in layer.objects: o.select_set(o in k['selected'])
        layer.objects.active = k['active']


def _select(objects, active):
    for o in bpy.context.view_layer.objects: o.select_set(o in objects)
    bpy.context.view_layer.objects.active = active


def bake(ob, size=2048, normals=True, margin=16, samples=4, sources=(), reach=0.02, uvs='AUTO', log=lambda line: None):
    """Bakes the look of `sources` (other models, such as a high poly), or with none the piece's own, onto the piece: new colour, metal and
    normal images (`normals` off: no normal map), packed, in one new material, which it returns. The piece's old materials keep a fake user, so
    they stay in the file. `reach`: how far apart a source's surface and the piece's may lie, in metres. `uvs`: AUTO (a new map when it has
    none, it reaches outside the square, or, baking from sources, its faces overlap), KEEP or NEW. Raises ValueError for a piece it can't bake."""
    if ob.type != 'MESH': raise ValueError(f'{ob.name} is not a mesh')
    sources = [s for s in sources if s != ob]
    looks = materials_of(sources or [ob])
    if not looks: raise ValueError(f'{", ".join(s.name for s in sources) if sources else ob.name} has no node material to bake')
    if gone := missing_images(looks):
        them = 'them' if len(gone) > 1 else 'it'
        raise ValueError(f'{ob.name}: missing image{"s" if len(gone) > 1 else ""} {", ".join(gone)}. Blender would bake {them} as magenta: find '
                         f'{them} with File > External Data > Find Missing Files')
    if bpy.context.object and bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    old = [s.material for s in ob.material_slots]
    own = not sources
    images = _images(ob.name, size, normals)
    with _Scene([ob, *sources], samples):
        if own:                                   # baked from a copy, so a new UV map can't move what the old one placed
            copy = ob.copy(); copy.data = ob.data.copy(); copy.name = ob.name + ' (baking)'
            for c in ob.users_collection: c.objects.link(copy)
            sources = [copy]
        target = bpy.data.materials.new(f'{ob.name} baking')
        if bpy.app.version < (5, 0): target.use_nodes = True
        try:
            _select([ob], ob)
            if uvs == 'NEW' or (uvs == 'AUTO' and not usable_uvs(ob, overlap_ok=own)): new_uvs(ob); log(f'{ob.name}: new UV map')
            node = target.node_tree.nodes.new('ShaderNodeTexImage')
            ob.data.materials.clear(); ob.data.materials.append(target)
            ob.data.polygons.foreach_set('material_index', np.zeros(len(ob.data.polygons), np.int32)); ob.data.update()
            _select([ob, *sources], ob)
            reach = 0.001 if own else reach
            common = dict(use_selected_to_active=True, cage_extrusion=reach, max_ray_distance=2 * reach, margin=margin, use_clear=True,
                          target='IMAGE_TEXTURES')
            for kind, im in images.items():
                node.image = im; target.node_tree.nodes.active = node
                if kind == 'normal': bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', **common); continue
                undo = _as_light(looks, kind == 'metal')
                try: bpy.ops.object.bake(type='EMIT', **common)
                finally: _put_back(undo)
        except BaseException:
            ob.data.materials.clear()
            for m in old: ob.data.materials.append(m)
            raise
        finally:
            bpy.data.materials.remove(target)
            if own:
                me = copy.data; bpy.data.objects.remove(copy); bpy.data.meshes.remove(me); bpy.context.view_layer.update()
                sources = []
    for im in images.values(): im.pack()
    mat = _material(ob.name, images, _roughness(looks))
    for m in old:
        if m: m.use_fake_user = True
    ob.data.materials.clear(); ob.data.materials.append(mat)
    for s in sources: s.hide_set(True)
    log(f'{ob.name}: baked {", ".join(images)} at {size} from ' + (', '.join(s.name for s in sources) if not own else 'its own materials'))
    return mat

#endregion

UV_MAP = EnumProperty(name='UV map', default='AUTO', items=[
    ('AUTO', 'New if needed', 'Keep the UV map unless it has none or it reaches outside the square; from a high poly, also when its faces overlap'),
    ('KEEP', 'Keep', 'Bake onto the UV map as it is'),
    ('NEW', 'New', 'Unwrap again (Smart UV Project) and bake onto that')])


class BLENDSHI_OT_bake_textures(bpy.types.Operator):
    bl_idname = 'blendshi.bake_textures'; bl_label = 'Bake textures'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Bakes each selected piece\'s materials (procedural nodes, colour ramps, bump, metal, several materials) into one colour '
                      'image, one metal map and one normal map, packed into this file, and gives the piece one material with them, which '
                      'Export to Kenshi reads. The old materials stay in the file. Takes a while: Cycles renders it')
    size: EnumProperty(name='Size', default='2048', items=[(s, s, f'{s} x {s} pixels') for s in SIZES])
    normals: BoolProperty(name='Normal map', default=True, description='Also bake the bump and normals into a normal map')
    uvs: UV_MAP

    def invoke(self, context, event): return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        obs = [o for o in context.selected_objects if o.type == 'MESH' and o.name != 'Body']
        if not obs: self.report({'ERROR'}, 'Select the pieces to bake (meshes, not the Body)'); return {'CANCELLED'}
        done = []
        for ob in obs:
            try: bake(ob, int(self.size), self.normals, uvs=self.uvs)
            except (ValueError, RuntimeError) as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
            done.append(ob.name)
        self.report({'INFO'}, f'Baked {", ".join(done)}: save the file to keep the images')
        return {'FINISHED'}


class BLENDSHI_OT_bake_from_high(bpy.types.Operator):
    bl_idname = 'blendshi.bake_from_high'; bl_label = 'Bake from high poly'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Bakes the other selected models (a high poly) onto the active one (its low poly): their colour, metal and the shape of '
                      'their surface, as one colour image, metal map and normal map on the low poly\'s UVs, packed into this file, in one '
                      'material that Export to Kenshi reads. Select the high poly, then the low poly. The high poly is hidden after')
    size: EnumProperty(name='Size', default='2048', items=[(s, s, f'{s} x {s} pixels') for s in SIZES])
    reach: FloatProperty(name='Reach (m)', default=0.02, min=0.0005, max=0.5, precision=3,
        description='How far the high poly\'s surface may lie from the low poly\'s. Larger finds more, but a thin plate can take its far side')
    uvs: UV_MAP

    def invoke(self, context, event): return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        ob = context.active_object
        if not ob or ob.type != 'MESH' or ob.name == 'Body': self.report({'ERROR'}, 'Make the low poly active (a mesh, not the Body)'); return {'CANCELLED'}
        high = [o for o in context.selected_objects if o != ob and o.type == 'MESH' and o.name != 'Body']
        if not high: self.report({'ERROR'}, 'Select the high poly too, then the low poly last'); return {'CANCELLED'}
        try: bake(ob, int(self.size), sources=high, reach=self.reach, uvs=self.uvs, log=lambda line: self.report({'INFO'}, line))
        except (ValueError, RuntimeError) as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        self.report({'INFO'}, 'Save the file to keep the images')
        return {'FINISHED'}


CLASSES = (BLENDSHI_OT_bake_textures, BLENDSHI_OT_bake_from_high)

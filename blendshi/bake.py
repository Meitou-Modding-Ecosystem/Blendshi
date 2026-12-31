# Bake textures: a piece's materials, however they are built (procedural nodes, colour ramps, bump, several materials), baked with Cycles onto
# its UVs as one colour image and one normal map, packed into the .blend, and given to the piece as a single plain material that Export to
# Kenshi reads. Export takes only image textures wired straight into the material, and only a piece's first material.
import os
import bpy
from bpy.props import BoolProperty, EnumProperty

SIZES = ('512', '1024', '2048', '4096')


def missing_images(ob):
    """The names of the images the piece's materials read whose files are gone (Blender would bake them as magenta)."""
    out = []
    for s in ob.material_slots:
        m = s.material
        if not (m and m.use_nodes): continue
        for n in m.node_tree.nodes:
            im = n.image if n.type == 'TEX_IMAGE' else None
            if im and im.source == 'FILE' and not im.packed_file and not os.path.isfile(bpy.path.abspath(im.filepath, library=im.library)) \
                    and im.name not in out:
                out.append(im.name)
    return out


def _principled(m):
    return next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m and m.use_nodes else None


def bake(ob, size=2048, normals=True, margin=16, samples=4):
    """Bakes the piece's look onto new images and gives it one material using them; returns that material. The old materials keep a fake user,
    so they stay in the file. Raises ValueError for a piece it can't bake."""
    if ob.type != 'MESH': raise ValueError(f'{ob.name} is not a mesh')
    if not ob.data.uv_layers: raise ValueError(f'{ob.name} has no UV map: unwrap it first (UV > Smart UV Project)')
    old = [s.material for s in ob.material_slots]
    if not any(m and m.use_nodes for m in old): raise ValueError(f'{ob.name} has no node material to bake')
    if gone := missing_images(ob):
        raise ValueError(f'{ob.name}: missing image{"s" if len(gone) > 1 else ""} {", ".join(gone)}. Blender would bake '
                         f'{"them" if len(gone) > 1 else "it"} as magenta: find {"them" if len(gone) > 1 else "it"} with File > External Data > '
                         'Find Missing Files')
    scene, layer = bpy.context.scene, bpy.context.view_layer
    colour = bpy.data.images.new(f'{ob.name}_colour', size, size, alpha=False)
    normal = bpy.data.images.new(f'{ob.name}_normal', size, size, alpha=False) if normals else None
    if normal: normal.colorspace_settings.name = 'Non-Color'
    added, actives = [], {}
    unique = {m for m in old if m and m.use_nodes}
    for m in unique:
        actives[m] = m.node_tree.nodes.active
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = colour; m.node_tree.nodes.active = n; added.append((m, n))
    kept = dict(engine=scene.render.engine, selected=[o for o in layer.objects if o.select_get()], active=layer.objects.active,
                mode=ob.mode)
    cy = scene.cycles; kept.update(samples=cy.samples, device=cy.device)
    try:
        if ob.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
        hidden = ob.hide_get(); ob.hide_set(False)
        for o in layer.objects: o.select_set(o == ob)
        layer.objects.active = ob
        scene.render.engine = 'CYCLES'; cy.samples = samples; cy.device = 'CPU'
        b = scene.render.bake
        b.use_selected_to_active = False; b.target = 'IMAGE_TEXTURES'; b.margin = margin; b.use_clear = True
        bpy.ops.object.bake(type='DIFFUSE', pass_filter={'COLOR'}, margin=margin, use_clear=True)
        if normal:
            for _, n in added: n.image = normal
            bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', margin=margin, use_clear=True)
        ob.hide_set(hidden)
    finally:
        for m, n in added: m.node_tree.nodes.remove(n)
        for m, a in actives.items():
            if a and a.name in m.node_tree.nodes: m.node_tree.nodes.active = a
        scene.render.engine = kept['engine']; cy.samples = kept['samples']; cy.device = kept['device']
        for o in layer.objects: o.select_set(o in kept['selected'])
        layer.objects.active = kept['active']
    for im in (colour, normal):
        if im: im.pack()
    first = next((m for m in old if m and m.use_nodes), None)
    mat = bpy.data.materials.new(f'{ob.name} baked'); mat.use_nodes = True
    t = mat.node_tree; p = _principled(mat)
    src = _principled(first)
    for k in ('Roughness', 'Metallic'):
        if src and not src.inputs[k].is_linked: p.inputs[k].default_value = src.inputs[k].default_value
    c = t.nodes.new('ShaderNodeTexImage'); c.image = colour; c.location = (-500, 300)
    t.links.new(c.outputs['Color'], p.inputs['Base Color'])
    if normal:
        n = t.nodes.new('ShaderNodeTexImage'); n.image = normal; n.location = (-500, -100)
        nm = t.nodes.new('ShaderNodeNormalMap'); nm.location = (-200, -100)
        t.links.new(n.outputs['Color'], nm.inputs['Color']); t.links.new(nm.outputs['Normal'], p.inputs['Normal'])
    for m in old:
        if m: m.use_fake_user = True
    ob.data.materials.clear(); ob.data.materials.append(mat)
    return mat


class BLENDSHI_OT_bake_textures(bpy.types.Operator):
    bl_idname = 'blendshi.bake_textures'; bl_label = 'Bake textures'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Bakes each selected piece\'s materials (procedural nodes, colour ramps, bump, several materials) onto its UVs as one '
                      'colour image and one normal map, packed into this file, and gives the piece one material with them, which Export to '
                      'Kenshi reads. The old materials stay in the file. Takes a while: Cycles renders it')
    size: EnumProperty(name='Size', default='2048', items=[(s, s, f'{s} x {s} pixels') for s in SIZES])
    normals: BoolProperty(name='Normal map', default=True, description='Also bake the bump and normals into a normal map')

    def invoke(self, context, event): return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        obs = [o for o in context.selected_objects if o.type == 'MESH' and o.name != 'Body']
        if not obs: self.report({'ERROR'}, 'Select the pieces to bake (meshes, not the Body)'); return {'CANCELLED'}
        done = []
        for ob in obs:
            try: bake(ob, int(self.size), self.normals)
            except (ValueError, RuntimeError) as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
            done.append(ob.name)
        self.report({'INFO'}, f'Baked {", ".join(done)}: save the file to keep the images')
        return {'FINISHED'}


CLASSES = (BLENDSHI_OT_bake_textures,)

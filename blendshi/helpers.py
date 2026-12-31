# Model fixes for the Kenshi tab, for a model before it is bound: a skirt copied to the back, sleeves raised onto the T-posed arm line, a
# metal map painted where the colour map is plate, and a T-posed cuirass split into a chest and rigid arm parts. Each works on the active
# mesh in place (Ctrl+Z undoes it), in world space: the man faces -Y, metres.
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
from bpy.props import BoolProperty, FloatProperty
from . import bind


def _active_mesh(op, context):
    ob = context.active_object
    if not ob or ob.type != 'MESH' or ob.name == 'Body': op.report({'ERROR'}, 'Select the model (a mesh, not the Body)'); return None
    if ob.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    return ob


class BLENDSHI_OT_mirror_skirt(bpy.types.Operator):
    bl_idname = 'blendshi.mirror_skirt'; bl_label = 'Copy front skirt to the back'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('For a model with a skirt only at the front (a generated model\'s back left open below the belt): the faces below the '
                      'height and ahead of the line are copied, mirrored front to back, facing out')
    below: FloatProperty(name='Below (m)', default=0.97, description='Faces whose middle lies below this height are the skirt')
    ahead: FloatProperty(name='Ahead of (m)', default=-0.03, description='Faces whose middle lies ahead of this (the man faces -Y) are its front')

    def execute(self, context):
        ob = _active_mesh(self, context)
        if not ob: return {'CANCELLED'}
        W = ob.matrix_world; Wi = W.inverted()
        bm = bmesh.new(); bm.from_mesh(ob.data)
        front = [f for f in bm.faces if (c := W @ f.calc_center_median()).z < self.below and c.y < self.ahead]
        new = bmesh.ops.duplicate(bm, geom=front)['geom']
        for v in (e for e in new if isinstance(e, bmesh.types.BMVert)):
            p = W @ v.co; p.y = -p.y; v.co = Wi @ p
        faces = [e for e in new if isinstance(e, bmesh.types.BMFace)]
        bmesh.ops.reverse_faces(bm, faces=faces)
        bm.to_mesh(ob.data); bm.free(); ob.data.update()
        self.report({'INFO'}, f'Copied {len(faces)} faces'); return {'FINISHED'}


class BLENDSHI_OT_raise_sleeves(bpy.types.Operator):
    bl_idname = 'blendshi.raise_sleeves'; bl_label = 'Raise sleeves'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Moves a T-posed model\'s sleeves onto the man\'s T-posed arm line: what lies farther out than From (not at all) to To '
                      '(fully) is raised and moved back, smoothly between')
    x0: FloatProperty(name='From (m)', default=0.31, min=0); x1: FloatProperty(name='To (m)', default=0.45, min=0)
    back: FloatProperty(name='Back (m)', default=0.10); up: FloatProperty(name='Up (m)', default=0.14)

    def execute(self, context):
        ob = _active_mesh(self, context)
        if not ob: return {'CANCELLED'}
        if self.x1 <= self.x0: self.report({'ERROR'}, 'To must lie farther out than From'); return {'CANCELLED'}
        W = ob.matrix_world; Wi = W.inverted()
        for v in ob.data.vertices:
            p = W @ v.co; f = min(max((abs(p.x) - self.x0) / (self.x1 - self.x0), 0), 1); f = f * f * (3 - 2 * f)
            v.co = Wi @ (p + Vector((0, self.back * f, self.up * f)))
        ob.data.update(); return {'FINISHED'}


def _image_into(socket):
    """The image texture node feeding a socket, through any nodes in between, or None."""
    node = socket.links[0].from_node if socket.is_linked else None
    while node and node.type != 'TEX_IMAGE':
        node = next((s.links[0].from_node for s in node.inputs if s.is_linked), None)
    return node


def metal_rule(colour):
    """How metal each pixel is (0 to 1) by its colour (n x 3, 0 to 1): plate is unsaturated and not dark."""
    mx, mn = colour.max(1), colour.min(1); sat = (mx - mn) / np.maximum(mx, 1e-3)
    s = lambda x, lo, hi: np.clip((x - lo) / (hi - lo), 0, 1)
    return s(0.35 - sat, 0, 0.12) * s(mx, 0.22, 0.4)


class BLENDSHI_OT_paint_metal(bpy.types.Operator):
    bl_idname = 'blendshi.paint_metal'; bl_label = 'Paint metal where plate'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('For a model whose metal map is empty or faint (dull in the game): paints metal where its colour map is plate, '
                      'unsaturated and not dark, keeping what is already metal. Makes a metal map if the material has none')

    def execute(self, context):
        ob = _active_mesh(self, context)
        if not ob or not ob.active_material or not ob.active_material.node_tree: self.report({'ERROR'}, 'The model has no material'); return {'CANCELLED'}
        nt = ob.active_material.node_tree
        bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        base = _image_into(bsdf.inputs['Base Color']) if bsdf else None
        if not base or not base.image: self.report({'ERROR'}, 'The material has no colour map'); return {'CANCELLED'}
        w, h = base.image.size
        colour = np.empty(w * h * 4, np.float32); base.image.pixels.foreach_get(colour); colour = colour.reshape(-1, 4)[:, :3]
        metal = metal_rule(colour)
        node = _image_into(bsdf.inputs['Metallic'])
        if node and node.image:
            im = node.image; channel = 2 if any(l.from_socket.name in ('Blue', 'B') for n in nt.nodes if n.type in ('SEPARATE_COLOR', 'SEPRGB')
                                                for o in n.outputs for l in o.links if l.to_socket == bsdf.inputs['Metallic']) else 0
            if im.size[:] != (w, h): im.scale(w, h)
        else:
            im = bpy.data.images.new(ob.active_material.name + ' metal', w, h); im.colorspace_settings.name = 'Non-Color'; channel = 2
            tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = im; sep = nt.nodes.new('ShaderNodeSeparateColor')
            nt.links.new(tex.outputs['Color'], sep.inputs[0]); nt.links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])
            px = np.zeros(w * h * 4, np.float32); px[3::4] = 1; im.pixels.foreach_set(px)
        px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(-1, 4)
        px[:, channel] = np.maximum(px[:, channel], metal)
        im.pixels.foreach_set(px.ravel()); im.update(); im.pack()
        self.report({'INFO'}, f'Painted metal on {(metal > 0.5).mean():.0%} of the colour map'); return {'FINISHED'}


class BLENDSHI_OT_split_arms(bpy.types.Operator):
    bl_idname = 'blendshi.split_arms'; bl_label = 'Split arms off a T-posed cuirass'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Cuts a T-posed cuirass into <name> chest, upper and fore: the arm parts turned down about the shoulder joint to the '
                      'man\'s hanging arms and centred on his forearm, to bind rigid on their bones (Bip01 L/R UpperArm, Forearm). Plates on a '
                      'rigid part can\'t bend or stretch as the arm moves; one skin tears between the arm and the trunk')
    chest: FloatProperty(name='Chest within (m)', default=0.34, min=0, description='What lies within this of the middle stays on the chest')
    below: FloatProperty(name='Chest below (m)', default=1.36, description='What lies below this height stays on the chest (side skirts, the sleeves\' tops)')
    hinges: BoolProperty(name='Drop shoulder hinges', default=False, description='Leave out what lies 0.24 to 0.40 m out above 1.61 m (a cuirass\'s shoulder hinges)')
    cuffs: BoolProperty(name='Centre by the cuffs', default=False,
        description='Centre each arm part on its bone by the rings at its two ends instead of by its bounds (a bracer with spikes on one side)')

    def execute(self, context):
        src = _active_mesh(self, context); ar = bind.skeleton(); body = bpy.data.objects.get('Body')
        if not src: return {'CANCELLED'}
        if not ar or not body: self.report({'ERROR'}, 'Build the rig first'); return {'CANCELLED'}
        head = lambda n: ar.matrix_world @ ar.data.bones[n].head_local
        SH, EL = head('Bip01 L UpperArm'), head('Bip01 L Forearm')
        gn = {g.index: g.name for g in body.vertex_groups}
        ps = [body.matrix_world @ v.co for v in body.data.vertices if v.co.x > 0 and sum(g.weight for g in v.groups if 'L Forearm' in gn[g.group]) > 0.7]
        fore_skin = Vector((sum(p.x for p in ps) / len(ps), sum(p.y for p in ps) / len(ps)))
        ELX = SH.x + (SH.z - EL.z)                                      # the elbow along the T-posed arm
        W = src.matrix_world.copy()
        def part(c):
            ax = abs(c.x)
            if self.hinges and 0.24 < ax < 0.40 and c.z > 1.61: return 'drop'
            if ax < self.chest or c.z < self.below: return 'chest'
            return 'upper' if ax < ELX + 0.015 else 'fore'
        made, shift = [], {}
        for name in ('chest', 'fore', 'upper'):
            o = src.copy(); o.data = src.data.copy(); o.name = f'{src.name} {name}'; context.collection.objects.link(o)
            o.data.transform(W); o.matrix_world = Matrix()
            bm = bmesh.new(); bm.from_mesh(o.data)
            keep = lambda f: part(f.calc_center_median()) == name or (name == 'fore' and ELX - 0.015 < abs(f.calc_center_median().x) < ELX + 0.015)
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep(f)], context='FACES')
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
            if name != 'chest':
                for v in bm.verts:
                    s = 1 if v.co.x > 0 else -1; dx = abs(v.co.x) - SH.x; dz = v.co.z - SH.z
                    v.co = Vector((s * (SH.x + dz), v.co.y, SH.z - dx))
                for s in (1, -1):
                    vs = [v for v in bm.verts if v.co.x * s > 0]
                    if not vs: continue
                    if self.cuffs:
                        z0 = min(v.co.z for v in vs); z1 = max(v.co.z for v in vs)
                        def ring(lo, hi):
                            r = [v.co for v in vs if lo <= v.co.z <= hi]; xs = sorted(c.x for c in r); ys = sorted(c.y for c in r); k = len(r) // 10
                            return Vector(((xs[k] + xs[-1 - k]) / 2, (ys[k] + ys[-1 - k]) / 2, 0))
                        lo, hi = ring(z0, z0 + 0.03), ring(z1 - 0.05, z1 - 0.02); axis = Vector((s * SH.x, SH.y, 0))
                        for v in vs: f = (v.co.z - z0) / max(z1 - z0, 1e-6); v.co += axis - (lo * (1 - f) + hi * f)
                        continue
                    cx = (min(v.co.x for v in vs) + max(v.co.x for v in vs)) / 2; cy = (min(v.co.y for v in vs) + max(v.co.y for v in vs)) / 2
                    d = shift.setdefault(s, Vector((s * fore_skin.x - cx, fore_skin.y - cy, 0)))   # the upper arm moved as much as the forearm
                    for v in vs: v.co += d
            bm.to_mesh(o.data); bm.free(); made.append(o)
        src.hide_set(True)
        for o in context.view_layer.objects: o.select_set(o in made)
        context.view_layer.objects.active = made[0]
        self.report({'INFO'}, f'Made {", ".join(o.name for o in made)}; {src.name} hidden'); return {'FINISHED'}


CLASSES = (BLENDSHI_OT_mirror_skirt, BLENDSHI_OT_raise_sleeves, BLENDSHI_OT_paint_metal, BLENDSHI_OT_split_arms)

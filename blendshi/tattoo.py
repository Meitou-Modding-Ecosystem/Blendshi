# Tattoos: a PNG laid on a mesh and painted into its texture, or written out for Meitoos (the tattoo mod) to lay on in the game. The image is
# a decal: a grid shrinkwrapped onto the mesh's surface, so it bends round an arm or a chest, placed by dragging it over the mesh. Applying it
# finds, for every texel of the mesh's colour texture, the point of the surface it colours and the decal's spot over that point, by the
# mesh's own UV map: the ink lands where the decal lies, whatever the layout. Kenshi's bodies are a flat front and back unwrap, so an image
# written for Meitoos is an ink layer over the body texture's layout.
import bpy, bmesh, json, math, os, re
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty, StringProperty
from bpy_extras import view3d_utils
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
from .helpers import _image_into

MEITOOS_URL = 'https://github.com/Meitou-Modding-Ecosystem/Meitoos'
"""Where Meitoos, the mod that lays tattoos on characters in the game, is found."""

GRID = 32
"""The decal's grid, faces a side: enough to bend round a forearm."""

LIFT = 0.004
"""How far the decal floats over the surface, a share of its size, always on the surface's outer side: it shows over the mesh without
hiding in it."""

REACH = 0.04
"""How far from the decal a point of the surface may lie and still take its ink, a share of its size: the far side of a limb lies farther."""

FACING = 0.2
"""The least the surface faces the decal's way (1 straight at it): a fold turned away from it takes no ink."""

GUTTER = 2
"""Texels the ink spreads past the UV islands' edges, so no seam shows when the texture is filtered."""

CURVE_MAX = math.radians(300)
"""The most a tattoo bends round: its width laid on an arc of this angle, so a wide one reaches from a side to the back and the front."""

BLENDS = [('MULTIPLY', 'Multiply', 'The skin times the ink: the skin\'s detail and tone show through it, as ink does'),
          ('OVER', 'Over', 'The ink laid over the skin as it is: for marks lighter than the skin, or paint')]


#region The mesh's texture

def colour_image(ob):
    """The image the mesh's first material takes its colour from, or None."""
    m = ob.active_material if ob and ob.type == 'MESH' else None
    if not m or not m.node_tree: return None
    for node in m.node_tree.nodes:
        if node.type == 'BSDF_PRINCIPLED':
            found = _image_into(node.inputs['Base Color'])
            if found and found.image: return found.image
    return next((n.image for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image and n.image.colorspace_settings.name != 'Non-Color'), None)


def _image_node(ob, image):
    return next(n for n in ob.active_material.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image == image)


def pixels(im):
    """The image's pixels, h x w x 4 float, rows bottom to top (as the UV map's v)."""
    w, h = im.size
    px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px)
    return px.reshape(h, w, 4)


def target_problem(ob):
    """Why the object can't take a tattoo, or None."""
    if not ob or ob.type != 'MESH': return 'Pick a mesh to put the tattoo on'
    if ob.get(DECAL): return 'That is a tattoo: pick the mesh under it'
    if not ob.data.uv_layers: return f'{ob.name} has no UV map'
    return None

#endregion


#region The decal

DECAL = 'blendshi_tattoo'
"""The custom property marking a decal object, holding its image's path."""

ASPECT, CURVE = 'blendshi_tattoo_aspect', 'blendshi_tattoo_curve'
"""The custom properties holding the decal's image's width over its height and its curve in radians."""

WRAP = 'Wrap onto the mesh'
"""The decal's shrinkwrap modifier."""


def decal_image(decal):
    return next(n.image for n in decal.active_material.node_tree.nodes if n.type == 'TEX_IMAGE')


def decals(objects):
    return [o for o in objects if o.type == 'MESH' and o.get(DECAL) and o.kenshi_tattoo_target]


def _grid(name, aspect):
    """A flat grid, `aspect` wide to 1 high, its UV map 0 to 1 over it."""
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=GRID, y_segments=GRID, size=1)
    xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    uv = bm.loops.layers.uv.new('UVMap')
    for v in bm.verts:
        u, t = (v.co.x - x0) / (x1 - x0), (v.co.y - y0) / (y1 - y0)
        v.co = Vector(((u - 0.5) * aspect, t - 0.5, 0))
    for f in bm.faces:
        for loop in f.loops: loop[uv].uv = (loop.vert.co.x / aspect + 0.5, loop.vert.co.y + 0.5)
    bm.to_mesh(me); bm.free()
    return me


def _material(image):
    m = bpy.data.materials.new('Tattoo ' + image.name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = image; tex.interpolation = 'Closest' if max(image.size) <= 64 else 'Linear'
    em = nt.nodes.new('ShaderNodeEmission'); clear = nt.nodes.new('ShaderNodeBsdfTransparent'); mix = nt.nodes.new('ShaderNodeMixShader')
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(tex.outputs['Color'], em.inputs['Color']); nt.links.new(tex.outputs['Alpha'], mix.inputs['Fac'])
    nt.links.new(clear.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2]); nt.links.new(mix.outputs[0], out.inputs['Surface'])
    if hasattr(m, 'surface_render_method'): m.surface_render_method = 'BLENDED'
    else: m.blend_method = 'BLEND'
    return m


def unmask(target):
    """Turns off the target's Mask modifiers shown in the viewport (Hide body as in game's, on after Build the rig), so a tattoo wraps onto
    the skin they hide and its ink reaches it. Returns how many it turned off."""
    masks = [m for m in target.modifiers if m.type == 'MASK' and m.show_viewport]
    for m in masks: m.show_viewport = False
    return len(masks)


def add(target, path, size=None):
    """A decal of the PNG at `path` for the target mesh, `size` high (a tenth of the mesh's largest side by default), its image's aspect."""
    image = bpy.data.images.load(path, check_existing=True)
    w, h = image.size
    if not w or not h: raise ValueError(f'Blender could not read {path}')
    name = os.path.splitext(os.path.basename(path))[0]
    ob = bpy.data.objects.new('Tattoo ' + name, _grid('Tattoo ' + name, w / h))
    ob.data.materials.append(_material(image))
    unmask(target)
    ob[DECAL] = path; ob[ASPECT] = w / h; ob.kenshi_tattoo_target = target
    side = size or max(target.dimensions) / 10 or 0.1
    ob.scale = (side, side, side)
    wrap = ob.modifiers.new(WRAP, 'SHRINKWRAP')
    wrap.target = target; wrap.wrap_method = 'PROJECT'
    wrap.use_negative_direction = True; wrap.use_positive_direction = True
    _wrap(ob)
    col = target.users_collection[0] if target.users_collection else bpy.context.scene.collection
    col.objects.link(ob)
    return ob


def _wrap(decal):
    """Sets how the decal is wrapped onto its mesh for its size and curve: a flat one straight along its look, a curved one along each
    point's own normal, reaching as far as its curve takes its sides from the mesh."""
    wrap = decal.modifiers.get(WRAP)
    if wrap is None: return
    curve = decal.get(CURVE, 0.0)
    # The modifier measures in the decal's own units, which its scale already makes its size: a limit or offset multiplied by the size
    # again reached only a fraction of it, and a tattoo over a chest's curve stayed flat, half inside the body.
    wrap.use_project_z = curve == 0
    wrap.wrap_mode = 'ABOVE_SURFACE'
    wrap.offset = LIFT
    wrap.project_limit = 0.5 + 0.5 * min(curve / math.pi, 1.0)


def bend(decal, curve):
    """Lays the decal's width on an arc of `curve` radians, bowed toward the mesh, so it wraps round a body before it is shrinkwrapped
    onto it: 0 is flat. The grid is remade from its UV map, so bending again never builds on an earlier bend. Transparent parts stay
    transparent: only the shape changes."""
    curve = max(0.0, min(float(curve), CURVE_MAX)); decal[CURVE] = curve
    me = decal.data; aspect = decal.get(ASPECT)
    if not aspect:
        w, h = decal_image(decal).size; aspect = decal[ASPECT] = w / h if w and h else 1.0
    uv = me.uv_layers.active.data
    flat = {}
    for loop in me.loops: flat[loop.vertex_index] = uv[loop.index].uv
    radius = aspect / curve if curve else 0.0
    for i, v in enumerate(me.vertices):
        u, t = flat[i]; x, y = (u - 0.5) * aspect, t - 0.5
        if radius: v.co = Vector((radius * math.sin(x / radius), y, -radius * (1 - math.cos(x / radius))))
        else: v.co = Vector((x, y, 0))
    me.update(); _wrap(decal)


def frame(point, normal, up):
    """The decal's matrix with its face on `point`, looking out along `normal`, its top toward `up` as far as the surface lets it."""
    z = Vector(normal).normalized()
    y = Vector(up) - z * Vector(up).dot(z)
    if y.length < 1e-6: y = z.orthogonal()
    y.normalize(); x = y.cross(z)
    m = Matrix((x, y, z)).transposed().to_4x4(); m.translation = point
    return m


def place(decal, point, normal, up=(0, 0, 1), turn=0.0, size=None):
    """Puts the decal on the surface at `point`, turned `turn` radians about the surface's normal, `size` high."""
    side = size or decal.scale.y
    m = frame(point, normal, up) @ Matrix.Rotation(turn, 4, 'Z')
    decal.matrix_world = m @ Matrix.Diagonal((side, side, side, 1))
    _wrap(decal)


def hit(context, target, coord):
    """(point, normal) where the view's ray through the region's `coord` meets the target in the world, or None."""
    region, rv3d = context.region, context.region_data
    origin = view3d_utils.region_2d_to_origin_3d(region, rv3d, coord)
    direction = view3d_utils.region_2d_to_vector_3d(region, rv3d, coord)
    ev = target.evaluated_get(context.evaluated_depsgraph_get())
    inv = ev.matrix_world.inverted()
    ok, loc, nor, _ = ev.ray_cast(inv @ origin, (inv.to_3x3() @ direction).normalized())
    if not ok: return None
    return ev.matrix_world @ loc, (inv.to_3x3().transposed() @ nor).normalized()


def mesh_under(context, coord):
    """The mesh the view's ray through `coord` meets first, or None."""
    region, rv3d = context.region, context.region_data
    origin = view3d_utils.region_2d_to_origin_3d(region, rv3d, coord)
    direction = view3d_utils.region_2d_to_vector_3d(region, rv3d, coord)
    ok, _, _, _, ob, _ = context.scene.ray_cast(context.evaluated_depsgraph_get(), origin, direction)
    return ob.original if ok and ob.type == 'MESH' and not ob.original.get(DECAL) else None

#endregion


#region Ink

def _triangles(ob, depsgraph):
    """The evaluated mesh's triangles: world corners (n x 3 x 3), world corner normals (n x 3 x 3) and UVs (n x 3 x 2)."""
    ev = ob.evaluated_get(depsgraph); me = ev.to_mesh()
    try:
        me.calc_loop_triangles()
        W = np.array(ev.matrix_world, np.float32); N = np.array(ev.matrix_world.inverted().transposed().to_3x3(), np.float32)
        co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]
        tl = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('loops', tl); tl = tl.reshape(-1, 3)
        tv = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', tv); tv = tv.reshape(-1, 3)
        uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get('uv', uv); uv = uv.reshape(-1, 2)
        ln = np.empty(len(me.loops) * 3, np.float32)
        me.corner_normals.foreach_get('vector', ln) if hasattr(me, 'corner_normals') else me.loops.foreach_get('normal', ln)
        ln = ln.reshape(-1, 3) @ N.T; ln /= np.maximum(np.linalg.norm(ln, axis=1, keepdims=True), 1e-9)
        return co[tv], ln[tl], uv[tl]
    finally: ev.to_mesh_clear()


def _texels(corners, normals, uvs, w, h, near):
    """Every texel the triangles cover whose surface point lies inside the box `near`: (x, y, world point, world normal), and the mask of all
    the texels the triangles cover."""
    covered = np.zeros((h, w), bool)
    xs, ys, ps, ns = [], [], [], []
    lo, hi = near
    for c, n, t in zip(corners, normals, uvs):
        px = t * (w, h) - 0.5
        x0, y0 = np.maximum(np.floor(px.min(0)).astype(int), 0); x1, y1 = np.minimum(np.ceil(px.max(0)).astype(int), (w - 1, h - 1))
        if x1 < x0 or y1 < y0: continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1)); gx, gy = gx.ravel(), gy.ravel()
        a, b, d = px; v0, v1 = b - a, d - a; den = v0[0] * v1[1] - v1[0] * v0[1]
        if abs(den) < 1e-12: continue
        rx, ry = gx - a[0], gy - a[1]
        l1 = (rx * v1[1] - v1[0] * ry) / den; l2 = (v0[0] * ry - rx * v0[1]) / den; l0 = 1 - l1 - l2
        inside = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if not inside.any(): continue
        gx, gy, l = gx[inside], gy[inside], np.stack([l0, l1, l2], 1)[inside]
        covered[gy, gx] = True
        if (c.max(0) < lo).any() or (c.min(0) > hi).any(): continue
        p = l @ c; keep = ((p >= lo) & (p <= hi)).all(1)
        if not keep.any(): continue
        xs.append(gx[keep]); ys.append(gy[keep]); ps.append(p[keep]); ns.append((l @ n)[keep])
    if not xs: return (np.zeros(0, int),) * 2 + (np.zeros((0, 3)),) * 2 + (covered,)
    return np.concatenate(xs), np.concatenate(ys), np.concatenate(ps), np.concatenate(ns), covered


def _sample(image, uv):
    """The image's colours (n x 4) at the UVs (n x 2), bilinear, clamped at its edges."""
    h, w = image.shape[:2]
    x = np.clip(uv[:, 0] * w - 0.5, 0, w - 1); y = np.clip(uv[:, 1] * h - 0.5, 0, h - 1)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int); x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    return (image[y0, x0] * (1 - fx) + image[y0, x1] * fx) * (1 - fy) + (image[y1, x0] * (1 - fx) + image[y1, x1] * fx) * fy


def _spread(ink, covered, steps=GUTTER):
    """The ink spread into the texels no triangle covers, `steps` texels past the islands' edges."""
    ink = ink.copy(); free = ~covered
    for _ in range(steps):
        has = ink[..., 3] > 0; grow = np.zeros_like(has); src = np.zeros_like(ink)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            moved = np.roll(np.roll(has, dy, 0), dx, 1); vals = np.roll(np.roll(ink, dy, 0), dx, 1)
            take = moved & free & ~has & ~grow; src[take] = vals[take]; grow |= take
        ink[grow] = src[grow]
    return ink


def ink(target, decal_objects, size, depsgraph=None):
    """The decals' ink over the target's texture layout: h x w x 4 float (colour, coverage), rows bottom to top. Later decals lie over
    earlier ones. The target's masks are off meanwhile, so skin Hide body hides takes its ink too."""
    masks = [m for m in target.modifiers if m.type == 'MASK' and m.show_viewport]
    for m in masks: m.show_viewport = False
    try: return _ink(target, decal_objects, size, depsgraph)
    finally:
        for m in masks: m.show_viewport = True


def _ink(target, decal_objects, size, depsgraph):
    """ink() with the target's masks off."""
    depsgraph = depsgraph or bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    w, h = size
    corners, normals, uvs = _triangles(target, depsgraph)
    out = np.zeros((h, w, 4), np.float32); covered = np.zeros((h, w), bool)
    for decal in decal_objects:
        image = pixels(decal_image(decal))
        dc, dn, duv = _triangles(decal, depsgraph)
        if not len(dc): continue
        side = min(decal.dimensions.x, decal.dimensions.y) or 1
        reach = side * REACH
        lo, hi = dc.reshape(-1, 3).min(0) - reach, dc.reshape(-1, 3).max(0) + reach
        xs, ys, ps, ns, cov = _texels(corners, normals, uvs, w, h, (lo, hi)); covered |= cov
        if not len(xs): continue
        tree = BVHTree.FromPolygons([tuple(map(float, p)) for p in dc.reshape(-1, 3)], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(dc))])
        face_n = np.cross(dc[:, 1] - dc[:, 0], dc[:, 2] - dc[:, 0]); face_n /= np.maximum(np.linalg.norm(face_n, axis=1, keepdims=True), 1e-12)
        got = np.zeros(len(xs), bool); at = np.zeros((len(xs), 2), np.float32)
        for i, (p, n) in enumerate(zip(ps, ns)):
            loc, _, f, dist = tree.find_nearest(Vector(p), reach)
            if loc is None or float(np.dot(n, face_n[f])) < FACING: continue
            a, b, c = (Vector(v) for v in dc[f]); ua, ub, uc = (Vector((*duv[f][k], 0)) for k in range(3))
            q = barycentric_transform(loc, a, b, c, ua, ub, uc)
            if not (-1e-3 <= q.x <= 1.001 and -1e-3 <= q.y <= 1.001): continue
            got[i] = True; at[i] = q.x, q.y
        if not got.any(): continue
        col = _sample(image, at[got]); x, y = xs[got], ys[got]
        a = col[:, 3:4]; old = out[y, x]
        rgb = col[:, :3] * a + old[:, :3] * old[:, 3:4] * (1 - a); cov_all = a + old[:, 3:4] * (1 - a)
        out[y, x, :3] = np.where(cov_all > 0, rgb / np.maximum(cov_all, 1e-9), 0); out[y, x, 3:] = cov_all
    return _spread(out, covered)


def blend(skin, layer, mode='MULTIPLY', strength=1.0):
    """The skin (h x w x 4) with the ink layer laid on it, as Meitoos lays it in the game; the skin's alpha kept."""
    a = layer[..., 3:4] * strength
    over = skin[..., :3] * layer[..., :3] if mode == 'MULTIPLY' else layer[..., :3]
    out = skin.copy(); out[..., :3] = skin[..., :3] * (1 - a) + over * a
    return out

#endregion


#region Writing it

def apply_to_texture(target, decal_objects, mode='MULTIPLY', strength=1.0, depsgraph=None):
    """Paints the decals into the target's colour texture: a copy of it named <image>_tattooed, packed into the file and put in its place in
    the material (the original stays in the file). Returns the image painted."""
    image = colour_image(target)
    if image is None: raise ValueError(f'{target.name} has no colour texture: give it one, or bake one with Bake textures')
    layer = ink(target, decal_objects, image.size, depsgraph)
    painted = blend(pixels(image), layer, mode, strength)
    if not image.name.endswith('_tattooed'):
        copy = bpy.data.images.new(image.name.rsplit('.', 1)[0] + '_tattooed', *image.size, alpha=True)
        copy.colorspace_settings.name = image.colorspace_settings.name; copy.alpha_mode = image.alpha_mode
        _image_node(target, image).image = copy; image = copy
    image.pixels.foreach_set(painted.ravel()); image.update(); image.pack()
    return image


def guess_area(image):
    return 'HEAD' if image is not None and 'head' in image.name.lower() else 'BODY'


def guess_sex(image):
    return 'FEMALE' if image is not None and 'female' in image.name.lower() else 'MALE'


def export_meitoos(target, decal_objects, folder, name, area='BODY', sex='MALE', mode='MULTIPLY', strength=1.0, size=None, depsgraph=None):
    """Writes <name>.png (the ink alone over the target's texture layout, transparent elsewhere) and <name>.json (how Meitoos lays it on) into
    the folder. Returns the two paths."""
    if not re.fullmatch(r'\w+', name): raise ValueError('Name: letters, digits and _ only')
    image = colour_image(target)
    size = size or (tuple(image.size) if image is not None else (2048, 2048))
    layer = ink(target, decal_objects, size, depsgraph)
    os.makedirs(folder, exist_ok=True)
    png, meta = os.path.join(folder, name + '.png'), os.path.join(folder, name + '.json')
    out = bpy.data.images.new(name + '_ink', *size, alpha=True)
    try:
        out.pixels.foreach_set(layer.ravel()); out.filepath_raw = png; out.file_format = 'PNG'; out.save()
    finally: bpy.data.images.remove(out)
    with open(meta, 'w', encoding='utf-8') as f:
        json.dump({'name': name, 'image': name + '.png', 'area': area.lower(), 'sex': sex.lower(), 'blend': mode.lower(),
                   'strength': round(float(strength), 3), 'size': list(size)}, f, indent=2)
        f.write('\n')
    return png, meta

#endregion


#region The Kenshi tab

class BLENDSHI_OT_tattoo_add(bpy.types.Operator):
    bl_idname = 'blendshi.tattoo_add'; bl_label = 'Add tattoo image'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Lays a PNG on the active mesh (or the mesh you drop it on) as a tattoo you drag into place: its transparent parts '
                      'stay skin. Then Apply to texture paints it in, or Export for Meitoos writes it for the tattoo mod')
    filepath: StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE'})
    filter_glob: StringProperty(default='*.png', options={'HIDDEN'})
    dropped: BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'})

    def invoke(self, context, event):
        self._coord = (event.mouse_region_x, event.mouse_region_y)
        if self.filepath:
            self.dropped = True; return self.execute(context)
        context.window_manager.fileselect_add(self); return {'RUNNING_MODAL'}

    def execute(self, context):
        coord = getattr(self, '_coord', None)
        in_view = context.area is not None and context.area.type == 'VIEW_3D' and context.region_data is not None
        target = mesh_under(context, coord) if self.dropped and coord and in_view else None
        active = context.active_object
        target = target or (active.kenshi_tattoo_target if active and active.get(DECAL) else active)
        problem = target_problem(target)
        if problem: self.report({'ERROR'}, problem); return {'CANCELLED'}
        masked = any(m.type == 'MASK' and m.show_viewport for m in target.modifiers)
        try: decal = add(target, bpy.path.abspath(self.filepath))
        except (RuntimeError, ValueError) as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        if masked: self.report({'INFO'}, f'Turned off Hide body\'s masks on {target.name}, so the tattoo reaches the skin they hid')
        spot = hit(context, target, coord) if self.dropped and coord and in_view else None
        if spot is None and in_view:
            r = context.region; spot = hit(context, target, (r.width / 2, r.height / 2))
        if spot is None:
            c = target.matrix_world @ (sum((Vector(b) for b in target.bound_box), Vector()) / 8)
            spot = (c + Vector((0, -target.dimensions.y / 2, 0)), Vector((0, -1, 0)))
        place(decal, *spot)
        for o in context.selected_objects: o.select_set(False)
        decal.select_set(True); context.view_layer.objects.active = decal
        if in_view: bpy.ops.blendshi.tattoo_place('INVOKE_DEFAULT')
        return {'FINISHED'}


class BLENDSHI_OT_tattoo_place(bpy.types.Operator):
    bl_idname = 'blendshi.tattoo_place'; bl_label = 'Place tattoo'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Drag the selected tattoo over its mesh: it follows the mouse on the surface. Wheel: size. Ctrl+wheel: turn. Alt+wheel: '
                      'curve. Click to put it down, right click or Esc to put it back')

    @classmethod
    def poll(cls, context):
        ob = context.active_object
        return ob is not None and ob.get(DECAL) is not None and context.area is not None and context.area.type == 'VIEW_3D'

    def invoke(self, context, event):
        self.decal = context.active_object; self.target = self.decal.kenshi_tattoo_target
        if not self.target: self.report({'ERROR'}, 'The tattoo\'s mesh is gone'); return {'CANCELLED'}
        self.start_curve = self.decal.get(CURVE, 0.0)
        self.start = self.decal.matrix_world.copy(); self.turn = 0.0; self.size = self.decal.scale.y
        self.spot = (self.decal.matrix_world.translation.copy(), (self.decal.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized())
        self.was_unselectable = self.target.hide_select; self.target.hide_select = True
        context.workspace.status_text_set('Move: over the mesh  |  Wheel: size  |  Ctrl+wheel: turn  |  Alt+wheel: curve  |  Click: put down  |  Right click, Esc: cancel')
        context.window_manager.modal_handler_add(self); return {'RUNNING_MODAL'}

    def _up(self, context):
        return context.region_data.view_rotation @ Vector((0, 1, 0))

    def _show(self, context):
        place(self.decal, *self.spot, up=self._up(context), turn=self.turn, size=self.size)

    def _end(self, context):
        self.target.hide_select = self.was_unselectable; context.workspace.status_text_set(None)

    def modal(self, context, event):
        if event.type == 'MOUSEMOVE':
            spot = hit(context, self.target, (event.mouse_region_x, event.mouse_region_y))
            if spot: self.spot = spot; self._show(context)
        elif event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
            step = 1 if event.type == 'WHEELUPMOUSE' else -1
            if event.alt: bend(self.decal, self.decal.get(CURVE, 0.0) + math.radians(10) * step)
            elif event.ctrl or event.shift: self.turn += math.radians(5) * step
            else: self.size *= 1.1 ** step
            self._show(context)
        elif event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            self._end(context); return {'FINISHED'}
        elif event.type in {'RIGHTMOUSE', 'ESC'} and event.value == 'PRESS':
            self.decal.matrix_world = self.start; bend(self.decal, self.start_curve); self._end(context); return {'CANCELLED'}
        else: return {'PASS_THROUGH'} if event.type in {'MIDDLEMOUSE', 'TRACKPADPAN', 'TRACKPADZOOM'} else {'RUNNING_MODAL'}
        return {'RUNNING_MODAL'}


def _chosen(op, context):
    """The selected tattoos and the one mesh they lie on, or (None, None) with the reason reported."""
    chosen = decals(context.selected_objects)
    if not chosen: op.report({'ERROR'}, 'Select the tattoos to use (Add tattoo image makes one)'); return None, None
    targets = {d.kenshi_tattoo_target for d in chosen}
    if len(targets) > 1: op.report({'ERROR'}, 'The selected tattoos lie on different meshes: do one mesh at a time'); return None, None
    return chosen, targets.pop()


class BLENDSHI_OT_tattoo_apply(bpy.types.Operator):
    bl_idname = 'blendshi.tattoo_apply'; bl_label = 'Apply to texture'; bl_options = {'REGISTER', 'UNDO'}
    bl_description = ('Paints the selected tattoos into their mesh\'s colour texture for good: a copy of the texture, <name>_tattooed, packed '
                      'into the file and put in the material in its place, so Export to Kenshi takes it')
    blend: EnumProperty(name='Blend', items=BLENDS, default='MULTIPLY')
    strength: FloatProperty(name='Strength', default=1.0, min=0.0, max=1.0, subtype='FACTOR', description='How dark the ink lies: 1 as the image is')
    keep: BoolProperty(name='Keep the tattoos', default=False, description='Off: the tattoo objects are removed once painted in')

    def execute(self, context):
        chosen, target = _chosen(self, context)
        if not chosen: return {'CANCELLED'}
        try: image = apply_to_texture(target, chosen, self.blend, self.strength)
        except ValueError as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        if not self.keep:
            for d in chosen: bpy.data.objects.remove(d)
        self.report({'INFO'}, f'Painted {len(chosen)} tattoo(s) into {image.name}'); return {'FINISHED'}


class BLENDSHI_OT_tattoo_export(bpy.types.Operator):
    bl_idname = 'blendshi.tattoo_export'; bl_label = 'Export for Meitoos'
    bl_description = ('Writes the selected tattoos as an asset for Meitoos, the tattoo mod: <name>.png, the ink alone over the mesh\'s texture '
                      'layout, and <name>.json, how the mod lays it on. The mesh\'s texture is left as it is')
    directory: StringProperty(subtype='DIR_PATH')
    filter_folder: BoolProperty(default=True, options={'HIDDEN'})
    name: StringProperty(name='Name', default='my_tattoo', description='The files\' name. Letters, digits and _')
    area: EnumProperty(name='Area', items=[('AUTO', 'From the texture', 'Head if the texture\'s name says head, else body'),
                                           ('BODY', 'Body', 'Over the body texture'), ('HEAD', 'Head', 'Over the head texture')])
    sex: EnumProperty(name='For', items=[('AUTO', 'From the texture', 'Women if the texture\'s name says female, else men'),
                                         ('MALE', 'Men', 'The male body\'s layout'), ('FEMALE', 'Women', 'The female body\'s layout')],
                      description='Men\'s and women\'s bodies have different texture layouts: make a tattoo on each')
    blend: EnumProperty(name='Blend', items=BLENDS, default='MULTIPLY')
    strength: FloatProperty(name='Strength', default=1.0, min=0.0, max=1.0, subtype='FACTOR')

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self); return {'RUNNING_MODAL'}

    def execute(self, context):
        chosen, target = _chosen(self, context)
        if not chosen: return {'CANCELLED'}
        image = colour_image(target)
        area = guess_area(image) if self.area == 'AUTO' else self.area
        sex = guess_sex(image) if self.sex == 'AUTO' else self.sex
        try: png, meta = export_meitoos(target, chosen, bpy.path.abspath(self.directory), self.name, area, sex, self.blend, self.strength)
        except ValueError as e: self.report({'ERROR'}, str(e)); return {'CANCELLED'}
        self.report({'INFO'}, f'Wrote {png} and {meta}'); return {'FINISHED'}


class BLENDSHI_FH_tattoo(bpy.types.FileHandler):
    bl_idname = 'BLENDSHI_FH_tattoo'; bl_label = 'Tattoo (Blendshi)'
    bl_import_operator = 'blendshi.tattoo_add'; bl_file_extensions = '.png'

    @classmethod
    def poll_drop(cls, context):
        return context.area is not None and context.area.type == 'VIEW_3D' and context.mode == 'OBJECT'


class BLENDSHI_PT_tattoo(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'; bl_category = 'Kenshi'; bl_label = 'Tattoos'; bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context): return context.mode == 'OBJECT'

    def draw(self, context):
        c = self.layout.column()
        c.operator('blendshi.tattoo_add', icon='IMAGE_DATA')
        c.label(text='Or drag a PNG from your files onto the mesh')
        c.operator('blendshi.tattoo_place', icon='ORIENTATION_NORMAL')
        ob = context.active_object
        if ob is not None and ob.get(DECAL) is not None:
            c.prop(ob, 'kenshi_tattoo_curve', slider=True)
        c.separator()
        c.operator('blendshi.tattoo_apply', icon='BRUSH_DATA')
        c.operator('blendshi.tattoo_export', icon='EXPORT')
        c.operator('wm.url_open', text='Meitoos, the tattoo mod', icon='URL').url = MEITOOS_URL


CLASSES = (BLENDSHI_OT_tattoo_add, BLENDSHI_OT_tattoo_place, BLENDSHI_OT_tattoo_apply, BLENDSHI_OT_tattoo_export, BLENDSHI_FH_tattoo)


def _get_curve(ob): return ob.get(CURVE, 0.0)


def _set_curve(ob, value):
    if ob.get(DECAL) is not None: bend(ob, value)


def register():
    bpy.types.Object.kenshi_tattoo_target = PointerProperty(type=bpy.types.Object, name='Tattoo on',
                                                            description='The mesh this tattoo lies on')
    bpy.types.Object.kenshi_tattoo_curve = FloatProperty(name='Curve', subtype='ANGLE', min=0.0, max=CURVE_MAX, get=_get_curve,
                                                         set=_set_curve, description='How far the tattoo bends round the body, as the '
                                                         'angle its width spans: 0 lies flat, more wraps a wide one from the side round to '
                                                         'the back and front')


def unregister():
    del bpy.types.Object.kenshi_tattoo_curve
    del bpy.types.Object.kenshi_tattoo_target

#endregion

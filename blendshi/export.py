# Writes each bound armour piece of a rig file, with its weights as painted: <folder>/<piece>.json (triangles in the game's units and the
# man's bind pose, each corner with its normal, texture coordinate and up to four bones) and <piece>.glb (the piece with its material as it is
# in the file, textures painted here included), which the conversion to the game's meshes reads. A piece is named as its object is. Positions
# are the mesh's own (the bind pose), whatever frame is showing, moved as the object was moved after it was bound. A piece's custom property
# 'hide body' (the region buttons) goes into its .json as written, for its item's `hide body`.
import bpy, json, os
from . import bind


def game(p): return [round(10 * p.x, 5), round(10 * p.z, 5), round(-10 * p.y, 5)]   # Blender metres -> the game's units and axes


def own_leg(bone, p, spans):
    """The bone, or its pair where a vertex below the crotch follows the other leg: the nearest skin to the inside of a greave can be that leg's,
    and the plate then stretches from leg to leg. A piece that hangs in front of both legs (custom property 'spans legs', a tabard) keeps both."""
    if spans or p.z > 0.8 or abs(p.x) < 0.002 or not any(n in bone for n in ('Thigh', 'Calf', 'Foot', 'Toe')): return bone
    return bone.replace(' R ', ' L ') if p.x > 0 else bone.replace(' L ', ' R ')


def vertex_weights(ob, place, spans):
    """Each vertex's bones as the game gets them: at most four, the jaw's on the head, one leg's below the crotch (own_leg), adding to 1; a
    vertex with none on Bip01 Spine1. Returns ({vertex index: [[bone, weight]]}, how many had none, how many were taken off the other leg)."""
    names = {g.index: g.name for g in ob.vertex_groups if not g.name.startswith('kenshi ')}
    weights, empty, moved = {}, 0, 0
    for v in ob.data.vertices:
        ws = sorted(((g.weight, names[g.group].replace('Jaw', 'Head')) for g in v.groups if g.weight > 0.001 and g.group in names), reverse=True)[:4]
        if not ws: empty += 1; ws = [(1.0, 'Bip01 Spine1')]
        own = {}
        for w, b in ws: b = own_leg(b, place @ v.co, spans); own[b] = own.get(b, 0) + w
        moved += set(own) != {b for _, b in ws}
        total = sum(own.values()); weights[v.index] = [[b, round(w / total, 4)] for b, w in own.items()]
    return weights, empty, moved


def pieces(): return [o for o in bpy.data.objects if o.type == 'MESH' and 'fit' in o]


def export(folder, only=None):
    """Writes the bound pieces (or those of `only`) into the folder; returns a line about each."""
    os.makedirs(folder, exist_ok=True)
    if bpy.context.object and bpy.context.object.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
    shown = {o: (o.hide_get(), o.select_get()) for o in bpy.context.view_layer.objects}
    active = bpy.context.view_layer.objects.active
    lines = []
    for ob in [o for o in pieces() if only is None or o in only]:
        me = ob.data; me.calc_loop_triangles()
        uv = me.uv_layers.active.data; cn = me.corner_normals
        place = bpy.data.objects[bind.SKELETON].matrix_world.inverted() @ ob.matrix_world; turn = place.to_3x3().inverted().transposed()
        spans = bool(ob.get('spans legs'))
        weights, empty, moved = vertex_weights(ob, place, spans)
        tris = []
        for t in me.loop_triangles:
            tri = []
            for li in t.loops:
                vi = me.loops[li].vertex_index; p = place @ me.vertices[vi].co; n = (turn @ cn[li].vector).normalized()
                tri.append({'p': game(p), 'n': [round(n.x, 4), round(n.z, 4), round(-n.y, 4)], 'uv': [round(uv[li].uv.x, 5), round(1 - uv[li].uv.y, 5)],
                            'w': weights[vi]})
            tris.append(tri)
        path = os.path.join(folder, ob.name + '.json')
        hides = ob.get('hide body')
        with open(path, 'w') as f:
            json.dump({'tris': tris, **({'spans legs': True} if spans else {}), **({'hide body': hides} if hides else {})}, f)
        lines.append(f'{ob.name}: {len(tris)} triangles' + (f', {empty} vertices with no weight put on Bip01 Spine1' if empty else '')
                     + (f', {moved} vertices taken off the other leg' if moved else '') + (f', hides {hides}' if hides else ''))
        ob.hide_set(False)
        for o in bpy.context.view_layer.objects: o.select_set(o == ob)
        bpy.ops.export_scene.gltf(filepath=os.path.join(folder, ob.name + '.glb'), export_format='GLB', use_selection=True, export_skins=False,
                                  export_animations=False, export_morph=False)
    for o, (hidden, selected) in shown.items(): o.hide_set(hidden); o.select_set(selected)
    bpy.context.view_layer.objects.active = active
    return lines

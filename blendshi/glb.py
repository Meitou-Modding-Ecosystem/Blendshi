# The look of a .glb model, as the conversion bakes it into the game's textures: the first material its triangles use (lowest index), with its
# factors and the encoded images of its base colour, metallic-roughness and normal textures.
import json, struct


def _read(path):
    d = open(path, 'rb').read()
    if d[:4] != b'glTF': raise ValueError(f'{path}: not a .glb')
    js, bin_ = None, b''
    p = 12
    while p < len(d):
        n, kind = struct.unpack_from('<II', d, p); chunk = d[p + 8:p + 8 + n]; p += 8 + n
        if kind == 0x4E4F534A: js = json.loads(chunk)
        elif kind == 0x004E4942: bin_ = chunk
    return js, bin_


def look(path):
    """{name, base_colour (linear RGBA), base_colour_image, metallic, roughness, metal_rough_image, normal_image, alpha_cutoff}."""
    js, bin_ = _read(path)
    used = set()
    scene = js.get('scenes', [{}])[js.get('scene', 0)] if js.get('scenes') else {'nodes': list(range(len(js.get('nodes', []))))}
    def visit(i):
        node = js['nodes'][i]
        if 'mesh' in node:
            for prim in js['meshes'][node['mesh']]['primitives']:
                if prim.get('mode', 4) in (4, 5, 6) and 'POSITION' in prim.get('attributes', {}): used.add(prim.get('material', -1))
        for c in node.get('children', []): visit(c)
    for i in scene.get('nodes', []): visit(i)
    if not used: raise ValueError(f'{path}: no triangles')
    first = min(used)
    out = {'name': '', 'base_colour': [1.0, 1.0, 1.0, 1.0], 'base_colour_image': None, 'metallic': 0.0, 'roughness': 1.0,
           'metal_rough_image': None, 'normal_image': None, 'alpha_cutoff': None}
    if first < 0: return out
    m = js['materials'][first]
    def image(ref):
        if not ref: return None
        tex = js['textures'][ref['index']]
        src = tex.get('source')
        if src is None: return None
        im = js['images'][src]
        if 'bufferView' not in im: return None
        bv = js['bufferViews'][im['bufferView']]
        return bin_[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']]
    pbr = m.get('pbrMetallicRoughness', {})
    out.update(name=m.get('name', ''), base_colour=pbr.get('baseColorFactor', [1.0, 1.0, 1.0, 1.0]), base_colour_image=image(pbr.get('baseColorTexture')),
               metallic=pbr.get('metallicFactor', 1.0),
               roughness=pbr.get('roughnessFactor', 1.0), metal_rough_image=image(pbr.get('metallicRoughnessTexture')),
               normal_image=image(m.get('normalTexture')))
    mode = m.get('alphaMode', 'OPAQUE')
    out['alpha_cutoff'] = m.get('alphaCutoff', 0.5) if mode == 'MASK' else 0.5 if mode == 'BLEND' else None
    return out


def write(path, js, bin_):
    """A .glb from its JSON and binary chunk (each padded to four bytes, as the format asks)."""
    text = json.dumps(js, separators=(',', ':')).encode('utf-8'); text += b' ' * (-len(text) % 4)
    data = bin_ + b'\0' * (-len(bin_) % 4)
    chunks = struct.pack('<II', len(text), 0x4E4F534A) + text + (struct.pack('<II', len(data), 0x004E4942) + data if data else b'')
    with open(path, 'wb') as f: f.write(b'glTF' + struct.pack('<II', 2, 12 + len(chunks)) + chunks)

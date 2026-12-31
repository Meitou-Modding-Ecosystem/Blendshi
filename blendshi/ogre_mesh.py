# Writes an Ogre binary mesh, [MeshSerializer_v1.8], as the game's worn items are stored: one submesh with its own vertices (position, normal,
# UV, tangent with handedness in w) and a triangle list, linked to a skeleton, each vertex with its bones.
import struct
import numpy as np

VERSION = '[MeshSerializer_v1.8]'
MATERIAL = 'StaticObject'
HEADER, MESH, SUBMESH, SUBMESH_OPERATION, GEOMETRY, VERTEX_DECLARATION, VERTEX_ELEMENT, VERTEX_BUFFER, VERTEX_BUFFER_DATA, \
    BONE_ASSIGNMENT, SKELETON_LINK, MESH_BOUNDS = 0x1000, 0x3000, 0x4000, 0x4010, 0x5000, 0x5100, 0x5110, 0x5200, 0x5210, 0x4100, 0x6000, 0x9000
FLOAT2, FLOAT3, FLOAT4, POSITION, NORMAL, TEXCOORD, TANGENT = 1, 2, 3, 1, 4, 7, 9


def _string(s): return (s + '\n').encode('utf-8')


def _chunk(cid, body): return struct.pack('<HI', cid, 6 + len(body)) + body


def tangents(positions, normals, uvs, indices):
    """Each vertex's tangent: the triangles' direction of increasing U made perpendicular to the normal (any perpendicular without one), w so
    that cross(tangent, normal) * w points along increasing V."""
    P, N, UV = (np.asarray(a, np.float64) for a in (positions, normals, uvs))
    t = np.asarray(indices).reshape(-1, 3)
    e1, e2 = P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]]
    d1, d2 = UV[t[:, 1]] - UV[t[:, 0]], UV[t[:, 2]] - UV[t[:, 0]]
    r = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    ok = np.abs(r) >= 1e-12; rr = np.where(ok, r, 1)[:, None]
    u = np.where(ok[:, None], (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / rr, 0)
    v = np.where(ok[:, None], (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / rr, 0)
    U, V = np.zeros_like(P), np.zeros_like(P)
    for k in range(3): np.add.at(U, t[:, k], u); np.add.at(V, t[:, k], v)
    T = U - N * (N * U).sum(1, keepdims=True)
    flat = (T * T).sum(1) < 1e-20
    other = np.where((np.abs(N[:, 1]) < 0.9)[:, None], [0.0, 1.0, 0.0], [1.0, 0.0, 0.0])
    T = np.where(flat[:, None], np.cross(other, N), T)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-30)
    w = np.where((np.cross(T, N) * V).sum(1) < 0, -1.0, 1.0)
    return np.concatenate([T, w[:, None]], 1)


def write(path, positions, normals, uvs, indices, skeleton=None, weights=None):
    """The mesh to the path; with a skeleton (its file name) each vertex's weights, a list of (bone handle, weight)."""
    P = np.asarray(positions, np.float32); N = np.asarray(normals, np.float32); UV = np.asarray(uvs, np.float32)
    T = tangents(positions, normals, uvs, indices).astype(np.float32)
    n = len(P); wide = n > 0xFFFF
    vertices = np.concatenate([P, N, UV, T], 1).astype('<f4').tobytes()
    element = lambda typ, sem, off: _chunk(VERTEX_ELEMENT, struct.pack('<5H', 0, typ, sem, off, 0))
    declaration = _chunk(VERTEX_DECLARATION, element(FLOAT3, POSITION, 0) + element(FLOAT3, NORMAL, 12) + element(FLOAT2, TEXCOORD, 24)
                         + element(FLOAT4, TANGENT, 32))
    buffer = _chunk(VERTEX_BUFFER, struct.pack('<2H', 0, 48) + _chunk(VERTEX_BUFFER_DATA, vertices))
    geometry = _chunk(GEOMETRY, struct.pack('<I', n) + declaration + buffer)
    idx = np.asarray(indices, '<u4' if wide else '<u2').tobytes()
    sub = _string(MATERIAL) + struct.pack('<?I?', False, len(indices), wide) + idx + geometry + _chunk(SUBMESH_OPERATION, struct.pack('<H', 4))
    if skeleton:
        sub += b''.join(_chunk(BONE_ASSIGNMENT, struct.pack('<IHf', v, b, w)) for v, ws in enumerate(weights) for b, w in ws if w > 0)
    lo, hi = P.min(0), P.max(0); radius = float(np.linalg.norm(P, axis=1).max())
    body = struct.pack('<?', bool(skeleton)) + _chunk(SUBMESH, sub)
    if skeleton: body += _chunk(SKELETON_LINK, _string(skeleton))
    body += _chunk(MESH_BOUNDS, struct.pack('<7f', *lo, *hi, radius))
    with open(path, 'wb') as f: f.write(struct.pack('<H', HEADER) + _string(VERSION) + _chunk(MESH, body))
    return lo, hi

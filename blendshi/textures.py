# The game's textures for worn armour from a model's glTF material: diffuse RGB colour and A gloss (here replaced by the metal mask, below);
# normal RGB tangent-space normal with green along increasing V; metalness. Images are h x w x 4 uint8 arrays, rows top to bottom.
import os, tempfile
import numpy as np

LEAST_UP = 0.4
"""The least a normal points out of the surface, 1 being straight out: generated models bake some into it at seams, which the game draws as
black specks."""


def decode(encoded):
    """A PNG or JPEG as h x w x 4 uint8, read with Blender's image loader."""
    import bpy
    fd, path = tempfile.mkstemp(suffix='.img'); os.write(fd, encoded); os.close(fd)
    try:
        im = bpy.data.images.load(path)
        w, h = im.size
        px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px)
        bpy.data.images.remove(im)
    finally: os.remove(path)
    return np.rint(px.reshape(h, w, 4)[::-1] * 255).astype(np.uint8)


def resized(image, w, h):
    """The image at w x h: each new pixel the average of the source pixels it covers, or the nearest one when enlarging."""
    H, W = image.shape[:2]
    if (W, H) == (w, h): return image
    def spans(n, N):
        a = np.arange(n) * N // n; b = np.maximum(a + 1, (np.arange(n) + 1) * N // n); return a, b
    (x0, x1), (y0, y1) = spans(w, W), spans(h, H)
    c = np.zeros((H + 1, W + 1, 4), np.int64); c[1:, 1:] = image.astype(np.int64).cumsum(0).cumsum(1)
    s = c[y1][:, x1] - c[y0][:, x1] - c[y1][:, x0] + c[y0][:, x0]
    n = ((y1 - y0)[:, None] * (x1 - x0)[None, :])[..., None]
    return ((s + n // 2) // n).astype(np.uint8)


def side(size, most):
    """The power of two nearest the size, at least 4 (a compressed block) and at most `most`."""
    s = 4
    while s < most and s * 3 // 2 < size: s *= 2
    return s


def _byte(v): return np.clip(np.round(np.asarray(v, np.float32) * 255), 0, 255).astype(np.uint8)


def _srgb(c): return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def bake(look, most):
    """(diffuse, normal, metal) for the look, none larger than `most` pixels a side."""
    colour, rough_metal, normal = (decode(look[k]) if look[k] else None for k in ('base_colour_image', 'metal_rough_image', 'normal_image'))
    def size(*images):
        return (side(max(i.shape[1] if i is not None else 4 for i in images), most), side(max(i.shape[0] if i is not None else 4 for i in images), most))
    w, h = size(colour, rough_metal)
    tint = np.array([_srgb(c) for c in look['base_colour'][:3]], np.float32)
    base = resized(colour, w, h)[..., :3] if colour is not None else np.full((h, w, 3), 255, np.uint8)
    rough = resized(rough_metal, w, h)[..., 1] if rough_metal is not None else np.full((h, w), 255, np.uint8)
    diffuse = np.empty((h, w, 4), np.uint8)
    diffuse[..., :3] = _byte(base / np.float32(255) * tint); diffuse[..., 3] = _byte(1 - rough / np.float32(255) * look['roughness'])
    cut = look['alpha_cutoff'] is not None
    w, h = size(normal, colour if cut else None)
    m = resized(normal, w, h) if normal is not None else None
    n = np.empty((h, w, 4), np.uint8)
    n[..., 0] = m[..., 0] if m is not None else 128
    n[..., 1] = 255 - (m[..., 1] if m is not None else 127)
    n[..., 2] = m[..., 2] if m is not None else 255
    n[..., 3] = _byte((resized(colour, w, h)[..., 3] if colour is not None else 255) / np.float32(255) * look['base_colour'][3]) if cut else 255
    v = n[..., :3].astype(np.float32) / np.float32(127.5) - 1
    low = v[..., 2] < LEAST_UP
    if low.any():
        along = v[..., :2]; length = np.linalg.norm(along, axis=-1, keepdims=True)
        flat = (length[..., 0] ** 2) <= 1e-6
        along = np.where(flat[..., None], 0, along / np.maximum(length, 1e-9) * np.sqrt(1 - LEAST_UP ** 2))
        fixed = np.concatenate([_byte(along * 0.5 + 0.5), _byte(np.where(flat, 1, LEAST_UP) * 0.5 + 0.5)[..., None]], -1)
        n[..., :3] = np.where(low[..., None], fixed, n[..., :3])
    w, h = size(rough_metal)
    metal_src = resized(rough_metal, w, h)[..., 2] if rough_metal is not None else np.full((h, w), 255, np.uint8)
    metal = np.empty((h, w, 4), np.uint8); metal[..., :3] = _byte(metal_src / np.float32(255) * look['metallic'])[..., None]; metal[..., 3] = 255
    return diffuse, n, metal


def metal_alpha(diffuse, metal):
    """The diffuse with its alpha saying where the model is metal: the game takes a worn plate item for metal where the diffuse alpha is above
    0.1, fully from 0.5."""
    NONE, ALL = 0.06, 0.5
    m = resized(metal, diffuse.shape[1], diffuse.shape[0])[..., 0]
    out = diffuse.copy(); out[..., 3] = np.round(255 * (NONE + m / np.float32(255) * (ALL - NONE))).astype(np.uint8)
    return out


def atlas(images):
    """The images side by side, each first made the size of the first."""
    h, w = images[0].shape[:2]
    return np.concatenate([resized(i, w, h) for i in images], 1)

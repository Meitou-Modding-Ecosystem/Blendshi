# Writes block-compressed DDS files with a full mip chain and the legacy header (FourCC DXT1 / DXT5), as the game's worn items' textures are
# stored: BC1 for opaque colour, BC3 where the alpha carries something (a diffuse's metal mask). A plain numpy encoder: each 4x4 block's colours
# fitted along their main axis, each pixel given the nearest of the four (alpha: eight) shades.
import struct
import numpy as np

HEADER_FLAGS = 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x80000      # CAPS, HEIGHT, WIDTH, PIXELFORMAT, MIPMAPCOUNT, LINEARSIZE
CAPS = 0x8 | 0x1000 | 0x400000                                   # COMPLEX, TEXTURE, MIPMAP


def mips(image):
    """The image (h x w x 4, uint8) and its smaller levels: level i is max(1, w >> i) by max(1, h >> i), down to the longest side's 1, each
    the average of the previous level's pixels it covers."""
    from .textures import resized
    h, w = image.shape[:2]
    levels = [image]
    for i in range(1, max(w, h).bit_length()):
        levels.append(resized(levels[-1], max(1, w >> i), max(1, h >> i)))
    return levels


def _blocks(image):
    """The image's 4x4 blocks as (rows, cols, 16, 4) floats, the edge repeated where a side is under 4."""
    h, w = image.shape[:2]
    H, W = max(4, (h + 3) // 4 * 4), max(4, (w + 3) // 4 * 4)
    if (H, W) != (h, w): image = image[np.minimum(np.arange(H), h - 1)][:, np.minimum(np.arange(W), w - 1)]
    b = image.reshape(H // 4, 4, W // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(H // 4, W // 4, 16, 4)
    return b.astype(np.float32)


def _565(c):
    c = np.clip(np.rint(c), 0, 255).astype(np.uint32)
    return ((c[..., 0] * 31 + 127) // 255 << 11) | ((c[..., 1] * 63 + 127) // 255 << 5) | ((c[..., 2] * 31 + 127) // 255)


def _rgb(v):
    r, g, b = (v >> 11) & 31, (v >> 5) & 63, v & 31
    return np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)], -1).astype(np.float32)


def _colour(px):
    """BC1 colour blocks (always four shades, c0 > c1) for blocks of RGB pixels (..., 16, 3): uint64 each."""
    mean = px.mean(-2, keepdims=True); d = px - mean
    cov = np.einsum('...ki,...kj->...ij', d, d)
    axis = np.ones(px.shape[:-2] + (3,), np.float32)
    for _ in range(8):
        axis = np.einsum('...ij,...j->...i', cov, axis)
        axis /= np.maximum(np.linalg.norm(axis, axis=-1, keepdims=True), 1e-9)
    t = np.einsum('...ki,...i->...k', d, axis)
    lo = mean[..., 0, :] + axis * t.min(-1, keepdims=True); hi = mean[..., 0, :] + axis * t.max(-1, keepdims=True)
    c0, c1 = _565(hi), _565(lo)
    swap = c0 < c1; c0, c1 = np.where(swap, c1, c0), np.where(swap, c0, c1)
    p0, p1 = _rgb(c0), _rgb(c1)
    palette = np.stack([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3], -2)
    idx = ((px[..., :, None, :] - palette[..., None, :, :]) ** 2).sum(-1).argmin(-1).astype(np.uint64)
    idx = np.where((c0 == c1)[..., None], 0, idx)
    bits = (idx << (2 * np.arange(16, dtype=np.uint64))).sum(-1, dtype=np.uint64)
    return c0.astype(np.uint64) | (c1.astype(np.uint64) << 16) | (bits << 32)


def _alpha(a):
    """BC3 alpha blocks (eight shades, a0 > a1) for blocks of alphas (..., 16): uint64 each."""
    a0, a1 = a.max(-1), a.min(-1)
    a0i, a1i = np.rint(a0).astype(np.uint64), np.rint(a1).astype(np.uint64)
    f0, f1 = a0i.astype(np.float32), a1i.astype(np.float32)
    shades = np.stack([f0, f1] + [((7 - k) * f0 + k * f1) / 7 for k in range(1, 7)], -1)
    idx = np.abs(a[..., :, None] - shades[..., None, :]).argmin(-1).astype(np.uint64)
    idx = np.where((a0i == a1i)[..., None], 0, idx)
    bits = (idx << (3 * np.arange(16, dtype=np.uint64))).sum(-1, dtype=np.uint64)
    return a0i | (a1i << 8) | (bits << 16)


def encode(image, bc3):
    b = _blocks(image)
    colour = _colour(b[..., :3])
    if not bc3: return colour.astype('<u8').tobytes()
    return np.stack([_alpha(b[..., 3]), colour], -1).astype('<u8').tobytes()


def write(image, path, bc3):
    """Compresses the image (h x w x 4 uint8, rows top to bottom) as BC3 (bc3) or BC1 with its mips and writes it."""
    levels = [encode(m, bc3) for m in mips(image)]
    h, w = image.shape[:2]
    head = b'DDS ' + struct.pack('<7I', 124, HEADER_FLAGS, h, w, len(levels[0]), 0, len(levels)) + bytes(44)
    head += struct.pack('<2I', 32, 0x4) + (b'DXT5' if bc3 else b'DXT1') + bytes(20) + struct.pack('<I', CAPS) + bytes(16)
    with open(path, 'wb') as f:
        f.write(head)
        for level in levels: f.write(level)


def decode(path):
    """A DDS this module wrote (DXT1 or DXT5), level 0 only, as h x w x 4 uint8: for the tests."""
    d = open(path, 'rb').read()
    h, w = struct.unpack_from('<2I', d, 12); bc3 = d[84:88] == b'DXT5'
    nb = ((h + 3) // 4) * ((w + 3) // 4); size = 16 if bc3 else 8
    raw = np.frombuffer(d, '<u8', nb * size // 8, 128).reshape(nb, size // 8)
    col = raw[:, -1]
    c0, c1 = (col & 0xFFFF).astype(np.uint32), ((col >> 16) & 0xFFFF).astype(np.uint32)
    p0, p1 = _rgb(c0), _rgb(c1)
    pal = np.stack([p0, p1, (2 * p0 + p1) / 3, (p0 + 2 * p1) / 3], 1)
    idx = ((col[:, None] >> (32 + 2 * np.arange(16, dtype=np.uint64))) & 3).astype(int)
    rgb = np.take_along_axis(pal, idx[..., None].repeat(3, -1), 1)
    if bc3:
        al = raw[:, 0]; a0, a1 = (al & 255).astype(np.float32), ((al >> 8) & 255).astype(np.float32)
        sh = np.stack([a0, a1] + [((7 - k) * a0 + k * a1) / 7 for k in range(1, 7)], 1)
        ai = ((al[:, None] >> (16 + 3 * np.arange(16, dtype=np.uint64))) & 7).astype(int)
        a = np.take_along_axis(sh, ai, 1)
    else: a = np.full((nb, 16), 255.0)
    px = np.concatenate([rgb, a[..., None]], -1).reshape((h + 3) // 4, (w + 3) // 4, 4, 4, 4).transpose(0, 2, 1, 3, 4)
    return np.rint(px.reshape((h + 3) // 4 * 4, (w + 3) // 4 * 4, 4)[:h, :w]).astype(np.uint8)

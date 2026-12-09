#!/usr/bin/env python3
"""Reader for the I3D model format (.psp.i3r, "I3D_BIN"), reconstructed from the game's loader
(fcn.08834034, 08831334, 08831474 and the per-type load handlers at 0x08902404) and from the
files in assets_raw. Little-endian throughout.

  0x00 "I3D_BIN\\0"; u16 version (1); u16 headerSize (0x10); u32 state (0 on disk)
  0x10 root node; every node is 16 bytes:
      u32 data      payload offset, relative to the root node (0x10); 0 = none
      u32 tag       bit 31: no handler; bits 30-24: type; bits 23-0: child count
      u32 children  offset of the child array (count x 16 bytes), relative to the root node
      u32 name      offset of a NUL-terminated name, relative to the root node
  Payload pointers are relative to the payload itself and are relocated by the game's load
  handler for the node type (RELOC below lists the u32 fields, and "array" entries whose
  elements are relocated too).

Root layout (the root always has 8 children, addressed by the game at fixed slots):
  [0] type 03  materials:  type 25 (material, named) -> 02 -> 26 (texture layer) -> 28/29/32/4a/49
  [1] type 35  (no payload)
  [2] type 03  shapes:     type 2d (shape, named)
       rigid:   2d -> [46 (no payload), 45 (bounding sphere) -> 37 (box), 02 -> 4b -> 02 -> 4d ...]
       skinned: 2d -> 46 (skin) -> 02 -> 4c (bone group) -> 02 -> 4d ...;  4d = draw (material)
       4d -> 02 -> 55 -> 02 -> 4f -> 02 -> 50 (vertex list) x n;  the 37 nodes are bounding boxes
  [3] type 02  DAG nodes:  one type 2a per node, payload = i16 parent index (-1 = root)
  [4] type 37  bounding box of the whole model (64 B, not a transform)
  [5] type 35
  [6] type 53
  [7] type 54  display-list buffer (runtime)
Root payload: +0x10 LOCAL matrices (4x4 f32 per DAG node, row-vector convention: the engine
computes positions as row vectors, v * M), +0x14 end pointer, +0x18 texture name array (u16
count +0x2c), +0x1c u16 id array and +0x20 name array (u16 count +0x2e): DAG node ids[i] is
called names[i]; +0x28 u16 DAG node count, +0x2a u16 name count.
Each DAG node has a type 03 child holding one type 59 per shape bound to it: {u32 pointer to a
u16 joint list (0 = rigid), u32 flags << 16 | shape index, u32 1}.

Usage:
  python -I i3d_tool.py tree     <i3r> [--depth N] [--words N]      node tree with payloads
  python -I i3d_tool.py hex      <i3r> <offset> <end>                words, floats and ASCII
  python -I i3d_tool.py survey   <assets_root>                       type census over every .i3r
  python -I i3d_tool.py gltf     <i3r> <out.glb> [--png-root DIR] [--scale S]   one model to GLB
  python -I i3d_tool.py gltf-all <assets_root> <png_root> <out_dir> [--filter S] [--scale S]
                                                                     every model + manifest.tsv
  python -I i3d_tool.py render   <glb> <out.png> [--yaw 0,45,90,180] [--size N] [--pitch D] [--textured]
                                                                             preview, rest pose

The GLB export: the DAG becomes the node hierarchy, skinned shapes become skinned meshes at the
scene root (joints = the DAG nodes named in the type 46 bone list, inverse bind matrices from
the type 46 array; one-bone groups get an identity bind because their vertices are in the bone's
space), rigid shapes become mesh nodes under the DAG node they are bound to (type 59) because
their vertices are in that node's space. Triangle winding is reversed (the files are clockwise
seen from the side the normals point to), more than four bone weights are cut to the four
heaviest, textures are the PNGs of the model's directory embedded in the GLB, and the root nodes
are turned so that the engine's y-down world becomes y-up (--y-down keeps it).
"""
import argparse
import collections
import json
import os
import struct
import sys
import time
import zlib

import numpy as np

ROOT = 0x10

# u32 fields of each payload that the load handler relocates (payload-relative pointers)
RELOC = {
    0x26: (0x14, 0x18),
    0x2d: (0,),
    0x33: (0,),
    0x34: (0x20, 0x24, 0x28),
    0x46: (0, 4, 8),
    0x49: (0,),
    0x4d: (0, 4, 8),
    0x50: (8, 0x10, 0x18),
    0x52: (0x10, 0x14, 0x18, 0x1c, 0x20),
    0x53: (0,),
    0x54: (0,),
    0x55: (0,),
    0x59: (0,),
}
# (pointer field, count field, count kind) arrays whose elements are relocated as well
RELOC_ARRAYS = {0x2d: ((0, 4, 'H'),), 0x46: ((8, 0x10, 'H'),), 0x4d: ((4, 0xe, 'B'),),
                0x52: ((0x18, 0x2c, 'H'), (0x20, 0x2e, 'H'))}


class Node(object):
    __slots__ = ('offset', 'data', 'type', 'nohandler', 'count', 'children', 'name', 'index', 'depth', 'child_nodes')

    def __init__(self, d, offset):
        data, tag, children, name = struct.unpack_from('<4I', d, offset)
        self.offset = offset
        self.data = ROOT + data if data else 0
        self.type = (tag >> 24) & 0x7f
        self.nohandler = bool(tag >> 31)
        self.count = tag & 0xffffff
        self.children = ROOT + children if children else 0
        self.name = ROOT + name if name else 0
        self.index = -1
        self.depth = 0


class Model(object):
    def __init__(self, path):
        self.path = path
        self.data = d = open(path, 'rb').read()
        if d[:8] != b'I3D_BIN\0':
            raise ValueError('%s: not an I3D_BIN file' % path)
        self.version, self.header_size, self.state = struct.unpack_from('<HHI', d, 8)
        self.nodes = []
        self.root = self._read(ROOT, 0)

    def _read(self, offset, depth):
        n = Node(self.data, offset)
        n.index = len(self.nodes)
        n.depth = depth
        self.nodes.append(n)
        n.child_nodes = [self._read(n.children + i * 16, depth + 1) for i in range(n.count)]
        return n

    def cstr(self, p):
        if not p or p >= len(self.data):
            return None
        e = self.data.find(b'\0', p)
        return self.data[p:e].decode('latin1') if e >= 0 else None

    def name(self, n):
        return self.cstr(n.name)

    def payload_end(self, n):
        """Extent of a payload: the next payload start or the end of the data section."""
        starts = sorted(m.data for m in self.nodes if m.data and m.data > n.data)
        return starts[0] if starts else len(self.data)

    def walk(self):
        stack = [self.root]
        while stack:
            n = stack.pop(0)
            yield n
            stack[:0] = n.child_nodes

    def root_payload(self):
        r = self.root
        d = self.data
        p = r.data
        w = struct.unpack_from('<12I', d, p)
        counts = struct.unpack_from('<4H', d, p + 0x28)
        tex = [p + v for v in struct.unpack_from('<%dI' % counts[2], d, p + w[6])] if counts[2] else []
        ids = struct.unpack_from('<%dH' % counts[3], d, p + w[7]) if counts[3] else ()
        names = [self.cstr(p + v) for v in struct.unpack_from('<%dI' % counts[3], d, p + w[8])] if counts[3] else []
        binds = [struct.unpack_from('<16f', d, p + w[4] + i * 64) for i in range(counts[0])] if counts[0] else []
        return {'textures': [self.cstr(t) for t in tex], 'ids': ids, 'names': names, 'binds': binds,
                'node_count': counts[0], 'tex_count': counts[2]}


def word_text(v, p, relocs):
    if v in relocs:
        return '%#x -> %#x' % (v, p + v)
    return '%#x' % v


def cmd_tree(args):
    m = Model(args.file)
    print('%s: %d bytes, version %d, %d nodes' % (args.file, len(m.data), m.version, len(m.nodes)))
    rp = m.root_payload()
    print('root: textures %s' % rp['textures'])
    print('root: node names %s' % list(zip(rp['ids'], rp['names'])))
    stack = [m.root]
    while stack:
        n = stack.pop(0)
        pad = '  ' * n.depth
        line = '%s#%d %s type %02x%s' % (pad, n.index, 'at %#06x' % n.offset, n.type, '(nohandler)' if n.nohandler else '')
        nm = m.name(n)
        if nm:
            line += ' %r' % nm
        if n.data:
            end = m.payload_end(n)
            line += ' payload %#x (%d bytes)' % (n.data, end - n.data)
        print(line)
        if n.data:
            relocs = set(RELOC.get(n.type, ()))
            words = min(args.words, (len(m.data) - n.data) // 4)
            for k in range(0, words, 4):
                row = struct.unpack_from('<%dI' % min(4, words - k), m.data, n.data + k)
                fl = struct.unpack_from('<%df' % min(4, words - k), m.data, n.data + k)
                print('%s    +%#05x: %s  %s' % (pad, k, '  '.join(word_text(v, n.data + k + i * 4, relocs) for i, v in enumerate(row)),
                                                 '  '.join('%7.4g' % f for f in fl)))
        if n.depth < args.depth:
            stack[:0] = n.child_nodes


def cmd_hex(args):
    d = open(args.file, 'rb').read()
    a, b = int(args.offset, 16), int(args.end, 16)
    for i in range(a, b, 16):
        row = d[i:i + 16]
        print('%06x: %s  %s  |%s|' % (i, ' '.join('%08x' % int.from_bytes(row[k:k + 4], 'little') for k in range(0, len(row), 4)),
                                     ' '.join('%7.3g' % struct.unpack('<f', row[k:k + 4])[0] for k in range(0, len(row), 4)),
                                     ''.join(chr(c) if 32 <= c < 127 else '.' for c in row)))


def cmd_survey(args):
    types = collections.Counter()
    files = collections.defaultdict(list)
    errors = collections.Counter()
    for dp, _, fns in os.walk(args.root):
        for fn in fns:
            if not fn.lower().endswith('.i3r'):
                continue
            p = os.path.join(dp, fn)
            try:
                m = Model(p)
            except Exception as ex:
                errors[type(ex).__name__] += 1
                continue
            for n in m.nodes:
                types[(n.type, n.nohandler, n.count > 0, bool(n.data))] += 1
                files[n.type].append(os.path.relpath(p, args.root))
    print('%d type signatures; errors %s' % (len(types), dict(errors)))
    print('type, nohandler, haschildren, haspayload: nodes, files')
    for (t, nh, hc, hd), c in sorted(types.items()):
        print('  %02x %-5s %-5s %-5s %8d %5d' % (t, nh, hc, hd, c, len(set(files[t]))))


# ---------------------------------------------------------------------- glTF export

def layout(fmt):
    """Vertex record layout of a type 50 list: (weight slots, weight words, UV words, colour words,
    normal words, frame count). Weights are u16 fixed point (1.0 = 0x8000), one per bone of the
    bone group around the list except its last bone, whose weight is 1 - sum(slots); UV 2 x f32;
    colour one RGBA8888 word; normal 3 x s8 (x, y, z); position 3 x f32. The frames are copies of
    the UV and colour data (UV animation keyframes)."""
    slots = (fmt >> 14) & 7
    return (slots, (slots + 2) // 2 if slots else 0, 2 if (fmt & 3) == 3 else 0,
            1 if (fmt >> 2) & 3 else 0, 1 if fmt & 0x20 else 0, ((fmt >> 18) & 7) + 1)


class VertexList(object):
    """A type 50 node: `count` vertex records of a triangle list (primitive 3) or strip (4)."""

    def __init__(self, d, node):
        h = struct.unpack_from('<10I', d, node.data)
        self.fmt, self.count = h[0], h[1]
        self.primitive = (h[9] >> 8) & 0xff
        slots, ww, tw, cw, nw, self.frames = layout(self.fmt)
        self.empty = not self.count
        if self.empty:
            return
        base = ww + tw + cw + nw + 3
        stride = h[5] // self.count
        if stride != base * self.frames or h[5] % self.count:
            raise ValueError('vertex list at %#x: stride %d, expected %d (fmt %#x)'
                             % (node.data, stride, base * self.frames, self.fmt))
        w = np.frombuffer(d, '<u4', self.count * stride, node.data + h[4]).reshape(self.count, self.frames, base)
        self.weights = w[:, :, :ww].copy().view('<u2').reshape(self.count, self.frames, -1)[:, :, :slots] if ww else None
        self.uv = w[:, :, ww:ww + tw].copy().view('<f4').reshape(self.count, self.frames, 2) if tw else None
        o = ww + tw
        self.colour = w[:, :, o:o + cw].copy().view('u1').reshape(self.count, self.frames, 4) if cw else None
        o += cw
        self.normal = w[:, :, o:o + nw].copy().view('i1').reshape(self.count, self.frames, 4)[:, :, :3] if nw else None
        self.position = w[:, 0, base - 3:].copy().view('<f4').reshape(self.count, 3)

    def triangles(self):
        """Vertex indices with glTF's counter-clockwise winding: the lists are stored clockwise seen
        from the side their normals point to. Strip triangles that reuse a vertex are dropped."""
        n = self.count
        if self.primitive == 3:
            return np.arange(n // 3 * 3).reshape(-1, 3)[:, [0, 2, 1]]
        if self.primitive != 4:
            raise ValueError('unknown primitive %d' % self.primitive)
        t = np.arange(max(0, n - 2))[:, None] + np.arange(3)[None, :]
        t[0::2, 1], t[0::2, 2] = t[0::2, 2].copy(), t[0::2, 1].copy()
        p = self.position[t.reshape(-1)].reshape(-1, 3, 3)
        return t[~((p[:, 0] == p[:, 1]).all(1) | (p[:, 1] == p[:, 2]).all(1) | (p[:, 0] == p[:, 2]).all(1))]


def under(node, *types):
    """Descendants of the given types below node, in document order."""
    out = []
    stack = list(node.child_nodes)
    while stack:
        n = stack.pop(0)
        if n.type in types:
            out.append(n)
        stack[:0] = n.child_nodes
    return out


def draws(shape):
    """(type 4d draw, bone group or None for rigid) of a shape, in document order."""
    out = []

    def rec(n, group):
        for c in n.child_nodes:
            if c.type == 0x4d and c.data:
                out.append((c, group))
            else:
                rec(c, c if c.type == 0x4c and c.data else group)
    rec(shape, None)
    return out


def draw_parts(t4d):
    """Vertex lists of a draw by part and copy: per type 55 part a list of its type 4f copies, each a
    list of type 50 vertex lists. A draw holds one or more parts (each with its own bounding box); the
    copies of a part carry the same geometry and differ only in vertex colours (UVs rarely), i.e.
    alternative display states such as a semi-transparent or black shadow version of the mesh, or a
    second texture layer. Copy 0 of every part is the mesh itself."""
    return [[[n for n in under(t4f, 0x50) if n.data] for t4f in under(t55, 0x4f)] for t55 in under(t4d, 0x55)]


def skeleton(m):
    """Per DAG node: parent index (-1 = root), LOCAL matrix, rest world matrix, name (by id)."""
    d, rp = m.data, m.root_payload()
    nodes = m.root.child_nodes[3].child_nodes if len(m.root.child_nodes) > 3 else []
    parents = [struct.unpack_from('<h', d, n.data)[0] if n.data else -1 for n in nodes]
    name_of = {}
    for i, nm in enumerate(rp['names']):
        if i < len(rp['ids']):
            name_of[rp['ids'][i]] = nm
    local, world = [], []
    for k, p in enumerate(parents):
        lk = np.array(rp['binds'][k], dtype=np.float64).reshape(4, 4) if k < len(rp['binds']) else np.eye(4)
        local.append(lk)
        world.append(lk if not 0 <= p < k else lk @ world[p])
    return parents, local, world, name_of


def skin_of(m, shape):
    """(type 46 node, bone names, inverse bind matrices as n x 4 x 4) of a skinned shape, else None."""
    d = m.data
    for t46 in (c for c in shape.child_nodes if c.type == 0x46 and c.data):
        w = struct.unpack_from('<8I', d, t46.data)
        n = w[4] & 0xffff
        names = [m.cstr(t46.data + q) for q in struct.unpack_from('<%dI' % n, d, t46.data + w[2])]
        mats = np.frombuffer(d, '<f4', n * 16, t46.data + w[0]).reshape(n, 4, 4).astype(np.float64)
        return t46, names, mats
    return None


def group_bones(m, g):
    """Bone indices (into the shape's skin bone list) of the weight slots of a type 4c bone group."""
    w = struct.unpack_from('<2I', m.data, g.data)
    return list(struct.unpack_from('<%dH' % (w[1] & 0xff), m.data, g.data + 8))


def material_info(m, t25):
    """Name, texture layers and colours of a type 25 material."""
    d = m.data
    layers = []
    for t26 in under(t25, 0x26):
        w = struct.unpack_from('<14I', d, t26.data)
        layers.append({'texture': m.cstr(t26.data + w[6]), 'uvSet': m.cstr(t26.data + w[5])})
    colours = [struct.unpack_from('<4f', d, c.data) for c in under(t25, 0x32) if c.data]
    name = m.name(t25) or ''
    return {'name': name, 'doubleSided': 'CullingOFF' in name, 'blend': 'sortOn' in name,
            'layers': layers, 'colours': colours}


class TextureLookup(object):
    """PNG bytes for the texture names of a model: <png_root>/<model dir>/<name>.png first, then the
    closest directory holding that file name (the models only store the base name)."""

    def __init__(self, png_root):
        self.root = os.path.abspath(png_root)
        self.cache = {}
        self.index = None

    def find(self, rel_dir, name):
        name = os.path.basename(name.replace('\\', '/'))
        path = os.path.join(self.root, rel_dir, name + '.png')
        if os.path.isfile(path):
            return path
        if self.index is None:
            self.index = {}
            for dp, _, fns in os.walk(self.root):
                for fn in fns:
                    if fn.lower().endswith('.png'):
                        self.index.setdefault(fn[:-4].lower(), []).append(
                            os.path.relpath(dp, self.root).replace(os.sep, '/'))
        dirs = self.index.get(name.lower())
        if not dirs:
            return None
        best = max(dirs, key=lambda r: (len(os.path.commonprefix([r, rel_dir])), r == rel_dir))
        return os.path.join(self.root, best, name + '.png')

    def png(self, rel_dir, name):
        """(PNG bytes or None, path relative to png_root or None)."""
        if not name:
            return None, None
        path = self.find(rel_dir, name)
        if path is None:
            return None, None
        if path not in self.cache:
            with open(path, 'rb') as fh:
                self.cache[path] = fh.read()
        return self.cache[path], os.path.relpath(path, self.root).replace(os.sep, '/')


class Gltf(object):
    """Collects accessors in one buffer and the glTF objects that refer to them."""

    COMPONENTS = {'float32': 5126, 'uint8': 5121, 'uint16': 5123, 'uint32': 5125}

    def __init__(self):
        self.bin = bytearray()
        self.views = []
        self.accessors = []
        self.textures = []
        self.image_views = []
        self.images = {}
        self.materials = {}
        self.material_list = []

    def _blob(self, data):
        self.bin += b'\0' * (-len(self.bin) % 4)
        self.views.append({'buffer': 0, 'byteOffset': len(self.bin), 'byteLength': len(data)})
        self.bin += data
        return len(self.views) - 1

    def accessor(self, arr, kind, normalized=False, bounds=False):
        arr = np.ascontiguousarray(arr)
        a = {'bufferView': self._blob(arr.tobytes()), 'componentType': self.COMPONENTS[arr.dtype.name],
             'count': len(arr), 'type': kind}
        if normalized:
            a['normalized'] = True
        if bounds:
            lo, hi = np.nanmin(arr, axis=0), np.nanmax(arr, axis=0)
            a['min'] = np.where(np.isfinite(lo), lo, 0).tolist()
            a['max'] = np.where(np.isfinite(hi), hi, 0).tolist()
        self.accessors.append(a)
        return len(self.accessors) - 1

    def texture(self, png):
        """Index of the texture holding these PNG bytes (None without an image)."""
        if png is None:
            return None
        if png not in self.images:
            self.images[png] = len(self.textures)
            self.image_views.append(self._blob(png))
            self.textures.append({'source': self.images[png]})
        return self.images[png]

    def material(self, info, png, source):
        key = (info['name'], tuple((l['texture'], l['uvSet']) for l in info['layers']), tuple(info['colours']))
        if key not in self.materials:
            pbr = {'metallicFactor': 0.0, 'roughnessFactor': 1.0}
            tex = self.texture(png)
            if tex is not None:
                pbr['baseColorTexture'] = {'index': tex}
            self.materials[key] = len(self.material_list)
            self.material_list.append({
                'name': info['name'], 'doubleSided': info['doubleSided'],
                'alphaMode': 'BLEND' if info['blend'] else 'OPAQUE', 'pbrMetallicRoughness': pbr,
                'extras': {'i3d': {'layers': info['layers'], 'colours': info['colours'],
                                   'textureSource': source}}})
        return self.materials[key]

    def document(self, nodes, meshes, skins, scene_nodes, extras):
        doc = {'asset': {'version': '2.0', 'generator': 'i3d_tool.py'}, 'extras': extras, 'scene': 0,
               'scenes': [{'nodes': scene_nodes}], 'nodes': nodes, 'meshes': meshes,
               'materials': self.material_list, 'textures': self.textures,
               'images': [{'bufferView': v, 'mimeType': 'image/png'} for v in self.image_views],
               'accessors': self.accessors, 'bufferViews': self.views,
               'buffers': [{'byteLength': len(self.bin)}]}
        if skins:
            doc['skins'] = skins
        return doc


def top_weights(weights, bones, dtype):
    """JOINTS_0/WEIGHTS_0 of a weighted list: the bone group maps slot s to bone bones[s]. Keep the
    four heaviest weights (glTF and Unity stop at four) and renormalize them."""
    n, slots = weights.shape
    k = min(4, slots)
    idx = np.argpartition(-weights, k - 1, axis=1)[:, :k] if k < slots else np.tile(np.arange(k), (n, 1))
    w = np.take_along_axis(weights, idx, axis=1)
    s = w.sum(1, keepdims=True)
    w = np.where(s > 0, w / np.where(s > 0, s, 1.0), 0.0)
    joints, out = np.zeros((n, 4), dtype), np.zeros((n, 4), np.float32)
    joints[:, :k] = np.asarray(bones, dtype=np.int64)[idx]
    out[:, :k] = w
    return joints, out


def records(L, bones, dtype):
    """Attributes of one vertex list: position (f32), normal (f32) or None, uv (frames, n, 2) or
    None, colour (frames, n, 4) u8 or None, joints/weights (n, 4) or None for a rigid list.
    A bone group of n bones has n - 1 weight slots: the last bone's weight is 1 - sum(slots)."""
    joints = weights = None
    if L.weights is not None:
        if bones is None or len(bones) != L.weights.shape[2] + 1:
            raise ValueError('weighted vertices (%d slots) in a bone group of %d bones (expected slots + 1)'
                             % (L.weights.shape[2], len(bones)))
        w = L.weights[:, 0, :].astype(np.float64) / 0x8000
        joints, weights = top_weights(np.c_[w, 1.0 - w.sum(1)], bones, dtype)
    elif bones is not None:  # one-bone group: every vertex follows that bone
        joints, weights = np.full((L.count, 4), bones[0], dtype), np.zeros((L.count, 4), np.float32)
        weights[:, 0] = 1.0
    return {'position': L.position, 'uv': L.uv, 'colour': L.colour, 'joints': joints, 'weights': weights,
            'normal': L.normal[:, 0, :].astype(np.float32) / 127.0 if L.normal is not None else None}


def scaled(mat, scale):
    """A row-vector matrix with its translation (row 3) multiplied by scale."""
    mat = mat.copy()
    mat[3, :3] *= scale
    return [float(v) for v in mat.flatten()]


Y_UP = np.diag([-1.0, -1.0, 1.0, 1.0])  # the engine's world is y-down with x mirrored


def export_model(m, tex, rel_dir, scale=1.0, y_up=True, all_variants=False):
    """glTF document and binary buffer of one model. The DAG becomes the node hierarchy (the LOCAL
    matrices are row-vector v * M and go into glTF's column-major `matrix` as they are). Skinned
    shapes become skinned meshes at the scene root: weighted bone groups (type 4c, n bones) carry
    vertices in the model space with the type 46 inverse bind matrices, one-bone groups carry them
    in the bone's own space (identity bind). Rigid shapes and their vertices live in the space of
    the DAG node they are bound to (type 59), so they become mesh nodes under it without a matrix.
    With y_up the root nodes are turned by 180 degrees so that the engine's y-down world (the
    root's matrix in every file) becomes the models' own y-up space. A draw may hold several parts
    and each part several copies of its vertex lists (same geometry, other vertex colours or UVs);
    copy 0 of every part is the mesh, the other copies are exported only when all_variants is set and
    then become meshes named '<shape>#<n>'. Returns (doc, bin, stats, warnings)."""
    d, rp = m.data, m.root_payload()
    g = Gltf()
    parents, local, world, name_of = skeleton(m)
    n_nodes = len(parents)
    flip = Y_UP if y_up else np.eye(4)
    by_name = {}
    for k in range(n_nodes):
        by_name.setdefault(name_of.get(k), k)
    nodes, scene = [], []
    for k in range(n_nodes):
        nd = {'name': name_of.get(k, 'node%d' % k)}
        mat = local[k] @ flip if not 0 <= parents[k] < n_nodes else local[k]
        if not np.allclose(mat, np.eye(4)):
            nd['matrix'] = scaled(mat, scale)
        nodes.append(nd)
    for k, p in enumerate(parents):
        if 0 <= p < n_nodes:
            nodes[p].setdefault('children', []).append(k)
        else:
            scene.append(k)

    kids = m.root.child_nodes
    mats = [material_info(m, t) for t in kids[0].child_nodes] if len(kids) > 0 else []
    shapes = kids[2].child_nodes if len(kids) > 2 else []
    binds = collections.defaultdict(list)  # shape index -> [(DAG node, flags)]
    for k, dn in enumerate(kids[3].child_nodes if len(kids) > 3 else []):
        for c in dn.child_nodes:
            if c.type == 0x03:
                for t59 in c.child_nodes:
                    if t59.type == 0x59 and t59.data:
                        w = struct.unpack_from('<3I', d, t59.data)
                        binds[w[1] & 0xffff].append((k, w[1] >> 16))

    meshes, skins, warnings = [], [], []
    stats = collections.Counter()

    def add_mesh(name, prims, extra):
        meshes.append({'name': name, 'primitives': prims, 'extras': {'i3d': {'draws': extra}}})
        return len(meshes) - 1

    def add_skin(name, joints, ibm):
        ib = np.tile(np.eye(4), (len(joints), 1, 1)) if ibm is None else ibm.copy()
        ib[:, 3, :3] *= scale
        roots = [j for j in joints if not 0 <= parents[j] < n_nodes or parents[j] not in joints]
        skins.append({'name': name, 'joints': joints, 'skeleton': roots[0] if roots else joints[0],
                      'inverseBindMatrices': g.accessor(ib.reshape(len(joints), 16).astype(np.float32), 'MAT4')})
        return len(skins) - 1

    def place(name, mesh, skin_index, si):
        """Skinned meshes sit at the scene root; a mesh without skin goes under the DAG nodes the
        shape is bound to (or to the scene root when the file binds it to none)."""
        if skin_index is not None:
            nodes.append({'name': name, 'mesh': mesh, 'skin': skin_index})
            scene.append(len(nodes) - 1)
            return
        for k, flags in binds.get(si, []) or [(None, 0)]:
            nd = {'name': name if k is None else '%s@%s' % (name, name_of.get(k, 'node%d' % k)), 'mesh': mesh}
            if k is None:
                scene.append(len(nodes))
            else:
                nodes[k].setdefault('children', []).append(len(nodes))
            nodes.append(nd)

    for si, shape in enumerate(shapes):
        sname = m.name(shape) or 'shape%d' % si
        skin = skin_of(m, shape)
        joint_idx = []
        if skin:
            for bn in skin[1]:
                if bn not in by_name:
                    raise ValueError('bone %r of shape %r is not a DAG node' % (bn, sname))
                joint_idx.append(by_name[bn])
        dtype = np.uint8 if len(joint_idx) < 256 else np.uint16
        prims, extra, local_prims, local_extra, local_bones = [], [], [], [], []
        weighted = False

        def emit(t4d, group, lists, variant, prims, extra, local_prims, local_extra, local_bones):
            """One draw of one variant into model-space (prims) and bone-space (local_prims) primitives."""
            mi = d[t4d.data + 0xc]
            info = mats[mi] if mi < len(mats) else {'name': 'material%d' % mi, 'doubleSided': False,
                                                     'blend': False, 'layers': [], 'colours': []}
            png = source = None
            if info['layers'] and info['layers'][0]['texture']:  # an empty name is a colour-only layer
                png, source = tex.png(rel_dir, info['layers'][0]['texture'])
                if png is None:
                    warnings.append('texture %r of material %r not found' % (info['layers'][0]['texture'], info['name']))
            bones = group_bones(m, group) if group is not None else None
            one = bones is not None and len(bones) == 1
            if one:  # joints of the bone-space mesh are numbered separately
                jmap = []
                for b in bones:
                    if b not in local_bones:
                        local_bones.append(b)
                    jmap.append(local_bones.index(b))
            else:
                jmap = bones
            mat_index = g.material(info, png, source)
            groups = collections.OrderedDict()
            for n in lists:
                L = VertexList(d, n)
                if not L.empty:
                    groups.setdefault((L.normal is None, L.frames, L.uv is None, L.colour is None,
                                       bones is None), []).append(L)
            skinned = False
            for (no_normal, frames, no_uv, no_colour, rigid), ls in groups.items():
                recs = [records(L, jmap, dtype) for L in ls]
                skinned = skinned or ls[0].weights is not None
                attrs = {'POSITION': g.accessor(np.concatenate([r['position'] for r in recs]) * scale, 'VEC3', bounds=True)}
                if not no_normal:
                    attrs['NORMAL'] = g.accessor(np.concatenate([r['normal'] for r in recs]), 'VEC3')
                if not no_uv:
                    for f in range(frames):
                        attrs['TEXCOORD_%d' % f] = g.accessor(np.concatenate([r['uv'][:, f] for r in recs]), 'VEC2')
                if not no_colour:
                    for f in range(frames):
                        cols = [r['colour'][:, f] for r in recs]
                        if f and all(np.array_equal(c, r['colour'][:, 0]) for c, r in zip(cols, recs)):
                            continue
                        attrs['COLOR_%d' % f] = g.accessor(np.concatenate(cols), 'VEC4', normalized=True)
                if not rigid:
                    attrs['JOINTS_0'] = g.accessor(np.concatenate([r['joints'] for r in recs]), 'VEC4')
                    attrs['WEIGHTS_0'] = g.accessor(np.concatenate([r['weights'] for r in recs]), 'VEC4')
                tris, off = [], 0
                for L in ls:
                    t = L.triangles()
                    tris.append(t + off)
                    off += L.count
                idx = np.concatenate(tris).reshape(-1).astype(np.uint32)
                if not len(idx):
                    continue
                prim = {'attributes': attrs, 'indices': g.accessor(idx, 'SCALAR'), 'mode': 4, 'material': mat_index}
                draw = {'material': info['name'], 'vertices': off, 'triangles': len(idx) // 3, 'lists': len(ls),
                        'frames': frames, 'space': 'bone' if one else 'model', 'variant': variant,
                        'bones': [skin[1][b] for b in bones] if skin and bones else None}
                (local_prims if one else prims).append(prim)
                (local_extra if one else extra).append(draw)
                stats['vertices'] += off
                stats['triangles'] += len(idx) // 3
            return skinned

        for t4d, group in draws(shape):
            parts = draw_parts(t4d)  # the ground of wars/field_00 is the 2nd and 3rd part of its draws
            first = [n for copies in parts if copies for n in copies[0]]
            rest = [c for copies in parts for c in copies[1:]]
            if not first:
                continue
            weighted = emit(t4d, group, first, 0, prims, extra, local_prims, local_extra, local_bones) or weighted
            for vi, lists in enumerate(rest, 1):  # alternative display states of the same geometry
                stats['variants'] += 1
                if not all_variants:
                    continue
                p2, e2, lp2, le2, lb2 = [], [], [], [], []
                w2 = emit(t4d, group, lists, vi, p2, e2, lp2, le2, lb2)
                name = sname + '#%d' % vi
                if p2:
                    place(name, add_mesh(name, p2, e2), add_skin(name, joint_idx, skin[2]) if skin and w2 else None, si)
                if lp2:
                    place(name + '_bone', add_mesh(name + '_bone', lp2, le2),
                          add_skin(name + '_bone', [joint_idx[b] for b in lb2], None), si)
        if prims:
            place(sname, add_mesh(sname, prims, extra),
                  add_skin(sname, joint_idx, skin[2]) if skin and weighted else None, si)
        if local_prims:
            name = sname + '_bone'
            place(name, add_mesh(name, local_prims, local_extra),
                  add_skin(name, [joint_idx[b] for b in local_bones], None), si)
    stats['meshes'] = len(meshes)
    stats['skins'] = len(skins)
    stats['materials'] = len(g.material_list)
    stats['images'] = len(g.image_views)
    extras = {'i3d': {'source': os.path.basename(m.path), 'textures': rp['textures'],
                      'nodeNames': [name_of.get(k) for k in range(n_nodes)],
                      'rootMatrix': [float(v) for v in flip.flatten()] if y_up else [float(v) for v in np.eye(4).flatten()]}}
    return g.document(nodes, meshes, skins, scene, extras), g.bin, stats, warnings


def write_glb(path, doc, bin_):
    js = json.dumps(doc, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    js += b' ' * (-len(js) % 4)
    bin_ = bytes(bin_) + b'\0' * (-len(bin_) % 4)
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, 'wb') as fh:
        fh.write(struct.pack('<III', 0x46546c67, 2, 12 + 8 + len(js) + 8 + len(bin_)))
        fh.write(struct.pack('<II', len(js), 0x4e4f534a) + js)
        fh.write(struct.pack('<II', len(bin_), 0x004e4942) + bin_)
    return 12 + 8 + len(js) + 8 + len(bin_)


def read_glb(path):
    with open(path, 'rb') as fh:
        d = fh.read()
    magic, version, length = struct.unpack_from('<III', d, 0)
    if magic != 0x46546c67 or version != 2:
        raise ValueError('%s: not a GLB 2 file' % path)
    doc = bin_ = None
    p = 12
    while p < length:
        size, kind = struct.unpack_from('<II', d, p)
        p += 8
        if kind == 0x4e4f534a:
            doc = json.loads(d[p:p + size].decode('utf-8'))
        elif kind == 0x004e4942:
            bin_ = d[p:p + size]
        p += size
    return doc, bin_


def default_png_root(model_path):
    """assets_png next to the assets_raw directory the model is in, else ./assets_png."""
    parts = os.path.abspath(model_path).split(os.sep)
    if 'assets_raw' in parts:
        i = parts.index('assets_raw')
        head = parts[:i]
        if head and head[0].endswith(':'):  # a drive letter without its slash makes the path drive-relative
            head[0] += os.sep
        return os.path.join(*(head + ['assets_png']))
    return 'assets_png'


def cmd_gltf(args):
    m = Model(args.file)
    tex = TextureLookup(args.png_root or default_png_root(args.file))
    parts = os.path.abspath(args.file).split(os.sep)
    rel_dir = os.path.dirname(os.path.join(*parts[parts.index('assets_raw') + 1:])) if 'assets_raw' in parts else ''
    doc, bin_, st, warnings = export_model(m, tex, rel_dir, args.scale, not args.y_down, args.variants)
    size = write_glb(args.out, doc, bin_)
    print('%s: %d nodes, %s -> %s (%d bytes)' % (args.file, len(doc['nodes']), dict(st), args.out, size))
    for w in warnings:
        print('  warning: ' + w)


def cmd_gltf_all(args):
    """Export every model under assets_root into the new directory out_dir, plus manifest.tsv."""
    out_dir = os.path.abspath(args.out_dir)
    if os.path.isdir(out_dir) and os.listdir(out_dir):
        raise SystemExit('refusing to write into non-empty directory: %s' % out_dir)
    root = os.path.abspath(args.assets_root)
    os.makedirs(out_dir, exist_ok=True)
    tex = TextureLookup(args.png_root)
    files = empty = total = 0
    errors, failed, missing = 0, [], collections.Counter()
    totals = collections.Counter()
    t0 = time.time()
    with open(os.path.join(out_dir, 'manifest.tsv'), 'w', encoding='utf-8', newline='\n') as mf:
        mf.write('model\tnodes\tmeshes\tvertices\ttriangles\tskins\tmaterials\timages\tvariants\tglb\twarnings\n')
        for dp, _, fns in os.walk(root):
            for fn in sorted(fns):
                if not fn.lower().endswith('.i3r'):
                    continue
                src = os.path.join(dp, fn)
                rel = os.path.relpath(src, root).replace(os.sep, '/')
                if args.filter and args.filter not in rel:
                    continue
                files += 1
                try:
                    m = Model(src)
                    m.path = src
                    doc, bin_, st, warnings = export_model(m, tex, os.path.dirname(rel), args.scale, not args.y_down,
                                                          args.variants)
                except Exception as ex:
                    errors += 1
                    failed.append('%s: %s' % (rel, ex))
                    continue
                for w in warnings:
                    missing[w.split(' of ')[0]] += 1
                line = '%s\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t%d\t' % (
                    rel, len(doc['nodes']), st['meshes'], st['vertices'], st['triangles'], st['skins'],
                    st['materials'], st['images'], st['variants'])
                if not doc['meshes']:
                    empty += 1
                    mf.write(line + '\t%s\n' % ' | '.join(warnings))
                    continue
                dest = os.path.join(out_dir, rel[:-4] + '.glb')
                size = write_glb(dest, doc, bin_)
                total += size
                totals.update(st)
                mf.write(line + '%s.glb\t%s\n' % (rel[:-4], ' | '.join(warnings)))
                if files % 250 == 0:
                    print('  %d models, %d errors, %.1f MB, %.0f s' % (files, errors, total / 1e6, time.time() - t0), flush=True)
    print('%d models: %d exported (%.1f MB, %d vertices, %d triangles), %d without meshes, %d errors, %.0f s'
          % (files, files - empty - errors, total / 1e6, totals['vertices'], totals['triangles'], empty, errors,
             time.time() - t0))
    print('missing textures: %s' % dict(missing.most_common(10)))
    for line in failed[:30]:
        print('  ' + line)


# ---------------------------------------------------------------------- GLB preview

COMPONENT = {5120: ('i1', 1), 5121: ('u1', 1), 5122: ('i2', 2), 5123: ('u2', 2), 5125: ('u4', 4), 5126: ('f4', 4)}
WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
PALETTE = [(210, 170, 140), (150, 190, 220), (190, 210, 150), (220, 180, 200), (230, 210, 160), (170, 160, 220)]


def glb_accessor(doc, bin_, i):
    a = doc['accessors'][i]
    v = doc['bufferViews'][a['bufferView']]
    dt, size = COMPONENT[a['componentType']]
    arr = np.frombuffer(bin_, dt, a['count'] * WIDTH[a['type']], v.get('byteOffset', 0) + a.get('byteOffset', 0))
    return arr.reshape(a['count'], WIDTH[a['type']]).astype(np.float64)


def node_trs(nd):
    """(translation, quaternion xyzw, scale) of a node with the glTF defaults filled in."""
    return (np.array(nd.get('translation', (0, 0, 0)), float), np.array(nd.get('rotation', (0, 0, 0, 1)), float),
            np.array(nd.get('scale', (1, 1, 1)), float))


def trs_matrix(t, q, s):
    """Column-vector T * R * S matrix."""
    x, y, z, w = q
    m = np.eye(4)
    m[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                 [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                 [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]] * np.asarray(s, float)[None, :]
    m[:3, 3] = t
    return m


def node_local(nd):
    """Row-vector local matrix (v' = v * M) of a node from its matrix or TRS properties."""
    if 'matrix' in nd:
        return np.array(nd['matrix'], dtype=np.float64).reshape(4, 4)
    return trs_matrix(*node_trs(nd)).T


def glb_worlds(doc):
    """Row-vector world matrix of every node in the default scene (rest pose)."""
    glob = {}

    def visit(i, gp):
        glob[i] = node_local(doc['nodes'][i]) @ gp
        for c in doc['nodes'][i].get('children', []):
            visit(c, glob[i])
    for i in doc['scenes'][doc.get('scene', 0)]['nodes']:
        visit(i, np.eye(4))
    return glob


def glb_triangles_world(doc, bin_, glob, with_uv=False):
    """Corners (n, 3, 3) of every triangle in world space for node world matrices glob (row-vector
    form, as glb_worlds returns), a colour (n, 3) per material, the material index per triangle and,
    with with_uv, the UV of every corner (nan if none)."""
    nodes = doc['nodes']
    mats = [np.eye(4)]
    for sk in doc.get('skins', []):
        ibm = glb_accessor(doc, bin_, sk['inverseBindMatrices']).reshape(len(sk['joints']), 4, 4)
        mats.append(np.array([ibm[k] @ glob[j] for k, j in enumerate(sk['joints'])]))  # row-vector v * A * G
    parts_v, parts_c, parts_m, parts_uv = [], [], [], []
    for i, nd in enumerate(nodes):
        if 'mesh' not in nd:
            continue
        for prim in doc['meshes'][nd['mesh']]['primitives']:
            p = glb_accessor(doc, bin_, prim['attributes']['POSITION'])
            if 'skin' in nd and 'JOINTS_0' in prim['attributes']:  # v * sum(w * A_j * G_j)
                j = glb_accessor(doc, bin_, prim['attributes']['JOINTS_0']).astype(int)
                w = glb_accessor(doc, bin_, prim['attributes']['WEIGHTS_0'])
                p = np.einsum('vi,vkij,vk->vj', np.c_[p, np.ones(len(p))], mats[nd['skin'] + 1][j], w)[:, :3]
            p = (np.c_[p, np.ones(len(p))] @ glob[i])[:, :3]
            idx = glb_accessor(doc, bin_, prim['indices']).astype(int).reshape(-1, 3)
            mi = prim.get('material', 0)
            parts_v.append(p[idx])
            parts_c.append(np.tile(np.array(PALETTE[mi % len(PALETTE)], np.float64), (len(idx), 1)))
            parts_m.append(np.full(len(idx), mi))
            if with_uv:
                uv = glb_accessor(doc, bin_, prim['attributes']['TEXCOORD_0']) if 'TEXCOORD_0' in prim['attributes'] \
                    else np.full((len(p), 2), np.nan)
                parts_uv.append(uv[idx])
    out = (np.concatenate(parts_v), np.concatenate(parts_c), np.concatenate(parts_m))
    return out + ((np.concatenate(parts_uv),) if with_uv else ())


def glb_triangles(doc, bin_, with_uv=False):
    """The triangles of the rest pose (see glb_triangles_world)."""
    return glb_triangles_world(doc, bin_, glb_worlds(doc), with_uv)


def read_png_rgba(data):
    """Rows of an 8-bit RGB/RGBA PNG without filtering (what gim_tool and this file write)."""
    w = h = ct = 0
    idat = bytearray()
    p = 8
    while p < len(data):
        size, kind = struct.unpack_from('>II', data, p)
        body = data[p + 8:p + 8 + size]
        if kind == 0x49484452:
            w, h, depth, ct = struct.unpack('>IIBB', body[:10])
        elif kind == 0x49444154:
            idat += body
        p += 12 + size
    if depth != 8 or ct not in (2, 6):
        raise ValueError('unsupported PNG (depth %d, colour type %d)' % (depth, ct))
    bpp = 4 if ct == 6 else 3
    raw = zlib.decompress(bytes(idat))
    rows = []
    for y in range(h):
        r = raw[y * (1 + w * bpp):(y + 1) * (1 + w * bpp)]
        if r[0]:
            raise ValueError('PNG row filter %d not supported' % r[0])
        rows.append(r[1:])
    return np.frombuffer(b''.join(rows), np.uint8).reshape(h, w, bpp)


def glb_textures(doc, bin_):
    """Per material: the base colour texture rows (h, w, 3 or 4) u8, or None."""
    out = []
    for mat in doc['materials']:
        tex = mat.get('pbrMetallicRoughness', {}).get('baseColorTexture')
        if tex is None:
            out.append(None)
            continue
        img = doc['images'][doc['textures'][tex['index']]['source']]
        view = doc['bufferViews'][img['bufferView']]
        off = view.get('byteOffset', 0)
        out.append(read_png_rgba(bytes(bin_[off:off + view['byteLength']])))
    return out


def render_sheet(tri, col, mat, size, yaws, pitch, uv=None, textures=None, textured=None, flip_v=False,
                 bounds=None):
    """Orthographic views of triangles (n, 3, 3): one per yaw in degrees, left to right, seen from
    pitch degrees above the horizon; an RGB sheet (size, size * len(yaws), 3). bounds = (lo, hi)
    fixes the framing (default: the triangles' own bounds) so that frames of one motion line up.
    Flat shading by material, or nearest-neighbour texturing of the flagged triangles (UV frame 0)."""
    if textured is None:
        textured = np.zeros(len(tri), bool)
    light = np.array([-0.4, 0.8, 0.5]) / np.linalg.norm([-0.4, 0.8, 0.5])
    lo, hi = bounds if bounds else (tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0))
    span = max(hi - lo) * 1.1
    nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    sheet = np.full((size, size * len(yaws), 3), 40, np.uint8)
    for vi, deg in enumerate(yaws):
        a, b = np.radians(deg), np.radians(pitch)
        # right = fwd x up: a proper camera. glTF is right-handed, so a viewer looking down +z has -x on the right.
        fwd = np.array([np.sin(a) * np.cos(b), -np.sin(b), np.cos(a) * np.cos(b)])
        right = np.cross(fwd, [0, 1, 0]) if abs(b) < np.radians(89.9) else np.array([-np.cos(a), 0, np.sin(a)])
        right /= np.linalg.norm(right)
        up = np.cross(right, fwd)
        flat = tri.reshape(-1, 3)
        c = (lo + hi) / 2
        sx = ((flat - c) @ right) / span * size + size / 2
        sy = size / 2 - ((flat - c) @ up) / span * size
        z = flat @ fwd  # larger = farther from the viewer
        sx, sy, z = sx.reshape(-1, 3), sy.reshape(-1, 3), z.reshape(-1, 3)  # per triangle corner
        shade = np.where(nrm @ fwd < 0, 0.4 + 0.6 * np.abs(nrm @ light), 0.2)
        depth = np.full((size, size), np.inf)
        img = sheet[:, vi * size:(vi + 1) * size]
        for t in range(len(tri)):
            x0, x1 = int(max(0, np.floor(sx[t].min()))), int(min(size - 1, np.ceil(sx[t].max())))
            y0, y1 = int(max(0, np.floor(sy[t].min()))), int(min(size - 1, np.ceil(sy[t].max())))
            if x0 > x1 or y0 > y1:
                continue
            px, py = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            den = (sy[t, 1] - sy[t, 2]) * (sx[t, 0] - sx[t, 2]) + (sx[t, 2] - sx[t, 1]) * (sy[t, 0] - sy[t, 2])
            if abs(den) < 1e-9:
                continue
            b0 = ((sy[t, 1] - sy[t, 2]) * (px - sx[t, 2]) + (sx[t, 2] - sx[t, 1]) * (py - sy[t, 2])) / den
            b1 = ((sy[t, 2] - sy[t, 0]) * (px - sx[t, 2]) + (sx[t, 0] - sx[t, 2]) * (py - sy[t, 2])) / den
            b2 = 1 - b0 - b1
            inside = (b0 >= -1e-6) & (b1 >= -1e-6) & (b2 >= -1e-6)
            if not inside.any():
                continue
            zz = b0 * z[t, 0] + b1 * z[t, 1] + b2 * z[t, 2]
            sub = depth[y0:y1 + 1, x0:x1 + 1]
            hit = inside & (zz < sub)
            if not hit.any():
                continue
            if textured[t]:
                tex = textures[mat[t]]
                th, tw = tex.shape[:2]
                tu = b0 * uv[t, 0, 0] + b1 * uv[t, 1, 0] + b2 * uv[t, 2, 0]
                tv = b0 * uv[t, 0, 1] + b1 * uv[t, 1, 1] + b2 * uv[t, 2, 1]
                if flip_v:
                    tv = 1 - tv
                sampled = tex[np.clip((tv * th).astype(int), 0, th - 1), np.clip((tu * tw).astype(int), 0, tw - 1)]
                if tex.shape[2] == 4:  # alpha-tested
                    hit &= sampled[..., 3] >= 128
                    if not hit.any():
                        continue
                sub[hit] = zz[hit]
                img[y0:y1 + 1, x0:x1 + 1][hit] = (sampled[..., :3][hit] * (0.6 + 0.4 * shade[t])).astype(np.uint8)
            else:
                sub[hit] = zz[hit]
                img[y0:y1 + 1, x0:x1 + 1][hit] = (col[t] * shade[t]).astype(np.uint8)
    return sheet


def cmd_render(args):
    """Software-rendered preview: one orthographic view per --yaw, left to right, seen from --pitch
    degrees above the horizon. Flat shading by material, or nearest-neighbour texturing with
    --textured (UV frame 0)."""
    doc, bin_ = read_glb(args.file)
    if args.textured:
        textures = glb_textures(doc, bin_)
        tri, col, mat, uv = glb_triangles(doc, bin_, True)
        textured = np.array([textures[m] is not None for m in mat]) & ~np.isnan(uv).any(axis=(1, 2))
    else:
        textures = uv = textured = None
        tri, col, mat = glb_triangles(doc, bin_)
    if not len(tri):
        raise SystemExit('no triangles')
    yaws = [int(y) for y in args.yaw.split(',')]
    sheet = render_sheet(tri, col, mat, args.size, yaws, args.pitch, uv, textures, textured, args.flip_v)
    write_png(args.out, [bytes(r) for r in sheet.reshape(-1, sheet.shape[1] * 3)])
    print('%s: %d triangles -> %s (%dx%d)' % (args.file, len(tri), args.out, sheet.shape[1], args.size))


def write_png(path, rows):
    """RGB8 PNG from rows of bytes."""
    h = len(rows)
    w = len(rows[0]) // 3
    raw = b''.join(b'\0' + r for r in rows)

    def chunk(tag, body):
        return struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body) & 0xFFFFFFFF)
    data = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + \
        chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, 'wb') as fh:
        fh.write(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    t = sub.add_parser('tree')
    t.add_argument('file')
    t.add_argument('--depth', type=int, default=99)
    t.add_argument('--words', type=int, default=16)
    h = sub.add_parser('hex')
    h.add_argument('file')
    h.add_argument('offset')
    h.add_argument('end')
    s = sub.add_parser('survey')
    s.add_argument('root')
    g = sub.add_parser('gltf')
    g.add_argument('file')
    g.add_argument('out')
    g.add_argument('--png-root')
    g.add_argument('--scale', type=float, default=1.0)
    g.add_argument('--y-down', action='store_true', help='keep the engine\'s y-down orientation')
    g.add_argument('--variants', action='store_true', help='also export the alternative display states as extra meshes')
    a = sub.add_parser('gltf-all')
    a.add_argument('assets_root')
    a.add_argument('png_root')
    a.add_argument('out_dir')
    a.add_argument('--filter')
    a.add_argument('--scale', type=float, default=1.0)
    a.add_argument('--y-down', action='store_true', help='keep the engine\'s y-down orientation')
    a.add_argument('--variants', action='store_true', help='also export the alternative display states as extra meshes')
    r = sub.add_parser('render')
    r.add_argument('file')
    r.add_argument('out')
    r.add_argument('--yaw', default='0,45,90,180')
    r.add_argument('--size', type=int, default=400)
    r.add_argument('--pitch', type=float, default=0.0, help='camera elevation in degrees (90 = top-down)')
    r.add_argument('--textured', action='store_true', help='sample the base colour textures')
    r.add_argument('--flip-v', action='store_true')
    args = ap.parse_args()
    {'tree': cmd_tree, 'hex': cmd_hex, 'survey': cmd_survey, 'gltf': cmd_gltf, 'gltf-all': cmd_gltf_all,
     'render': cmd_render}[args.cmd](args)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Checks GLB 2.0 files against the glTF rules that matter for what i3d_tool / i3m_tool write:
chunk layout, buffer ranges and alignment, accessor min/max, node transforms, skins and animation
samplers; optionally one animation's stored keys against the motion it came from.

usage: glb_check.py <glb|dir>... [--motion <i3m> --animation NAME] [--quiet]
  --quiet   only report files with errors (and the summary)
"""

import argparse
import json
import os
import struct
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

COMPONENT = {5120: ('i1', 1), 5121: ('u1', 1), 5122: ('i2', 2), 5123: ('u2', 2), 5125: ('u4', 4), 5126: ('f4', 4)}
NORM_MAX = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0, 5125: 4294967295.0}
WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT2': 4, 'MAT3': 9, 'MAT4': 16}
CHANNELS = {'translation': 3, 'rotation': 4, 'scale': 3}


class Checker(object):
    def __init__(self, path, doc, bin_):
        self.path, self.doc, self.bin = path, doc, bin_
        self.errs = []
        self.acc = {}
        self.check_buffers()
        self.check_accessors()
        self.check_nodes()
        self.check_meshes()
        self.check_skins()
        self.check_animations()
        self.check_images()

    def err(self, msg):
        self.errs.append(msg)

    def number(self, v):
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    def view_range(self, vi):
        """(offset, length) of bufferView vi within the binary chunk, or None."""
        views = self.doc.get('bufferViews', [])
        if not isinstance(vi, int) or not 0 <= vi < len(views):
            self.err('bufferView %r out of range' % (vi,))
            return None
        v = views[vi]
        if 'buffer' not in v or not 0 <= v['buffer'] < len(self.doc['buffers']):
            self.err('bufferView %d: bad buffer index' % vi)
            return None
        off, length = v.get('byteOffset', 0), v['byteLength']
        limit = self.doc['buffers'][v['buffer']]['byteLength']
        if off + length > limit:
            self.err('bufferView %d: %d..%d beyond buffer byteLength %d' % (vi, off, off + length, limit))
        if off % 4:
            self.err('bufferView %d: byteOffset %d not a multiple of 4' % (vi, off))
        if 'byteStride' in v and (v.get('target') != 34962 or not 4 <= v['byteStride'] <= 252 or v['byteStride'] % 4):
            self.err('bufferView %d: bad byteStride %r' % (vi, v['byteStride']))
        return off, length

    def check_buffers(self):
        if self.doc.get('asset', {}).get('version') != '2.0':
            self.err('asset.version is not 2.0')
        if not isinstance(self.doc.get('buffers'), list) or not self.doc['buffers']:
            self.err('no buffers')
            return
        if any('uri' in b for b in self.doc['buffers']):
            self.err('external buffer (uri) in a GLB')
        declared = self.doc['buffers'][0]['byteLength']
        extra = len(self.bin) - declared
        if extra < 0 or extra > 3:
            self.err('BIN chunk %d bytes, buffer byteLength %d' % (len(self.bin), declared))
        elif any(self.bin[declared:]):
            self.err('BIN chunk padding is not zero')

    def accessor(self, i):
        """Decoded accessor (count, width) as float64, or None when it is broken."""
        if i in self.acc:
            return self.acc[i]
        arr = None
        if not isinstance(i, int) or not 0 <= i < len(self.doc['accessors']):
            self.err('accessor %r out of range' % (i,))
            return None
        a = self.doc['accessors'][i]
        ct, typ = a.get('componentType'), a.get('type')
        if ct not in COMPONENT or typ not in WIDTH:
            self.err('accessor %d: componentType %r type %r' % (i, ct, typ))
            return None
        dt, cs = COMPONENT[ct]
        w = WIDTH[typ]
        n = a.get('count')
        if not isinstance(n, int) or n < 0:
            self.err('accessor %d: bad count %r' % (i, n))
            return None
        if 'sparse' in a:
            self.err('accessor %d: sparse (not checked)' % i)
            return None
        if n == 0:
            return np.zeros((0, w))
        rng = self.view_range(a.get('bufferView'))
        if rng is None:
            return None
        off, length = rng
        aoff = a.get('byteOffset', 0)
        stride = self.doc['bufferViews'][a['bufferView']].get('byteStride', cs * w)
        end = aoff + (n - 1) * stride + cs * w
        if end > length:
            self.err('accessor %d: needs %d bytes, bufferView has %d' % (i, end, length))
        if aoff % cs:
            self.err('accessor %d: byteOffset %d not a multiple of the component size' % (i, aoff))
        if stride < cs * w:
            self.err('accessor %d: byteStride %d below the element size' % (i, stride))
        try:
            if stride == cs * w:
                flat = np.frombuffer(self.bin, dt, n * w, off + aoff)
            else:
                flat = np.concatenate([np.frombuffer(self.bin, dt, w, off + aoff + k * stride) for k in range(n)])
        except ValueError:
            self.err('accessor %d: outside the BIN chunk' % i)
            return None
        arr = flat.astype(np.float64)
        if a.get('normalized') and ct in NORM_MAX:
            arr /= NORM_MAX[ct]
        arr = arr.reshape(n, w)
        for key, fn in (('min', np.min), ('max', np.max)):
            if key in a:
                vals = a[key]
                if len(vals) != w or not all(self.number(v) for v in vals):
                    self.err('accessor %d: %s is not %d numbers' % (i, key, w))
                    continue
                want = fn(arr, axis=0)
                if np.any(np.abs(np.array(vals, float) - want) > 1e-5 * np.maximum(1.0, np.abs(want))):
                    self.err('accessor %d: %s %s, data %s' % (i, key, vals, np.round(want, 6).tolist()))
        if not np.isfinite(arr).all():
            self.err('accessor %d: non-finite values' % i)
        self.acc[i] = arr
        return arr

    def check_accessors(self):
        for i, a in enumerate(self.doc.get('accessors', [])):
            self.accessor(i)

    def check_nodes(self):
        nodes = self.doc.get('nodes', [])
        targeted = set()
        for ai, an in enumerate(self.doc.get('animations', [])):
            seen = set()
            for ch in an.get('channels', []):
                tgt = ch.get('target', {})
                node, path = tgt.get('node'), tgt.get('path')
                if path not in CHANNELS and path != 'weights':
                    self.err('animation %d: channel path %r' % (ai, path))
                if node is None:
                    continue
                if not isinstance(node, int) or not 0 <= node < len(nodes):
                    self.err('animation %d: target node %r out of range' % (ai, node))
                    continue
                targeted.add(node)
                if (node, path) in seen:
                    self.err('animation %d: node %d %s targeted twice' % (ai, node, path))
                seen.add((node, path))
        children_of = {}
        for i, nd in enumerate(nodes):
            has_trs = any(k in nd for k in CHANNELS)
            if 'matrix' in nd:
                if has_trs:
                    self.err('node %d: matrix and TRS' % i)
                if len(nd['matrix']) != 16 or not all(self.number(v) for v in nd['matrix']):
                    self.err('node %d: matrix is not 16 numbers' % i)
                if i in targeted:
                    self.err('node %d: animated but carries a matrix' % i)
            for k, n in CHANNELS.items():
                if k in nd and (len(nd[k]) != n or not all(self.number(v) for v in nd[k])):
                    self.err('node %d: %s is not %d numbers' % (i, k, n))
            if 'rotation' in nd:
                norm = np.linalg.norm(nd['rotation'])
                if abs(norm - 1.0) > 1e-4:
                    self.err('node %d: rotation not unit (|q| = %.6f)' % (i, norm))
            for c in nd.get('children', []):
                if not isinstance(c, int) or not 0 <= c < len(nodes) or c == i:
                    self.err('node %d: bad child %r' % (i, c))
                elif c in children_of:
                    self.err('node %d is a child of nodes %d and %d' % (c, children_of[c], i))
                else:
                    children_of[c] = i
        # cycles: every node must bottom out at a root
        roots = set()
        for sc in self.doc.get('scenes', []):
            for r in sc.get('nodes', []):
                roots.add(r)
        roots.update(i for i in range(len(nodes)) if i not in children_of)
        state = {}

        def visit(i):
            if state.get(i) == 1:
                self.err('node %d is its own descendant (cycle)' % i)
                return
            if state.get(i) == 2:
                return
            state[i] = 1
            for c in nodes[i].get('children', []):
                if isinstance(c, int) and 0 <= c < len(nodes):
                    visit(c)
            state[i] = 2
        for r in roots:
            if isinstance(r, int) and 0 <= r < len(nodes):
                visit(r)

    def check_meshes(self):
        for mi, mesh in enumerate(self.doc.get('meshes', [])):
            for pi, prim in enumerate(mesh.get('primitives', [])):
                attrs = prim.get('attributes', {})
                if 'POSITION' not in attrs:
                    self.err('mesh %d primitive %d: no POSITION' % (mi, pi))
                    continue
                pos = self.accessor(attrs['POSITION'])
                label = 'mesh %d primitive %d' % (mi, pi)
                if pos is not None:
                    pa = self.doc['accessors'][attrs['POSITION']]
                    if pa.get('componentType') != 5126 or pa.get('type') != 'VEC3':
                        self.err('%s: POSITION is not float VEC3' % label)
                    if 'min' not in pa or 'max' not in pa:
                        self.err('%s: POSITION without min/max' % label)
                    if not len(pos):
                        self.err('%s: empty' % label)
                for name, i in attrs.items():
                    arr = self.accessor(i)
                    if arr is not None and pos is not None and len(arr) != len(pos):
                        self.err('%s: %s has %d elements, POSITION %d' % (label, name, len(arr), len(pos)))
                    if name in ('JOINTS_0', 'WEIGHTS_0') and self.doc['accessors'][i].get('type') != 'VEC4':
                        self.err('%s: %s is not VEC4' % (label, name))
                for ti, tgt in enumerate(prim.get('targets', [])):
                    for name, i in tgt.items():
                        arr = self.accessor(i)
                        if arr is not None and pos is not None and len(arr) != len(pos):
                            self.err('%s: morph target %d %s: element count differs' % (label, ti, name))
                if 'indices' in prim:
                    idx = self.accessor(prim['indices'])
                    ia = self.doc['accessors'][prim['indices']]
                    if ia.get('componentType') not in (5121, 5123, 5125) or ia.get('type') != 'SCALAR':
                        self.err('%s: indices are not an unsigned SCALAR accessor' % label)
                    if idx is not None:
                        if len(idx) % 3 and prim.get('mode', 4) == 4:
                            self.err('%s: %d indices, not triangles' % (label, len(idx)))
                        if pos is not None and len(idx) and (idx.min() < 0 or idx.max() >= len(pos)):
                            self.err('%s: index out of range (max %d, %d vertices)' % (label, idx.max(), len(pos)))
                elif prim.get('mode', 4) == 4 and pos is not None and len(pos) % 3:
                    self.err('%s: %d vertices without indices' % (label, len(pos)))
                if 'material' in prim and not 0 <= prim['material'] < len(self.doc.get('materials', [])):
                    self.err('%s: material index out of range' % label)
                if prim.get('mode', 4) != 4:
                    self.err('%s: mode %d' % (label, prim['mode']))
        for i, nd in enumerate(self.doc.get('nodes', [])):
            if 'mesh' in nd and not 0 <= nd['mesh'] < len(self.doc.get('meshes', [])):
                self.err('node %d: mesh index out of range' % i)
            if 'skin' in nd and not 0 <= nd['skin'] < len(self.doc.get('skins', [])):
                self.err('node %d: skin index out of range' % i)

    def check_skins(self):
        nodes = self.doc.get('nodes', [])
        for si, sk in enumerate(self.doc.get('skins', [])):
            joints = sk.get('joints', [])
            if not joints or any(not isinstance(j, int) or not 0 <= j < len(nodes) for j in joints):
                self.err('skin %d: bad joints' % si)
            if 'skeleton' in sk and not 0 <= sk['skeleton'] < len(nodes):
                self.err('skin %d: skeleton node out of range' % si)
            if 'inverseBindMatrices' in sk:
                a = self.doc['accessors'][sk['inverseBindMatrices']]
                arr = self.accessor(sk['inverseBindMatrices'])
                if arr is not None and (len(arr) != len(joints) or a.get('componentType') != 5126 or a.get('type') != 'MAT4'):
                    self.err('skin %d: inverseBindMatrices is not one float MAT4 per joint' % si)

    def check_animations(self):
        for ai, an in enumerate(self.doc.get('animations', [])):
            paths = {}
            for ch in an.get('channels', []):
                if 'sampler' in ch:
                    paths.setdefault(ch['sampler'], set()).add(ch.get('target', {}).get('path'))
            for si, s in enumerate(an.get('samplers', [])):
                label = 'animation %d sampler %d' % (ai, si)
                if 'input' not in s or 'output' not in s:
                    self.err('%s: missing input or output' % label)
                    continue
                inp, out = self.accessor(s['input']), self.accessor(s['output'])
                ia = self.doc['accessors'][s['input']]
                oa = self.doc['accessors'][s['output']]
                if ia.get('componentType') != 5126 or ia.get('type') != 'SCALAR':
                    self.err('%s: input is not float SCALAR' % label)
                if 'min' not in ia or 'max' not in ia:
                    self.err('%s: input without min/max' % label)
                interp = s.get('interpolation', 'LINEAR')
                if interp not in ('LINEAR', 'STEP', 'CUBICSPLINE'):
                    self.err('%s: interpolation %r' % (label, interp))
                if inp is not None:
                    if not len(inp):
                        self.err('%s: no input values' % label)
                    else:
                        if inp[0, 0] < 0:
                            self.err('%s: input starts at %g (< 0)' % (label, inp[0, 0]))
                        if np.any(np.diff(inp[:, 0]) <= 0):
                            self.err('%s: input not strictly increasing' % label)
                if out is not None and inp is not None:
                    want = len(inp) * (3 if interp == 'CUBICSPLINE' else 1)
                    if len(out) != want:
                        self.err('%s: %d output values for %d inputs' % (label, len(out), len(inp)))
                used = paths.get(si, set())
                for path in used:
                    if path in CHANNELS and oa.get('type') != {3: 'VEC3', 4: 'VEC4'}[CHANNELS[path]]:
                        self.err('%s: %s output is not %s' % (label, path, {3: 'VEC3', 4: 'VEC4'}[CHANNELS[path]]))
                if 'rotation' in used and out is not None and len(out):
                    norms = np.linalg.norm(out, axis=1)
                    if np.abs(norms - 1.0).max() > 1e-3:
                        self.err('%s: rotation not unit (|q| in %.6f..%.6f)' % (label, norms.min(), norms.max()))
                if not used:
                    self.err('%s: no channel uses it' % label)

    def check_images(self):
        for ii, img in enumerate(self.doc.get('images', [])):
            if 'bufferView' in img:
                self.view_range(img['bufferView'])
            elif 'uri' not in img:
                self.err('image %d: neither bufferView nor uri' % ii)
        for ti, tex in enumerate(self.doc.get('textures', [])):
            if 'source' in tex and not 0 <= tex['source'] < len(self.doc.get('images', [])):
                self.err('texture %d: source out of range' % ti)
            if 'sampler' in tex and not 0 <= tex['sampler'] < len(self.doc.get('samplers', [])):
                self.err('texture %d: sampler out of range' % ti)


def read_glb(path, errs):
    with open(path, 'rb') as fh:
        d = fh.read()
    magic, version, length = struct.unpack_from('<III', d, 0)
    if magic != 0x46546c67 or version != 2:
        raise ValueError('not a GLB 2 file')
    if length != len(d):
        errs.append('header length %d, file size %d' % (length, len(d)))
    p, doc, bin_, first = 12, None, b'', True
    while p < length:
        size, kind = struct.unpack_from('<II', d, p)
        body = d[p + 8:p + 8 + size]
        p += 8 + size
        if p > length:
            errs.append('chunk %#x overruns the file' % kind)
            break
        if size % 4:
            errs.append('chunk %#x: length %d not a multiple of 4' % (kind, size))
        if first:
            first = False
            if kind != 0x4e4f534a:
                errs.append('first chunk is not JSON')
                continue
            doc = json.loads(body.decode('utf-8'))
            if set(body[len(body.rstrip(b' ')):]) - {0x20}:
                errs.append('JSON chunk padded with something but spaces')
        elif kind == 0x004e4942:
            if bin_:
                errs.append('two BIN chunks')
            bin_ = body
        elif kind == 0x4e4f534a:
            errs.append('second JSON chunk')
    if doc is None:
        raise ValueError('no JSON chunk')
    return doc, bin_


def check_motion(c, doc, mo, name, errs):
    """The stored keys of animation `name` against the motion; c is the file's Checker (accessors)."""
    import i3m_tool
    an = next((a for a in doc['animations'] if a.get('name') == name), None)
    rec = next((r for r in doc.get('extras', {}).get('i3m', []) if r['name'] == name), None)
    if an is None:
        errs.append('no animation %r' % name)
        return
    mode = rec['mode'] if rec else 'keys'
    fps = rec.get('fps', 60.0) if rec else 60.0
    scale = rec.get('scale', 1.0) if rec else 1.0
    n_dag, by_name, roots = i3m_tool.model_nodes(doc)
    expected = {}
    for tr in mo.tracks:
        node = by_name.get(tr.name)
        if node is None or not len(tr):
            continue
        times, pos, quat, scl = i3m_tool.sample_track(mo, tr, mode, fps)
        t, q, s = i3m_tool.gltf_values(pos, quat, scl, node in roots)
        t = t * np.float32(scale)
        for path, values in (('translation', t), ('rotation', q), ('scale', s)):
            expected[(node, path)] = (times, values)
    for ch in an['channels']:
        node, path = ch['target'].get('node'), ch['target']['path']
        key = (node, path)
        if key not in expected:
            errs.append('channel %s has no track (node %d)' % (path, node))
            continue
        times, values = expected.pop(key)
        s = an['samplers'][ch['sampler']]
        c.errs = []
        ti, vo = c.accessor(s['input']), c.accessor(s['output'])
        errs.extend(c.errs)
        c.errs = errs
        if ti is None or vo is None:
            continue
        if len(vo) == 1 and np.all(values == values[0]):
            if len(ti) != 1 or ti[0, 0] != 0 or np.abs(vo[0] - values[0]).max() > 1e-6:
                errs.append('%s node %d: constant channel differs' % (path, node))
            continue
        if len(ti) != len(times) or np.abs(ti[:, 0] - times).max() > 0:
            errs.append('%s node %d: %d stored times, %d in the motion' % (path, node, len(ti), len(times)))
        elif len(vo) != len(values) or np.abs(vo - values).max() > 1e-6:
            errs.append('%s node %d: values differ (max %.2e)' % (path, node, np.abs(vo - values).max()))
    for node, path in expected:
        errs.append('track of node %d has no %s channel' % (node, path))
    missing = rec['missingTracks'] if rec else []
    if rec and sorted(missing) != sorted(tr.name for tr in mo.tracks if tr.name not in by_name):
        errs.append('missingTracks record is out of date')


def check_file(path, motion=None, animation=None):
    errs = []
    try:
        doc, bin_ = read_glb(path, errs)
    except (ValueError, struct.error) as ex:
        return ['%s: %s' % (path, ex)]
    c = Checker(path, doc, bin_)
    if motion is not None:
        check_motion(c, doc, motion, animation, c.errs)
    return ['%s: %s' % (os.path.basename(path), e) for e in errs + c.errs]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('paths', nargs='+')
    ap.add_argument('--motion')
    ap.add_argument('--animation')
    ap.add_argument('--quiet', action='store_true')
    args = ap.parse_args()
    motion = None
    if args.motion:
        import i3m_tool
        motion = i3m_tool.Motion(args.motion)
    files = []
    for p in args.paths:
        if os.path.isdir(p):
            for dp, _, fns in os.walk(p):
                files += [os.path.join(dp, f) for f in sorted(fns) if f.lower().endswith('.glb')]
        else:
            files.append(p)
    bad, total, t0 = 0, 0, time.time()
    for f in files:
        errs = check_file(f, motion, args.animation)
        total += 1
        if errs:
            bad += 1
            if not args.quiet or bad <= 20:
                for e in errs:
                    print(e)
        elif not args.quiet:
            print('%s: ok' % f)
    print('%d files, %d with errors, %.0f s' % (total, bad, time.time() - t0))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()

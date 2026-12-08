#!/usr/bin/env python3
"""I3D_I3M motion files of the PSP game: parse, decode, sample and export as glTF animation.

File layout (little endian):
  0x00 "I3D_I3M\0"   0x08 u16 ver 1   0x0a u16 rev 2   0x0c u32 fileSize   0x10 u16 flags
  0x12 u16 keyStride (11)   0x14 u16 nTracks   0x16 u16 1   0x18 f32 duration   0x1c u32 records
  0x20 u32 vecTable (float4)   0x24 u32 floatPool   0x28 u32 s16Table (4 x s16)   0x2c u32 0
  flags & 0x18: 0x30 four float4 rows (position scale/offset, scale scale/offset), records at 0x70
  record = { u32 nameOffs, u8 stride, u8 0, u16 keyCount, u32 payloadOffs }
  key = stride x u16 indices into the tables: [0] time and [1] rate come from the float pool,
        [2,3,4] own pos/rot/scale, [5,6,7] A frame, [8,9,10] C frame (tangent frames)
  flags: 1 rotation = s16/32768, 8 position = s16/32768 * scale + offset, 0x10 scale likewise,
         2 scale = 1. A channel without its bit reads a float4 from vecTable (the scale channel at
         the rotation index, as the engine does).

Runtime (EBOOT 0x08835c24 find_key, 0x08835b10 evaluate_key): find_key returns key k for
t_k < t <= t_k+1; evaluate_key returns that key's exact pose unless r = 1 - (t - t_k) * rate is
above 1, which no valid data produces, so playback is a 30 fps step function (the Hermite/SQUAD
code is never reached). The exporter wrote proper tangents anyway: the C frame of a key and the A
frame of the previous key are the same entry, C is the key's own tangent (-1.3 x Catmull-Rom) and
A the next key's; the rotation controls match the standard SQUAD formula.

Usage:
  i3m_tool.py info <i3m>...                 header and tracks
  i3m_tool.py dump <i3m> [--track NAME]     keys: time, rate, position, quaternion, scale
  i3m_tool.py gltf <i3m> <out.glb> [--model <i3r|glb>] [--mode keys|game|smooth] [--fps F]
                                            one motion attached to a model (found by its tracks)
  i3m_tool.py gltf-all <out_dir> [--mode ...] [--fps F] [--manifest gltf_out/manifest.tsv]
                                            every motion as an animation of the exported models
                                            it fits: one glb per model, plus manifest_anim.tsv
  modes: keys = the stored keyframes (LINEAR); game = what the game shows, sampled every frame
  (STEP); smooth = the Hermite/SQUAD curves sampled at --fps.
  i3m_tool.py render <glb> <out.png> [--animation NAME] [--time T,T | --frames N] [--yaw 0,90]
        contact sheet of posed frames (software rendered, i3d_tool.render_sheet)
"""

import argparse
import collections
import csv
import hashlib
import json
import os
import re
import struct
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i3d_tool  # noqa: E402

HEADER = '<HHIHHHHfIIIII'
MAGIC = b'I3D_I3M\0'
ONE = np.float32(1.0)
ONES4 = np.ones(4, np.float32)
INV30 = np.float32(struct.unpack('<f', struct.pack('<I', 0x3D088889))[0])  # the baker's 1/30
Z180 = np.array([0.0, 0.0, 1.0, 0.0])  # 180 degrees about z: the engine's y-down, x-mirrored world
Y_UP = np.diag([-1.0, -1.0, 1.0, 1.0])  # the same turn as a matrix (i3d_tool.Y_UP)


def cstr(d, off):
    end = d.index(b'\0', off)
    return d[off:end].decode('ascii', 'replace')


class Track(object):
    def __init__(self, motion, name, stride, keys):
        self.mo, self.name, self.stride, self.keys = motion, name, stride, keys
        self.times = motion.pool[keys[:, 0]]
        self.rates = motion.pool[keys[:, 1]]

    def __len__(self):
        return len(self.keys)

    def frame(self, k, base):
        """(pos4, rot4, scale4) of key k's own (base 2), A (5) or C (8) frame."""
        row = self.keys[k]
        return self.mo.decode(row[base], row[base + 1], row[base + 2])

    def own(self, k):
        return self.frame(k, 2)


class Motion(object):
    def __init__(self, path):
        with open(path, 'rb') as fh:
            d = fh.read()
        if d[:8] != MAGIC:
            raise ValueError('%s: not an I3D_I3M motion' % path)
        (self.ver, self.rev, self.file_size, self.flags, self.key_stride, self.n_tracks, self.one,
         self.duration, self.records, self.vec_off, self.pool_off, self.s16_off, _) = struct.unpack_from(HEADER, d, 8)
        self.path = path
        end = self.file_size if 0 < self.file_size <= len(d) else len(d)
        self.pool = np.frombuffer(d, '<f4', max(0, (end - self.pool_off) // 4), self.pool_off)
        self.vec4 = np.frombuffer(d, '<f4', max(0, (self.s16_off - self.vec_off) // 4), self.vec_off).reshape(-1, 4)
        self.s16 = np.frombuffer(d, '<i2', max(0, (self.pool_off - self.s16_off) // 2), self.s16_off).reshape(-1, 4)
        self.s16v = self.s16.astype(np.float32) * np.float32(1.0 / 32768.0)
        self.rows = np.frombuffer(d, '<f4', 16, 0x30).reshape(4, 4) if self.flags & 0x18 else None
        self.tracks = []
        for i in range(self.n_tracks):
            name_off, sk, pay = struct.unpack_from('<III', d, self.records + 12 * i)
            stride, count = sk & 0xff, sk >> 16
            keys = np.frombuffer(d, '<u2', stride * count, pay).reshape(count, stride)
            self.tracks.append(Track(self, cstr(d, name_off), stride, keys))
        self.by_name = {}
        for tr in self.tracks:
            self.by_name.setdefault(tr.name, tr)

    def decode(self, pi, ri, si):
        """(pos4, rot4, scale4) of a frame, float32 as the engine's VFPU code computes them."""
        fl = self.flags
        if fl & 8:
            pos = self.s16v[pi] * self.rows[0] + self.rows[1]
        else:
            pos = self.vec4[pi]
        rot = self.s16v[ri] if fl & 1 else self.vec4[ri]
        if fl & 2:
            scl = ONES4
        elif fl & 0x10:
            scl = self.s16v[si] * self.rows[2] + self.rows[3]
        else:
            scl = self.vec4[ri] if ri < len(self.vec4) else ONES4
        return pos, rot, scl

    # ---- sampling -------------------------------------------------------------------------------
    def find_key(self, tr, t):
        """Key index for time t (float32) as the engine's find_key: k with t_k < t <= t_k+1."""
        if t <= tr.times[0]:
            return 0
        return min(int(np.searchsorted(tr.times, t, side='left')) - 1, len(tr) - 1)

    def evaluate(self, tr, t):
        """(pos4, rot4, scale4) at time t exactly as evaluate_key does (flags 0x222)."""
        k = self.find_key(tr, t)
        t0 = tr.times[k]
        if t <= t0:
            return tr.own(k)
        r = ONE - (t - t0) * tr.rates[k]
        if r <= ONE:  # r <= 0 sets r = 0 and both cases decode the key
            return tr.own(k)
        own, nxt = tr.own(k), tr.own(k + 1) if k + 1 < len(tr) else tr.own(k)
        cfrm, afrm = tr.frame(k, 8), tr.frame(k, 5)
        return tuple(hermite(own[i], nxt[i], afrm[i], cfrm[i], r) if i != 1 else squad(own[1], nxt[1], afrm[1], cfrm[1], r)
                     for i in range(3))

    def smooth(self, tr, t):
        """Hermite position/scale and SQUAD rotation between the neighbouring keys."""
        n = len(tr)
        if n < 2 or t <= tr.times[0]:
            return tr.own(0)
        k = int(min(np.searchsorted(tr.times, t, side='right') - 1, n - 2))
        t0, t1 = tr.times[k], tr.times[k + 1]
        if t >= t1:
            return tr.own(n - 1)
        u = (t - t0) / (t1 - t0)
        own, nxt, cfrm, afrm = tr.own(k), tr.own(k + 1), tr.frame(k, 8), tr.frame(k, 5)
        return tuple(hermite(own[i], nxt[i], -afrm[i], -cfrm[i], u) if i != 1 else squad(own[1], nxt[1], afrm[1], cfrm[1], u)
                     for i in range(3))


def hermite(p0, p1, m0, m1, u):
    """Cubic Hermite from p0 to p1 with tangents m0 at u = 0 and m1 at u = 1."""
    u2, u3 = u * u, u * u * u
    return ((2 * u3 - 3 * u2 + 1) * p0 + (u3 - 2 * u2 + u) * m0 + (-2 * u3 + 3 * u2) * p1 + (u3 - u2) * m1).astype(np.float32)


def squad(q0, q1, s0, s1, u):
    """slerp(slerp(q0, q1, u), slerp(s0, s1, u), 2u(1-u)), the engine's 0x20 rotation method."""
    return slerp(slerp(q0, q1, u), slerp(s0, s1, u), 2 * u * (1 - u))


def slerp(q0, q1, u):
    q0, q1 = np.asarray(q0, np.float64), np.asarray(q1, np.float64)
    dot = float(np.dot(q0, q1))
    if dot < 0:
        q1, dot = -q1, -dot
    if dot > 0.9995:
        r = q0 + u * (q1 - q0)
    else:
        th = np.arccos(min(dot, 1.0))
        r = (np.sin((1 - u) * th) * q0 + np.sin(u * th) * q1) / np.sin(th)
    return (r / np.linalg.norm(r)).astype(np.float32)


def qmul(a, b):
    x1, y1, z1, w1 = a
    x2, y2, z2, w2 = b
    return np.array([w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2, w1 * y2 + y1 * w2 + z1 * x2 - x1 * z2,
                     w1 * z2 + z1 * w2 + x1 * y2 - y1 * x2, w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2])


def track_matrix(pos, quat, scale):
    """The engine's per-node matrix as it is stored (EBOOT 0x088360d0): rows 0..2 hold the TRANSPOSE
    of the standard rotation matrix of (x, y, z, w) [row 0 = 1-2(y2+z2), 2(xy+zw), 2(xz-wy)], row 3
    the position; the same layout as the models' rest matrices (glTF takes it transposed, i.e. the
    quaternion as it is). A scale row is applied only when above 1 (0x08835260 -> 0x0883016c)."""
    x, y, z, w = [float(v) for v in quat]
    m = np.eye(4)
    m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                          [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                          [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]).T
    m[3, :3] = pos[:3]
    for i in range(3):
        if scale[i] > 1.0:
            m[i, :3] *= scale[i]
    return m


def sample_track(mo, tr, mode, fps):
    """(times, positions, quaternions, scales) of a track: engine-space float32 arrays."""
    n = len(tr)
    if mode == 'keys' or n < 2:
        order = np.argsort(tr.times, kind='stable')
        times = tr.times[order]
        keep = np.ones(len(order), bool)
        keep[:-1] = times[1:] != times[:-1]  # equal times: the later key is the one shown
        order, times = order[keep], times[keep]
        own = np.array([tr.own(k) for k in order], dtype=object)
        return times, np.stack([o[0] for o in own]), np.stack([o[1] for o in own]), np.stack([o[2] for o in own])
    frames = int(np.floor(mo.duration * (30 if mode == 'game' else fps)))
    if mode == 'game':
        times = np.array([np.float32(f) * INV30 for f in range(frames + 1)], np.float32)
    else:
        times = np.array([np.float32(f / fps) for f in range(frames + 1)], np.float32)
    fn = mo.evaluate if mode == 'game' else mo.smooth
    out = [fn(tr, t) for t in times]
    return times, np.stack([o[0] for o in out]), np.stack([o[1] for o in out]), np.stack([o[2] for o in out])


# ---- glTF ---------------------------------------------------------------------------------------
class Accessors(object):
    """Appends float accessors to an existing glTF document's first buffer."""

    def __init__(self, doc, bin_):
        self.doc, self.bin, self.cache = doc, bytearray(bin_), {}

    def add(self, arr, kind):
        arr = np.ascontiguousarray(arr, np.float32)
        key = (kind, arr.tobytes())
        if key in self.cache:  # most tracks of a motion share one set of key times
            return self.cache[key]
        self.bin += b'\0' * (-len(self.bin) % 4)
        self.doc['bufferViews'].append({'buffer': 0, 'byteOffset': len(self.bin), 'byteLength': arr.nbytes})
        self.bin += arr.tobytes()
        self.doc['accessors'].append({'bufferView': len(self.doc['bufferViews']) - 1, 'componentType': 5126,
                                      'count': len(arr), 'type': kind,
                                      'min': np.atleast_1d(arr.min(0)).tolist(), 'max': np.atleast_1d(arr.max(0)).tolist()})
        self.cache[key] = len(self.doc['accessors']) - 1
        return self.cache[key]

    def finish(self):
        self.doc['buffers'][0]['byteLength'] = len(self.bin)
        return self.bin


def read_glb_json(path):
    """Only the JSON chunk of a GLB (the DAG names of all of gltf_out are needed at once)."""
    with open(path, 'rb') as fh:
        magic, version, length = struct.unpack('<III', fh.read(12))
        size, kind = struct.unpack('<II', fh.read(8))
        if magic != 0x46546c67 or kind != 0x4e4f534a:
            raise ValueError('%s: not a GLB 2 file' % path)
        return json.loads(fh.read(size).decode('utf-8'))


def trs_matrix(t, q, s):
    """Column-vector T * R * S matrix of glTF translation, quaternion (xyzw) and scale."""
    x, y, z, w = q
    m = np.eye(4)
    m[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                 [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                 [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]] * np.asarray(s, float)[None, :]
    m[:3, 3] = t
    return m


def matrix_to_trs(values):
    """glTF node.matrix (16 column-major floats) -> (translation, quaternion, scale) lists, or None
    when the matrix shears. A mirrored matrix gets a negative x scale, the usual convention."""
    m = np.array(values, np.float64).reshape(4, 4).T
    s = np.linalg.norm(m[:3, :3], axis=0)
    if np.linalg.det(m[:3, :3]) < 0:
        s[0] = -s[0]
    if np.any(s == 0):
        return None
    r = m[:3, :3] / s[None, :]
    if np.abs(r.T @ r - np.eye(3)).max() > 1e-3:
        return None
    trace = np.trace(r)
    if trace > 0:
        w = np.sqrt(1.0 + trace) / 2
        q = [(r[2, 1] - r[1, 2]) / (4 * w), (r[0, 2] - r[2, 0]) / (4 * w), (r[1, 0] - r[0, 1]) / (4 * w), w]
    else:
        i = int(np.argmax(np.diag(r)))
        j, k = (i + 1) % 3, (i + 2) % 3
        v = np.zeros(3)
        v[i] = np.sqrt(1.0 + r[i, i] - r[j, j] - r[k, k]) / 2
        w = (r[k, j] - r[j, k]) / (4 * v[i])
        v[j] = (r[j, i] + r[i, j]) / (4 * v[i])
        v[k] = (r[k, i] + r[i, k]) / (4 * v[i])
        q = [v[0], v[1], v[2], w]
    clean = lambda v: 0.0 if abs(v) < 1e-9 else float(v)  # noqa: E731
    return [clean(v) for v in m[:3, 3]], [clean(v) for v in q], [clean(v) for v in s]


def dags_to_trs(doc, n_dag):
    """Replaces the `matrix` of the DAG nodes by translation/rotation/scale: a node that an
    animation targets must not carry a matrix. Returns the nodes that could not be decomposed."""
    keep = []
    for nd in doc['nodes'][:n_dag]:
        if 'matrix' not in nd:
            continue
        trs = matrix_to_trs(nd['matrix'])
        if trs is None:
            keep.append(nd.get('name'))
            continue
        del nd['matrix']
        t, q, s = trs
        if t != [0.0, 0.0, 0.0]:
            nd['translation'] = t
        if q != [0.0, 0.0, 0.0, 1.0]:
            nd['rotation'] = q
        if s != [1.0, 1.0, 1.0]:
            nd['scale'] = s
    return keep


def model_nodes(doc):
    """(DAG node count, name -> node index, root DAG node indices) of a model exported by i3d_tool."""
    names = doc.get('extras', {}).get('i3d', {}).get('nodeNames')
    if names is None:
        return 0, {}, set()
    by_name = {}
    for i, nm in enumerate(names):
        by_name.setdefault(nm, i)
    roots = {i for i in doc['scenes'][doc.get('scene', 0)]['nodes'] if i < len(names)}
    return len(names), by_name, roots


def dag_frame(doc):
    """Rest frame of an exported model: (n_dag, name -> node, roots, parents, local matrices);
    local[k] is the column-vector rest matrix of DAG node k."""
    n_dag, by_name, roots = model_nodes(doc)
    parent, local = {}, []
    for i, nd in enumerate(doc['nodes'][:n_dag]):
        for c in nd.get('children', []):
            parent.setdefault(c, i)
        if 'matrix' in nd:
            local.append(np.array(nd['matrix'], np.float64).reshape(4, 4).T)
        else:
            local.append(trs_matrix(nd.get('translation', [0, 0, 0]), nd.get('rotation', [0, 0, 0, 1]),
                                    nd.get('scale', [1, 1, 1])))
    return n_dag, by_name, roots, [parent.get(k, -1) for k in range(n_dag)], local


def chain_worlds(parents, local):
    """World (model space) matrices of a hierarchy given its local matrices."""
    world = [None] * len(local)

    def get(i):
        if world[i] is None:
            world[i] = local[i] if parents[i] < 0 else get(parents[i]) @ local[i]
        return world[i]

    return [get(i) for i in range(len(local))]


def pose_distance(mo, frame):
    """Median distance between the bones of a motion's first key and the model's rest pose: how
    well the motion was authored for this model (same rig, other size -> large)."""
    n_dag, by_name, roots, parents, local = frame
    posed, hit = list(local), []
    for tr in mo.tracks:
        node = by_name.get(tr.name)
        if node is None or not len(tr):
            continue
        pos, rot, scl = tr.own(0)
        eng = track_matrix(pos, rot, scl)
        posed[node] = (eng @ Y_UP).T if node in roots else eng.T
        hit.append(node)
    if not hit:
        return 0.0
    mw, bw = chain_worlds(parents, posed), chain_worlds(parents, local)
    return float(np.median([np.linalg.norm(mw[i][:3, 3] - bw[i][:3, 3]) for i in hit]))


def match_models(mo, candidates, models=None):
    """The models (sources) a motion fits: at least half of its tracks name DAG nodes, then the
    best coverage and Jaccard index, and among those the ones whose rest pose is nearest."""
    tracks = {tr.name for tr in mo.tracks if len(tr)}
    scored = []
    for src, rel, names in candidates:
        matched = len(tracks & names)
        if matched * 2 >= len(tracks) > 0:
            scored.append((matched / len(tracks), matched / len(tracks | names), src))
    if not scored:
        return []
    cov = max(s[0] for s in scored)
    jac = max(s[1] for s in scored if s[0] == cov)
    top = [s[2] for s in scored if s[0] == cov and s[1] == jac]
    if len(top) > 1:
        dist = {src: pose_distance(mo, models.frame(src)) for src in top}
        top.sort(key=dist.get)
        limit = dist[top[0]] + max(2.0, 0.25 * dist[top[0]])
        top = [src for src in top if dist[src] <= limit]
    return top


def match_report(mo, candidates):
    """Why a motion has no model (a line for unmatched_motions.txt)."""
    if not any(len(tr) for tr in mo.tracks):
        return 'no track has keys'
    tracks = {tr.name for tr in mo.tracks if len(tr)}
    hit, src = max(((len(tracks & names), src) for src, rel, names in candidates), default=(0, ''))
    return 'names no model: best %d of %d tracks in %s' % (hit, len(tracks), os.path.basename(src))


def gltf_values(pos, quat, scale, root):
    """glTF (translation, quaternion, scale) of engine-space samples. The engine stores a node
    matrix as the transpose of the standard rotation (track_matrix), exactly like the rest
    matrices of the models, and export_model hands those to glTF as they are; so glTF takes the
    track quaternion unchanged (the first export conjugated it: every animated model then posed
    upside down). Root nodes get the 180 degree turn about z that export_model applies to their
    rest matrices: (M * F) transposed is F * M transposed, i.e. z180 * q."""
    q = np.array(quat, np.float64)
    t = np.array(pos[:, :3], np.float64)
    if root:
        q = np.array([qmul(Z180, qq) for qq in q])
        t = t * np.array([-1.0, -1.0, 1.0])
    norm = np.linalg.norm(q, axis=1)
    q = np.where(norm[:, None] > 1e-12, q / np.maximum(norm, 1e-12)[:, None], np.array([0.0, 0.0, 0.0, 1.0]))
    for i in range(1, len(q)):  # keep neighbouring quaternions on one hemisphere
        if np.dot(q[i - 1], q[i]) < 0:
            q[i] = -q[i]
    s = np.array(scale[:, :3], np.float64)
    s[s <= 1.0] = 1.0
    return t.astype(np.float32), q.astype(np.float32), s.astype(np.float32)


def add_channel(acc, samplers, channels, times_idx, values, interp, node, path):
    if np.all(values == values[0]):
        values = values[:1]
        times_idx = acc.add(np.zeros(1, np.float32), 'SCALAR')
    kind = {1: 'SCALAR', 3: 'VEC3', 4: 'VEC4'}[values.shape[1]]
    samplers.append({'input': times_idx, 'output': acc.add(values, kind), 'interpolation': interp})
    channels.append({'sampler': len(samplers) - 1, 'target': {'node': node, 'path': path}})


def animation(mo, node_of, roots, acc, mode, fps, scale=1.0):
    """glTF animation dict for a motion; node_of maps a track name to a DAG node (None when the
    model has no such node)."""
    samplers, channels, missing = [], [], []
    for tr in mo.tracks:
        node = node_of.get(tr.name)
        if node is None:
            missing.append(tr.name)
            continue
        if not len(tr):
            continue
        times, pos, quat, scl = sample_track(mo, tr, mode, fps)
        t, q, s = gltf_values(pos, quat, scl, node in roots)
        t = t * np.float32(scale)
        interp = 'STEP' if mode == 'game' else 'LINEAR'
        add_channel(acc, samplers, channels, acc.add(times, 'SCALAR'), t, interp, node, 'translation')
        add_channel(acc, samplers, channels, acc.add(times, 'SCALAR'), q, interp, node, 'rotation')
        add_channel(acc, samplers, channels, acc.add(times, 'SCALAR'), s, interp, node, 'scale')
    return {'samplers': samplers, 'channels': channels}, missing


def attach(doc, bin_, clips, mode, fps, scale=1.0):
    """Appends animations to a model's glTF document, in place; clips are (name, source, motion)
    triples. Returns (binary buffer, extras records). The DAG nodes' matrices become translation/
    rotation/scale first, as glTF forbids `matrix` on a node an animation targets."""
    n_dag, by_name, roots = model_nodes(doc)
    stiff = dags_to_trs(doc, n_dag)
    if stiff:
        print('  warning: sheared matrices kept, their nodes are not animated: %s' % ', '.join(str(n) for n in stiff[:5]))
    by_name = {}  # only nodes without a matrix can be targeted
    for i, nm in enumerate(doc['extras']['i3d']['nodeNames'][:n_dag]):
        if 'matrix' not in doc['nodes'][i]:
            by_name.setdefault(nm, i)
    acc = Accessors(doc, bin_)
    records = []
    for name, source, mo in clips:
        anim, missing = animation(mo, by_name, roots, acc, mode, fps, scale)
        anim['name'] = name
        doc.setdefault('animations', []).append(anim)
        records.append({'name': name, 'source': source, 'mode': mode, 'missingTracks': missing})
        if mode == 'smooth':
            records[-1]['fps'] = fps
        if scale != 1.0:
            records[-1]['scale'] = scale
    return acc.finish(), records


def node_rest_trs(nd):
    """[translation, quaternion, scale] of a node; a sheared matrix keeps only its translation."""
    if 'matrix' not in nd:
        return list(i3d_tool.node_trs(nd))
    trs = matrix_to_trs(nd['matrix'])
    if trs is None:
        m = np.array(nd['matrix'], float).reshape(4, 4).T
        return [m[:3, 3], np.array([0.0, 0.0, 0.0, 1.0]), np.ones(3)]
    return [np.array(v, float) for v in trs]


def sample_channel(times, values, interp, path, t):
    """Value of an animation sampler at time t with the glTF interpolation (cubic splines as linear)."""
    if len(times) < 2 or t <= times[0]:
        return values[0]
    if t >= times[-1]:
        return values[-1]
    k = int(np.searchsorted(times, t, side='right') - 1)
    u = float((t - times[k]) / (times[k + 1] - times[k]))
    if interp == 'STEP':
        return values[k]
    if path == 'rotation':
        q0, q1 = values[k], values[k + 1]
        if np.dot(q0, q1) < 0:
            q1 = -q1
        dot = float(np.dot(q0, q1))
        if dot > 0.9995:
            r = q0 + u * (q1 - q0)
        else:
            th = np.arccos(min(dot, 1.0))
            r = (np.sin((1 - u) * th) * q0 + np.sin(u * th) * q1) / np.sin(th)
        return r / np.linalg.norm(r)
    return values[k] * (1 - u) + values[k + 1] * u


def glb_pose(doc, bin_, anim, t):
    """World (column-vector) matrix of every node at time t of an animation: channels override the
    node's own transform, everything else keeps it."""
    nodes = doc['nodes']
    comp = [node_rest_trs(nd) for nd in nodes]
    if anim is not None:
        for ch in anim['channels']:
            node, path = ch['target'].get('node'), ch['target']['path']
            if node is None or path not in ('translation', 'rotation', 'scale'):
                continue
            s = anim['samplers'][ch['sampler']]
            times = i3d_tool.glb_accessor(doc, bin_, s['input'])[:, 0]
            comp[node][{'translation': 0, 'rotation': 1, 'scale': 2}[path]] = sample_channel(
                times, i3d_tool.glb_accessor(doc, bin_, s['output']), s.get('interpolation', 'LINEAR'), path, t)
    parent = {}
    for i, nd in enumerate(nodes):
        for c in nd.get('children', []):
            parent.setdefault(c, i)
    return chain_worlds([parent.get(i, -1) for i in range(len(nodes))], [trs_matrix(*c) for c in comp])


def cmd_render(args):
    """Posed preview of an exported glb as one contact sheet: a row per time (of --animation, or
    the rest pose), a column per --yaw view."""
    doc, bin_ = i3d_tool.read_glb(args.glb)
    anim = None
    if args.animation:
        anim = next((a for a in doc.get('animations', []) if a.get('name') == args.animation), None)
        if anim is None:
            raise SystemExit('no animation %r in %s (has: %s)' % (
                args.animation, args.glb, ', '.join(a.get('name', '?') for a in doc.get('animations', []))))
    if args.time:
        times = [float(v) for v in args.time.split(',')]
    else:
        end = max(float(i3d_tool.glb_accessor(doc, bin_, s['input'])[:, 0].max()) for s in anim['samplers']) if anim else 0.0
        times = [end * i / (args.frames - 1) for i in range(args.frames)] if end > 0 else [0.0]
    textures = i3d_tool.glb_textures(doc, bin_) if args.textured else None
    frames = []
    for t in times:
        glob = {i: w.T for i, w in enumerate(glb_pose(doc, bin_, anim, t))}  # row-vector form
        frames.append(i3d_tool.glb_triangles_world(doc, bin_, glob, args.textured))
    tri = np.concatenate([f[0] for f in frames])
    if not len(tri):
        raise SystemExit('no triangles')
    bounds = (tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0))
    yaws = [int(y) for y in args.yaw.split(',')]
    rows = []
    for f in frames:
        uv = f[3] if args.textured else None
        textured = np.array([textures[m] is not None for m in f[2]]) & ~np.isnan(uv).any(axis=(1, 2)) if args.textured else None
        rows.append(i3d_tool.render_sheet(f[0], f[1], f[2], args.size, yaws, args.pitch, uv, textures, textured,
                                          args.flip_v, bounds))
    sheet = np.concatenate(rows, axis=0)
    i3d_tool.write_png(args.out, [bytes(r) for r in sheet.reshape(-1, sheet.shape[1] * 3)])
    print('%s: %d triangles, %d times x %d views -> %s' % (args.glb, len(frames[0][0]), len(times), len(yaws), args.out))


# ---- commands -----------------------------------------------------------------------------------
def cmd_info(args):
    for path in args.files:
        mo = Motion(path)
        print('%s: ver %d.%d flags %#x tracks %d duration %.4fs (%d frames at 30 fps) rows %s' % (
            path, mo.ver, mo.rev, mo.flags, len(mo.tracks), mo.duration, int(np.floor(mo.duration * 30)),
            'none' if mo.rows is None else [[round(float(v), 4) for v in r] for r in mo.rows]))
        for tr in mo.tracks:
            print('  %-28s %3d keys  t %.4f..%.4f' % (tr.name, len(tr), tr.times[0], tr.times[-1]) if len(tr) else
                  '  %-28s empty' % tr.name)


def cmd_dump(args):
    mo = Motion(args.file)
    for tr in mo.tracks:
        if args.track and tr.name != args.track:
            continue
        print('== %s (%d keys)' % (tr.name, len(tr)))
        for k in range(len(tr)):
            pos, rot, scl = tr.own(k)
            print('%3d t %.5f rate %.4f  pos %s  quat %s  scale %s' % (
                k, tr.times[k], tr.rates[k], np.round(pos[:3], 5), np.round(rot, 5), np.round(scl[:3], 5)))


def cmd_gltf(args):
    mo = Motion(args.file)
    model = args.model or find_model(mo, args.manifest)
    if model is None:
        raise SystemExit('no model given or found for the tracks of %s (use --model)' % args.file)
    if model.lower().endswith('.glb'):
        doc, bin_ = i3d_tool.read_glb(model)
    else:
        m = i3d_tool.Model(model)
        tex = i3d_tool.TextureLookup(i3d_tool.default_png_root(model))
        rel = os.path.dirname(model).replace(os.sep, '/').split('assets_raw/', 1)[-1]
        doc, bin_, stats, warnings = i3d_tool.export_model(m, tex, rel)
    name = os.path.splitext(os.path.basename(args.file))[0]
    bin_, records = attach(doc, bin_, [(name, os.path.basename(args.file), mo)], args.mode, args.fps, args.scale)
    doc.setdefault('extras', {}).setdefault('i3m', []).extend(records)
    i3d_tool.write_glb(args.out, doc, bin_)
    missing = records[0]['missingTracks']
    print('%s: %d tracks on %s, %d without a node%s' % (
        args.out, len(doc['animations'][-1]['channels']) // 3, os.path.basename(model), len(missing),
        (' (%s)' % ', '.join(missing[:5])) if missing else ''))


def logical(path):
    """Path without the archive variant suffix (.xb9/.xb10/.xb12 -> .xb), and the suffix itself."""
    parts = path.replace(os.sep, '/').split('/')
    for i, part in enumerate(parts):
        m = re.match(r'^(.*\.xb)(\d*)$', part)
        if m:
            parts[i] = m.group(1)
            return '/'.join(parts), m.group(2)
    return '/'.join(parts), ''


def game_of(path):
    """The game directory (assets_raw/<game>/...) of a model or motion path."""
    parts = path.replace(os.sep, '/').split('/')
    return parts[parts.index('assets_raw') + 1] if 'assets_raw' in parts else parts[0]


def clip_name(lg, suffix):
    """Motion name within its model: its path below the archive's data directory."""
    name = lg.split('/data/', 1)[-1]
    return (name[:-4] if name.lower().endswith('.i3m') else name) + ('#xb%s' % suffix if suffix else '')


class ModelSet(object):
    """The models of every game a motion can attach to: (source, output path, DAG node names).
    The source is an exported glb, or the i3r of a model without meshes (locators, camera rigs),
    which is exported only when a motion needs it."""

    def __init__(self, manifest, assets='.'):
        base = os.path.dirname(os.path.abspath(manifest))
        raw = os.path.join(os.path.abspath(assets), 'assets_raw')
        self.games, self.rel, self.frames = collections.defaultdict(list), {}, {}
        with open(manifest, 'r', encoding='utf-8') as fh:
            for row in csv.DictReader(fh, delimiter='\t'):
                if row['glb']:
                    src = os.path.join(base, row['glb'])
                    names = set(model_nodes(read_glb_json(src))[1])
                    rel = row['glb']
                else:
                    src = os.path.join(raw, row['model'])
                    names = set(i3d_tool.Model(src).root_payload()['names'])
                    rel = row['model'][:-4] + '.glb'
                src = src.replace(os.sep, '/')
                self.games[game_of(row['model'])].append((src, rel, names))
                self.rel[src] = rel

    def frame(self, src):
        """Rest frame (for pose_distance); only the tied candidates of a motion are ever loaded."""
        if src not in self.frames:
            if src.lower().endswith('.glb'):
                doc = read_glb_json(src)
            else:
                m = i3d_tool.Model(src)
                m.path = src
                doc = i3d_tool.export_model(m, i3d_tool.TextureLookup(i3d_tool.default_png_root(src)), '')[0]
            self.frames[src] = dag_frame(doc)
        return self.frames[src]

    def load(self, src):
        """(doc, bin_) to attach animations to."""
        if src.lower().endswith('.glb'):
            return i3d_tool.read_glb(src)
        m = i3d_tool.Model(src)
        m.path = src
        tex = i3d_tool.TextureLookup(i3d_tool.default_png_root(src))
        rel_dir = os.path.dirname(src).replace(os.sep, '/').split('assets_raw/', 1)[-1]
        return i3d_tool.export_model(m, tex, rel_dir)[:2]


def find_model(mo, manifest):
    """The model (glb, or i3r without meshes) that fits the motion best, or None."""
    lg, _ = logical(mo.path)
    group = match_models(mo, ModelSet(manifest).games.get(game_of(lg)))
    return group[0] if group else None


def collect_motions(root):
    """logical path -> [(path, archive suffix, md5)] of every motion below <root>/assets_raw."""
    motions = collections.defaultdict(list)
    for dirpath, _, files in os.walk(os.path.join(root, 'assets_raw')):
        for f in files:
            if f.lower().endswith('.i3m'):
                p = os.path.join(dirpath, f)
                lg, suffix = logical(os.path.relpath(p, root))
                with open(p, 'rb') as fh:
                    digest = hashlib.md5(fh.read()).hexdigest()
                motions[lg].append((p, suffix, digest))
    return motions


def cmd_gltf_all(args):
    """Every motion as a glTF animation of the exported models it fits (same game, DAG nodes
    named like its tracks); one glb per such model under out_dir, plus manifest_anim.tsv."""
    out_dir = os.path.abspath(args.out_dir)
    if os.path.isdir(out_dir) and os.listdir(out_dir):
        raise SystemExit('refusing to write into non-empty directory: %s' % out_dir)
    models = ModelSet(args.manifest, args.assets)
    assigned, unmatched = collections.defaultdict(list), []
    distinct, t0 = 0, time.time()
    for lg, variants in sorted(collect_motions(os.path.abspath(args.assets)).items()):
        seen = set()
        candidates = models.games.get(game_of(lg), [])
        for p, suffix, digest in sorted(variants, key=lambda v: (v[1] != '', v[1])):
            if digest in seen:  # the archive variants usually hold the same bytes
                continue
            seen.add(digest)
            mo = Motion(p)
            group = match_models(mo, candidates, models)
            label = lg + ('#xb%s' % suffix if suffix else '')
            if not group:
                unmatched.append((label, match_report(mo, candidates)))
                continue
            distinct += 1
            for src in group:
                assigned[src].append((clip_name(lg, suffix), p))
    os.makedirs(out_dir, exist_ok=True)
    clips_total = partial = 0
    with open(os.path.join(out_dir, 'manifest_anim.tsv'), 'w', encoding='utf-8', newline='\n') as man, \
            open(os.path.join(out_dir, 'unmatched_motions.txt'), 'w', encoding='utf-8', newline='\n') as un:
        un.write('# motions without a fitting model: fewer than half of their key-carrying tracks name DAG nodes of any model of the game\n')
        for label, reason in unmatched:
            un.write('%s\t%s\n' % (label, reason))
        man.write('glb\tmodel\tanimations\tclips\n')
        for src, clips in sorted(assigned.items()):
            doc, bin_ = models.load(src)
            rel = models.rel[src]
            bin_, records = attach(doc, bin_, [(n, os.path.basename(p), Motion(p)) for n, p in clips], args.mode, args.fps)
            doc.setdefault('extras', {}).setdefault('i3m', []).extend(records)
            i3d_tool.write_glb(os.path.join(out_dir, rel), doc, bin_)
            clips_total += len(clips)
            partial += sum(1 for r in records if r['missingTracks'])
            man.write('%s\t%s\t%d\t%s\n' % (rel, rel[:-4] + '.i3r', len(clips), ';'.join(n for n, _ in clips)))
    print('%d models with %d clips (%d with tracks the model lacks), %d distinct motions fitted, %d without a model, %.0f s' % (
        len(assigned), clips_total, partial, distinct, len(unmatched), time.time() - t0))
    for label, reason in unmatched[:20]:
        print('  no model: %s (%s)' % (label, reason))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('info')
    p.add_argument('files', nargs='+')
    p.set_defaults(fn=cmd_info)
    p = sub.add_parser('dump')
    p.add_argument('file')
    p.add_argument('--track')
    p.set_defaults(fn=cmd_dump)
    p = sub.add_parser('gltf')
    p.add_argument('file')
    p.add_argument('out')
    p.add_argument('--model')
    p.add_argument('--mode', choices=['keys', 'game', 'smooth'], default='keys')
    p.add_argument('--fps', type=float, default=60.0)
    p.add_argument('--scale', type=float, default=1.0)
    p.add_argument('--manifest', default='gltf_out/manifest.tsv')
    p.set_defaults(fn=cmd_gltf)
    p = sub.add_parser('gltf-all')
    p.add_argument('out_dir')
    p.add_argument('--mode', choices=['keys', 'game', 'smooth'], default='keys')
    p.add_argument('--fps', type=float, default=60.0)
    p.add_argument('--manifest', default='gltf_out/manifest.tsv')
    p.add_argument('--assets', default='.')
    p.set_defaults(fn=cmd_gltf_all)
    p = sub.add_parser('render')
    p.add_argument('glb')
    p.add_argument('out')
    p.add_argument('--animation', help='clip to pose (default: rest pose)')
    p.add_argument('--time', help='comma separated seconds (default: --frames evenly spaced)')
    p.add_argument('--frames', type=int, default=8)
    p.add_argument('--yaw', default='0,90')
    p.add_argument('--size', type=int, default=200)
    p.add_argument('--pitch', type=float, default=20.0)
    p.add_argument('--textured', action='store_true')
    p.add_argument('--flip-v', action='store_true')
    p.set_defaults(fn=cmd_render)
    args = ap.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()

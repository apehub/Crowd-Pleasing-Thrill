#!/usr/bin/env python3
"""Checks an i3m motion against an i3r model / exported glb: track coverage, motion pose versus
bind pose, bone positions versus the mesh bounds, and the glTF conversion of one frame.

usage: i3m_check.py <i3m> <i3r|glb> [--key K]
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i3d_tool  # noqa: E402
import i3m_tool  # noqa: E402


trs_matrix = i3m_tool.trs_matrix  # the standard column-vector T * R(q) * S



def main():
    mo_path, model_path = sys.argv[1], sys.argv[2]
    key = int(sys.argv[sys.argv.index('--key') + 1]) if '--key' in sys.argv else 0
    mo = i3m_tool.Motion(mo_path)
    Y_UP = np.diag([-1.0, -1.0, 1.0, 1.0])
    if model_path.lower().endswith('.glb'):
        doc, bin_ = i3d_tool.read_glb(model_path)
        n_dag, by_name, roots, parents, local = i3m_tool.dag_frame(doc)   # column-vector rest matrices
        names = [nd.get('name') for nd in doc['nodes'][:n_dag]]
        bind_local = list(local)
        lo = np.array([1e9] * 3)
        hi = -lo
        for mesh in doc['meshes']:
            for prim in mesh['primitives']:
                pos = i3d_tool.glb_accessor(doc, bin_, prim['attributes']['POSITION'])
                lo = np.minimum(lo, pos.min(0))
                hi = np.maximum(hi, pos.max(0))
        gltf = True
    else:
        m = i3d_tool.Model(model_path)
        parents, local, world, name_of = i3d_tool.skeleton(m)
        n_dag = len(parents)
        by_name = {}
        for i, nm in enumerate(name_of.get(k, None) for k in range(n_dag)):
            if nm:
                by_name.setdefault(nm, i)
        roots = {i for i, p in enumerate(parents) if not 0 <= p < n_dag}
        names = [name_of.get(k) for k in range(n_dag)]
        bind_local = [(local[k] @ Y_UP).T if k in roots else local[k].T for k in range(n_dag)]  # as export_model
        lo = hi = None
        gltf = False
    tracks = [tr for tr in mo.tracks]
    matched = [tr for tr in tracks if tr.name in by_name]
    print('%s: %d tracks, %d match %s (%d DAG nodes); missing: %s' % (
        mo.path, len(tracks), len(matched), os.path.basename(model_path), n_dag,
        [tr.name for tr in tracks if tr.name not in by_name]))
    # motion local matrices in glTF convention for one key of every track
    n = n_dag
    mot_local = list(bind_local)
    conv_err = 0.0
    worst = None
    for tr in matched:
        k = min(key, len(tr) - 1)
        pos, rot, scl = tr.own(k)
        eng = i3m_tool.track_matrix(pos, rot, scl)
        t, q, s = i3m_tool.gltf_values(pos[None, :], rot[None, :], scl[None, :], by_name[tr.name] in roots)
        g = trs_matrix(t[0], q[0], s[0])
        want = (eng @ Y_UP).T if by_name[tr.name] in roots else eng.T
        err = np.abs(g - want).max()
        if err > conv_err:
            conv_err, worst = err, (tr.name, k, pos, rot, scl, g, want)
        mot_local[by_name[tr.name]] = g
    print('glTF TRS versus transposed engine matrix: max abs diff %.2e' % conv_err)
    if conv_err > 1e-4:
        print('  worst:', worst[0], 'key', worst[1], 'pos', worst[2], 'quat', worst[3], '|q| %.5f' % np.linalg.norm(worst[3]),
              'scale', worst[4])
        print(np.round(worst[5], 3))
        print(np.round(worst[6], 3))
    # world chain (glTF column-vector convention) under the motion versus the bind pose
    def chain(loc):
        w = []
        for i in range(n):
            p = parents[i]
            w.append(loc[i] if not 0 <= p < i else w[p] @ loc[i])
        return np.array(w)

    mw = chain(mot_local)
    bw = chain(bind_local)
    for tr in matched[:8]:
        i = by_name[tr.name]
        pos, rot, scl = tr.own(min(key, len(tr) - 1))
        print('  %-18s key %2d  pos %-40s |q| %.4f  scale %s  world %-36s bind world %-36s d %.3f' % (
            tr.name, min(key, len(tr) - 1), np.round(pos[:3], 4), np.linalg.norm(rot), np.round(scl[:3], 3),
            np.round(mw[i][:3, 3], 2), np.round(bw[i][:3, 3], 2), np.linalg.norm(mw[i][:3, 3] - bw[i][:3, 3])))
    d = np.linalg.norm(mw[:, :3, 3] - bw[:, :3, 3], axis=1)
    print('all DAG nodes: world offset from bind pose  median %.3f  max %.3f (%s)' % (
        np.median(d), d.max(), names[int(d.argmax())]))
    if lo is not None:
        inside = np.all((mw[:, :3, 3] >= lo - 1.0) & (mw[:, :3, 3] <= hi + 1.0), axis=1)
        print('mesh bounds %s .. %s; %d/%d bone world positions inside (+1 margin)' % (
            np.round(lo, 1), np.round(hi, 1), inside.sum(), n))
        print('motion bone heights (y) min %.2f max %.2f; mesh y %.2f..%.2f' % (
            mw[:, 1, 3].min(), mw[:, 1, 3].max(), lo[1], hi[1]))
    det = [np.linalg.det(bind_local[i][:3, :3]) for i in range(n)]
    print('bind local rotation determinants: min %.4f max %.4f' % (min(det), max(det)))


if __name__ == '__main__':
    main()

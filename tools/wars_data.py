#!/usr/bin/env python3
"""web/data/wars.json and web/data/models/: what web/wars.html needs of the shooting mini-game (wars).

- the three height maps (.hmp) cut to the play area: height, attribute and normal of every cell as
  binary strings (the field code clamps its queries to +-30, the maps run to about +-50);
- the parameter CSVs of 010_game.xb as rows: label and values (the code addresses rows by index);
- every model of assets_raw/wars as glTF in web/data/models/, in game metres -- the files are
  authored in centimetres and the engine scales them by 0.01 (the height map of field_00 fits the
  field model at 1/100) -- +Y up with X mirrored, as every export of i3d_tool; every copy of a
  draw's parts is exported (the other copies become meshes named '<shape>#<n>'); the models with
  motions carry them as clips (the assignment of gltf_anim_v2/manifest_anim.tsv).

Every path is relative to the workspace root, which is what tools/serve.py hands out.
Both outputs are rewritten on every run.

Usage: python -I wars_data.py
"""
import base64
import csv
import json
import math
import os
import re
import struct
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i3d_tool  # noqa: E402
import i3m_tool  # noqa: E402
from web_index import ROOT, read_tsv  # noqa: E402

GAME = 'wars'
SCALE = 0.01            # model units -> game metres
LIMIT = 30.0            # the field code clamps x and z to +-30
LANG = '.xb10'          # zh-TW: the archive of the models (the language archives hold the same models)
MODELS = 'web/data/models'
TABLES = ('game', 'player', 'bullet', 'item', 'medal', 'rank', 'grade', 'field', 'camera', 'light',
          'enemy_level', 'enemy_info', 'enemy_param', 'enemy_param_hard')
FPS = 30
OVL = 'extracted/PSP_GAME/USRDIR/wars.ovl'
SOUND_TABLE_VA = 0x089b21e8   # 73 pointers (0x00..0x48): se_game06 (0x00..0x3c), se_system (0x3d..0x40), 0x41..0x45 jingles, 0x46..0x48 bgm
SOUND_COUNT = 0x49
# 0x41..0x45 in fcn.0899f530 call common jingle slots (2, 9, 5, 4, 1); menu jingles from audio/manifest.json (fallback mapping)
JINGLE_SLOTS = {0x41: 'menu/sound/jingle_b.sgd', 0x42: 'menu/sound/jingle_g.sgd', 0x43: 'menu/sound/jingle_c.sgd',
                0x44: 'menu/sound/jingle_f.sgd', 0x45: 'menu/sound/jingle_a.sgd'}


def full(path):
    return os.path.join(ROOT, *path.split('/'))


def encode(arr):
    return base64.b64encode(np.ascontiguousarray(arr).tobytes()).decode('ascii')


def cells(origin, count, cell):
    """Columns (rows) whose square meets [-LIMIT - cell, LIMIT + cell]: the query interpolates
    between column c and c + 1."""
    return max(0, int(np.floor((-LIMIT - cell - origin) / cell))), min(count, int(np.ceil((LIMIT + cell - origin) / cell)) + 1)


def spawns(n, cx, cz):
    """Spawn groups 0..5 for field n from enemy_position{n:02d}_{g:02d}.i3m (fcn.089873f0):
    raw position (cm) -> game (-px*0.01 + cx, -py*0.01, pz*0.01 + cz) -> web (px*0.01 - cx, py*0.01, pz*0.01 + cz);
    row 2 of track_matrix (m20, m21, m22) has m20 negated in game frame, so web forward = (m20, 0, m22), face = atan2(m20, m22)."""
    groups = []
    for g in range(6):
        rel = 'assets_raw/%s/050_enemy_pattern%02d.xb/data/%s/enemy/position/enemy_position%02d_%02d.i3m' % (GAME, n, GAME, n, g)
        mo = i3m_tool.Motion(full(rel))
        pts = []
        for t in mo.tracks:
            m = re.match(r'enemy_(\d+)', t.name)
            if not m:
                continue
            pos, rot, _ = t.own(0)
            mat = i3m_tool.track_matrix(pos, rot, (1.0, 1.0, 1.0))
            x = round(float(pos[0]) * SCALE - cx, 4)
            y = round(float(pos[1]) * SCALE, 4)
            z = round(float(pos[2]) * SCALE + cz, 4)
            face = round(math.atan2(float(mat[2, 0]), float(mat[2, 2])), 5)
            pts.append([int(m.group(1)), x, y, z, face])
        groups.append(pts)
    return groups


def field(n):
    """Height map of field n: header {f32 originX, originZ, i32 nx, nz}, nx * nz f32 heights
    (index ix * nz + iz), nx * nz u8 attributes, nx * nz * 3 i8 normals (times 128)."""
    rel = 'assets_raw/%s/030_field%02d.xb/data/%s/field/field_%02d.hmp' % (GAME, n, GAME, n)
    with open(full(rel), 'rb') as fh:
        b = fh.read()
    ox, oz, nx, nz = struct.unpack_from('<ffii', b, 0)
    # fcn.0898d358 reads the same f32 for all maps. Their sample counts include
    # different margins, not three rescalings of the same 99.2 m rectangle.
    with open(full(OVL), 'rb') as ovl:
        ovl.seek(0x089af3c0 - 0x0896b200)
        cell, = struct.unpack('<f', ovl.read(4))
    h = np.frombuffer(b, '<f4', nx * nz, 16).reshape(nx, nz).astype(np.float64)
    at = np.frombuffer(b, 'u1', nx * nz, 16 + 4 * nx * nz).reshape(nx, nz)
    nm = np.frombuffer(b, 'i1', nx * nz * 3, 16 + 5 * nx * nz).reshape(nx, nz, 3)
    lo, hi = float(h.min()), float(h.max())
    hs = 2.0 ** np.floor(np.log2(32000.0 / max(abs(lo), abs(hi))))   # heights as int16, h = v / hs
    c0, c1 = cells(ox, nx, cell)
    r0, r1 = cells(oz, nz, cell)
    # 089873f0 adds the stage model centre, not the midpoint of the HMP file.
    # The three field models are placed at the origin (0898c278 / 0885792c).
    cx = cz = 0.0
    return dict(file=rel, origin=[ox, oz], center=[round(cx, 5), round(cz, 5)], size=[nx, nz], cell=cell,
                heightRange=[lo, hi], hs=hs, cols=[c0, c1], rows=[r0, r1],
                h=encode(np.round(h[c0:c1, r0:r1] * hs).astype('<i2')),
                attr=encode(at[c0:c1, r0:r1]), normal=encode(nm[c0:c1, r0:r1]),
                spawns=spawns(n, cx, cz))


def tables():
    """Every parameter table as [[label, values...], ...]: the header row stays the first row, a
    value is a number when it reads as one, trailing empty cells are dropped."""
    def number(c):
        for f in (int, float):
            try:
                return f(c)
            except ValueError:
                pass
        return c

    out = {}
    for name in TABLES:
        rel = 'text_utf8/%s/010_game.xb/data/%s/data/%s.csv' % (GAME, GAME, name)
        with open(full(rel), encoding='utf-8-sig', newline='') as fh:
            rows = [[c.strip() for c in r] for r in csv.reader(fh)]
        for r in rows:
            while r and r[-1] == '':
                r.pop()
        out[name] = [[r[0], [number(c) for c in r[1:]]] for r in rows if any(r)]
    return out


def walk(ext):
    """Path below an archive's data directory -> [workspace-relative paths] of every file of that
    kind in assets_raw/wars (the language archives hold the same files)."""
    out = {}
    for dirpath, _, names in os.walk(full('assets_raw/' + GAME)):
        for f in names:
            if f.lower().endswith(ext):
                p = os.path.join(dirpath, f).replace(os.sep, '/')
                out.setdefault(p.split('/data/', 1)[1], []).append(os.path.relpath(p, ROOT).replace(os.sep, '/'))
    return out


def motion_nonempty(rel_path):
    mo = i3m_tool.Motion(full(rel_path))
    return float(mo.duration) > 0 and any(len(t) for t in mo.tracks)


def motions():
    """Logical model path -> [(clip name, motion path, how)].
    Follows wars.ovl loader naming directly for PC (all 18 PC_*.i3m onto PC_00..PC_05), enemies
    (wait/walk/run/attack/start onto *_c*, dead onto *_dead), and robots (robot_NN_{wait,run,attack}
    onto robot_NN), skipping empty 0-frame motions and enemy_position*.i3m; falls back to
    manifest_anim.tsv and same-folder stem matching for all other models."""
    files, shapes = walk('.i3m'), walk('.i3r')
    nearest = lambda paths: min(paths, key=lambda p: (LANG not in p, p))  # noqa: E731
    nonempty = {k: nearest(v) for k, v in files.items() if 'enemy/position/' not in k and motion_nonempty(nearest(v))}
    out, used = {}, set()

    def add(lg, name, path, how):
        clips = out.setdefault(lg, [])
        if name not in [c[0] for c in clips]:
            clips.append((name, path, how))

    # 1. Loader-exact assignment for PC_00..PC_05 (all 18 PC_*.i3m motions from 0x89b2110)
    pc_mots = [(k[:-4], p) for k, p in sorted(nonempty.items()) if k.startswith('wars/pc/motion/PC_')]
    for k, v in sorted(shapes.items()):
        if re.match(r'wars/pc/PC_0[0-5]\.psp\.i3r$', k):
            lg = i3m_tool.logical(v[0])[0]
            for name, path in pc_mots:
                add(lg, name, path, 'loader')
                used.add(name)

    # 2. Loader-exact assignment for enemy models (wait/walk/run/attack/start -> *_c*, dead -> *_dead)
    for k, v in sorted(shapes.items()):
        m = re.match(r'(wars/enemy/enemy_\d\d/lv\d\d)/(enemy_\d\d_lv\d\d)_(c\d\d|dead)\.psp\.i3r$', k)
        if not m:
            continue
        folder, stem, kind = m.groups()
        lg = i3m_tool.logical(v[0])[0]
        states = ('dead',) if kind == 'dead' else ('wait', 'walk', 'run', 'attack', 'start')
        for st in states:
            mk = '%s/%s_%s.i3m' % (folder, stem, st)
            if mk in nonempty:
                add(lg, mk[:-4], nonempty[mk], 'loader')
                used.add(mk[:-4])

    # 3. Loader-exact assignment for robots (robot_NN_{wait,run,attack} -> robot_NN)
    for k, v in sorted(shapes.items()):
        m = re.match(r'(wars/robot)/(robot_\d\d)\.psp\.i3r$', k)
        if not m:
            continue
        folder, stem = m.groups()
        lg = i3m_tool.logical(v[0])[0]
        for st in ('wait', 'run', 'attack'):
            mk = '%s/%s_%s.i3m' % (folder, stem, st)
            if mk in nonempty:
                add(lg, mk[:-4], nonempty[mk], 'loader')
                used.add(mk[:-4])

    # 4. Remaining models: manifest_anim.tsv, then same-folder stem matching
    for r in read_tsv('gltf_anim_v2', 'manifest_anim.tsv'):
        if not r['glb'].startswith(GAME + '/'):
            continue
        lg = 'assets_raw/' + i3m_tool.logical(r['model'])[0]
        if lg in out:
            continue
        for clip in r['clips'].split(';'):
            name = clip.partition('#')[0]
            if name + '.i3m' in nonempty:
                used.add(name)
                add(lg, name, nonempty[name + '.i3m'], 'manifest')
    for key, path in sorted(nonempty.items()):
        name = key[:-4]
        if name in used or name.startswith(('wars/pc/motion/', 'wars/enemy/', 'wars/robot/')):
            continue
        folder, _, base = name.rpartition('/')
        state = base.rpartition('_')[2] if '_' in base else ''
        stem = base[:len(base) - len(state) - 1] if state else base
        exact = [(k, v) for k, v in shapes.items() if k == folder + '/' + base + '.psp.i3r']
        near = [(k, v) for k, v in shapes.items() if k.rpartition('/')[0] == folder and (
            k.endswith('/' + stem + '.psp.i3r') or
            k.rpartition('/')[2].startswith(stem + '_') and k.endswith('_dead.psp.i3r') == (state == 'dead'))]
        for k, v in exact or near:
            add(i3m_tool.logical(v[0])[0], name, path, 'name')
    return out


def audio():
    """Sound table from wars.ovl (0x089b21e8, 73 entries 0x00..0x48) resolved against audio/manifest.json."""
    with open(full(OVL), 'rb') as fh:
        ovl = fh.read()
    base = struct.unpack_from('<I', ovl, 8)[0]
    with open(full('audio/manifest.json'), encoding='utf-8') as fh:
        man = json.load(fh)
    tracks = {}
    for b in sorted(man['banks'], key=lambda b: -len(b['languages'])):
        if b['bank'] in ('se_game06', 'se_system'):
            for t in b['tracks']:
                if t['name'] and t['name'] not in tracks:
                    tracks[t['name']] = dict(file='audio/%s/%s' % (b['directory'], t['file']),
                                             seconds=round(t['seconds'], 3), loop=bool(t['looping']))
    streams = {s['name']: dict(file='audio/' + s['file'], seconds=round(s['samples'] / s['rate'], 3),
                               loop=bool(s['loop'])) for s in man['streams']}

    def cstr(va):
        if va < base or va >= base + len(ovl):
            return ''
        o = va - base
        return ovl[o:ovl.find(b'\x00', o)].decode('ascii', 'replace')

    table = []
    for i in range(SOUND_COUNT):
        va = struct.unpack_from('<I', ovl, SOUND_TABLE_VA - base + 4 * i)[0]
        name = cstr(va)
        entry = None
        if i in JINGLE_SLOTS and JINGLE_SLOTS[i] in streams:
            entry = dict(id=i, name=JINGLE_SLOTS[i], jingleFallback=True, **streams[JINGLE_SLOTS[i]])
        elif name in tracks:
            entry = dict(id=i, name=name, **tracks[name])
        elif name.startswith('data/') and name[5:] in streams:
            entry = dict(id=i, name=name, **streams[name[5:]])
        else:
            entry = dict(id=i, name=name, file=None)
        table.append(entry)
    return dict(table=table, bgm=[table[0x46], table[0x47], table[0x48]])


def sources():
    """Logical model path -> i3r to export: the zh-TW archive's file when there is one, else the
    plain archive's."""
    found = {}
    for paths in walk('.i3r').values():
        for p in paths:
            lg, suffix = i3m_tool.logical(p)
            found.setdefault(lg, {})[suffix] = p
    return [(lg, v.get(LANG[1:]) or v.get('') or sorted(v.values())[0]) for lg, v in sorted(found.items())]


def export(src, clips):
    """One model to web/data/models/, with its motions as clips; returns its index entry."""
    lg, suffix = i3m_tool.logical(os.path.relpath(src, ROOT).replace(os.sep, '/'))
    rel = lg.split('assets_raw/', 1)[1]
    out = full(MODELS + '/' + rel[:-4] + '.glb')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    m = i3d_tool.Model(src)
    tex = i3d_tool.TextureLookup(i3d_tool.default_png_root(src))
    doc, bin_, stats, warnings = i3d_tool.export_model(m, tex, os.path.dirname(src).split('assets_raw/', 1)[-1],
                                                       SCALE, True, True)
    recs = []
    if clips:
        bin_, recs = i3m_tool.attach(doc, bin_, [(name, os.path.basename(path), i3m_tool.Motion(full(path)))
                                                 for name, path, _ in clips], 'keys', 60, SCALE)
    i3d_tool.write_glb(out, doc, bin_)
    if any('mesh' in nd for nd in doc['nodes']):
        corners = i3d_tool.glb_triangles_world(doc, bin_, i3d_tool.glb_worlds(doc))[0].reshape(-1, 3)
        bounds = [np.round(corners.min(axis=0), 4).tolist(), np.round(corners.max(axis=0), 4).tolist()]
    else:
        bounds = None
    parts = lg.split('assets_raw/', 1)[1][:-4].split('/')
    return dict(file='%s/%s.glb' % (MODELS, lg.split('assets_raw/', 1)[1][:-4]), source=lg, archive=parts[1], suffix=suffix,
                folder='/'.join(parts[2:-1]), name=parts[-1][:-4] if parts[-1].endswith('.psp') else parts[-1],
                nodes=len(doc['nodes']), meshes=stats['meshes'],
                vertices=stats['vertices'], triangles=stats['triangles'], materials=stats['materials'],
                images=stats['images'], bytes=os.path.getsize(out),
                variants=sorted({nd['name'] for nd in doc['nodes'] if '#' in nd.get('name', '')}),
                bounds=bounds,
                clips=[dict(name=name, motion=os.path.relpath(full(p), ROOT).replace(os.sep, '/'),
                            frames=round(i3m_tool.Motion(full(p)).duration * FPS, 3), how=how,
                            missingTracks=len(r['missingTracks'])) for (name, p, how), r in zip(clips, recs)],
                warnings=warnings)


def main():
    t0 = time.time()
    fields = [field(n) for n in range(3)]
    clips = motions()
    models = []
    for i, (lg, src) in enumerate(sources()):
        models.append(export(src, clips.get(lg, [])))
        if i % 20 == 19:
            print('  %d models, %.0f s' % (i + 1, time.time() - t0))
    data = dict(source='wars: the .hmp height maps, enemy_position spawn patterns and .i3r/.i3m of assets_raw, the '
                       'PNGs of assets_png, the parameter CSVs of text_utf8, the sound table at 0x089b21e8 of wars.ovl '
                       'and audio/manifest.json; PC/enemy/robot clips follow wars.ovl loader naming (empty 0-frame '
                       'motions omitted); every path is relative to the workspace root',
                fps=FPS, scale=SCALE, limit=LIMIT, fields=fields, tables=tables(), audio=audio(), models=models)
    with open(full('web/data/wars.json'), 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    print('%d fields, %d tables, %d models (%d with %d clips), %.1f MB; written to web/data/wars.json in %.0f s' % (
        len(fields), len(data['tables']), len(models), sum(bool(m['clips']) for m in models),
        sum(len(m['clips']) for m in models), sum(m['bytes'] for m in models) / 1048576.0, time.time() - t0))
    for m in models:
        if m['warnings']:
            print('warning: %s: %s' % (m['name'], '; '.join(m['warnings'])[:200]))


if __name__ == '__main__':
    main()

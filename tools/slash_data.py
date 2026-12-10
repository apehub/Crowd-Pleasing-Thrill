#!/usr/bin/env python3
"""web/data/slash.json and web/data/models/slash/: what web/slash.html needs of the vegetable-cutting
mini-game (slash).

- the three parameter CSVs of 00.xb as rows, numbered the way slash.ovl reads them (the code addresses
  param.csv by row, row 0 being the second line);
- every model of assets_raw/slash as glTF in web/data/models/, in game metres -- the files are authored
  in centimetres and the engine scales them by 0.01 (vegetables are spawned on an 18 x 18 m square) --
  +Y up with X mirrored, as every export of i3d_tool; the models with motions carry them as clips (the
  cook and his weapons the cook's motions, the vegetables the vegetables', a model with motions of its
  own name those; a motion of the same name in several archives gives one clip per archive unless the
  files are the same);
- the sounds: the 138 tracks of se_game04 with the sound-name wrappers of slash.ovl that play them, and
  the three streams (bgm04, the jingles);
- the flipbook textures of the zh-TW archives (.xb10) that the engine animates by swapping the texture.

Every path is relative to the workspace root, which is what tools/serve.py hands out.
Both outputs are rewritten on every run.

Usage: python -I slash_data.py
"""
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
import i3m_tool  # noqa: E402
import ovl_tool  # noqa: E402
from web_index import ROOT  # noqa: E402

GAME = 'slash'
SCALE = 0.01            # model units -> game metres
LANG = '.xb10'          # zh-TW: the archive of the field, the cook and the HUD sheets
FPS = 60                # the game runs its logic at 60 frames a second
MODELS = 'web/data/models'
PARAM = 'text_utf8/slash/00.xb/data/slash/param/'
OVL = 'extracted/PSP_GAME/USRDIR/slash.ovl'
SOUND_LO, SOUND_HI = 0x08992a80, 0x08994d80   # the block of the sound wrappers (one name each)
# the motion archives in load order: a motion of the same name in two of them is the later one's
MOTION_ARCHIVES = ('03_01_motion.xb', '03_02_motion.xb', '05.xb', '06.xb')


def full(path):
    return os.path.join(ROOT, *path.split('/'))


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, '/')


def number(c):
    for f in (int, float):
        try:
            return f(c)
        except ValueError:
            pass
    return c


def read_csv(name):
    with open(full(PARAM + name), encoding='utf-8-sig', newline='') as fh:
        rows = [[c.strip() for c in r] for r in csv.reader(fh)]
    for r in rows:
        while r and r[-1] == '':
            r.pop()
    return rows


def params():
    """param.csv as [group, label, normal, hard] rows: column 2 is the Normal and column 3 the Hard
    value (the overlay copies column 2 of rows 0-49 to one table and column 3 to another); rows from
    50 on have one value only and it goes to both. The header line is dropped, so row 0 is the second
    line of the file, which is how the code addresses the rows."""
    rows = read_csv('param.csv')
    return [[r[0].lstrip('◆'), r[1], number(r[2]), number(r[3]) if len(r) > 3 else number(r[2])] for r in rows[1:] if any(r)]


def levelup():
    """levelup.csv as [level, hits, attackUp]: the hits a level needs and whether the attack count goes up."""
    return [[number(c) for c in r] for r in read_csv('levelup.csv')[1:] if any(r)]


def runspeed():
    """runspeed.csv as [group, label, ratio, forced]: the first row is the walking speed (0.154 m a
    frame), the others the distance of one attack step as a ratio of it, and whether the cook is moved
    however he is oriented ('o') or along his facing ('x'); a label of ゛ means "as the row above"."""
    out = []
    for r in read_csv('runspeed.csv')[1:]:
        if any(r):
            out.append([r[0].lstrip('◆'), r[1], number(r[2]), len(r) > 3 and r[3] == 'o'])
    return out


def archive_of(path):
    """The archive folder of a workspace path: assets_raw/slash/05.xb/data/... -> 05.xb"""
    return path.split('assets_raw/' + GAME + '/', 1)[1].split('/', 1)[0]


def walk(ext):
    """Path below an archive's data directory -> {suffix: path} of every file of that kind in
    assets_raw/slash, the suffix being the language variant of its archive ('' or '.xb10')."""
    out = {}
    for dirpath, _, names in os.walk(full('assets_raw/' + GAME)):
        for f in names:
            if f.lower().endswith(ext):
                p = os.path.join(dirpath, f).replace(os.sep, '/')
                key, suffix = i3m_tool.logical(p.split('assets_raw/', 1)[1])
                out.setdefault(key[:-len(ext)], {})[suffix] = p
    return out


def sources(shapes):
    """Logical path without suffix -> the zh-TW archive's file when there is one, else the plain archive's."""
    return {k: v.get(LANG[1:]) or v.get('') or sorted(v.values())[0] for k, v in sorted(shapes.items())}


# the vegetables' motions, stored in the cook's folder too: they move the Bip01 bones (and the spear yari), never a weapon node
ENEMY_MOTION = re.compile(r'^mot_(wait_0[1-7]|run_0[2-4]|attack_1[3-8]|damage_[0-9]{2}|tojo_00)$')


def pc_motions(motions):
    """The mot_* files of the cook's folder: name -> {archive: path}."""
    out = {}
    for mk, variants in motions.items():
        if below(mk).startswith('data/slash/pc/mot_'):
            path = motion_path(motions, mk)
            out.setdefault(mk.rpartition('/')[2], {})[archive_of(path)] = path
    return out


def digest(path):
    with open(path, 'rb') as fh:
        return hashlib.md5(fh.read()).hexdigest()


def loaded(paths):
    """The archives that hold a motion, in load order (an unknown one first)."""
    return sorted(paths, key=lambda a: MOTION_ARCHIVES.index(a) if a in MOTION_ARCHIVES else -1)


def every_copy(name, paths):
    """A motion stored in several archives: one clip when the files are the same, else one per archive
    ('<name>@<archive>'; the later-loaded one keeps the plain name)."""
    if len({digest(p) for p in paths.values()}) <= 1:
        return [(name, sorted(paths.values())[0], 'same in %d archives' % len(paths))]
    order = loaded(paths)
    return [(name if a == order[-1] else '%s@%s' % (name, a), paths[a], 'last archive' if a == order[-1] else 'earlier archive')
            for a in order]


def clips_for(base, motions, pc):
    """The motions of one model, [(clip name, motion path, how)]; `base` is its path below the archive
    without .psp, `pc` the result of pc_motions.
    - the cook and his five weapons: every mot_* of data/slash/pc that is not a vegetable's. The cook's attack
      motions carry the tracks of the weapon models' own nodes (eff_weapon_01..10, sword_top, fork_01, pan,
      tataki), so the weapons get the same clips and keep those tracks;
    - the vegetables (enemy*): the vegetables' motions, all on enemy03_model_lv0 alone -- the vegetables share
      the cook's skeleton names, so the page plays those clips on every one of them; enemy03 has the spear
      yari as well, which four of the wait / run / attack motions move;
    - anything else: motions of its own name (the items, the effects, the broken vegetables), which may live in
      another archive; the weapon cans' motions carry an _m, the warning banner is mot_warning01_*."""
    name = base.rpartition('/')[2]
    if name == 'pc02_model' or re.match(r'weapon0[1-5]$', name):
        return [c for n in sorted(pc) if not ENEMY_MOTION.match(n) for c in every_copy(n, pc[n])]
    if name == 'enemy03_model_lv0':
        return [(n, pc[n][loaded(pc[n])[-1]], 'vegetable motion') for n in sorted(pc) if ENEMY_MOTION.match(n)]
    by_below = {below(mk): v for mk, v in motions.items()}
    folder = base.rpartition('/')[0]
    wanted = [base]
    if re.match(r'item_w0[1-5]$', name):
        wanted = [folder + '/' + name + '_m']
    elif name == 'warning01':
        wanted = [folder + '/mot_warning01_%02d' % i for i in range(3)]
    return [(w.rpartition('/')[2], motion_path(by_below, w), 'same name') for w in wanted if by_below.get(w)]


def below(key):
    """The part of a logical path below its archive: data/slash/pc/pc02_model.psp"""
    return key.split('.xb/', 1)[1]


def motion_path(motions, key):
    """The plain archive's motion of a path below the archives, else any language variant's; None when there is none."""
    variants = motions.get(key)
    return (variants.get('') or sorted(variants.values())[0]) if variants else None


def export(src, clips):
    """One model to web/data/models/, with its motions as clips; returns its index entry."""
    lg, suffix = i3m_tool.logical(os.path.relpath(src, ROOT).replace(os.sep, '/'))
    rel_dir = lg.split('assets_raw/', 1)[1]
    name = rel_dir.rpartition('/')[2][:-4] if rel_dir.endswith('.i3r') else rel_dir.rpartition('/')[2]
    name = name[:-4] if name.endswith('.psp') else name
    out = full(MODELS + '/' + rel_dir[:-4] + '.glb')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    m = i3d_tool.Model(src)
    tex = i3d_tool.TextureLookup(i3d_tool.default_png_root(src))
    doc, bin_, stats, warnings = i3d_tool.export_model(m, tex, os.path.dirname(src).split('assets_raw/', 1)[-1],
                                                       SCALE, True, True)
    recs = []
    if clips:
        bin_, recs = i3m_tool.attach(doc, bin_, [(cname, os.path.basename(path), i3m_tool.Motion(path))
                                                 for cname, path, _ in clips], 'keys', FPS, SCALE)
        # a weapon keeps only the clips that move one of its nodes
        kept = [(c, r, a) for c, r, a in zip(clips, recs, doc['animations'][-len(clips):]) if a['channels']]
        doc['animations'][-len(clips):] = [a for _, _, a in kept]
        clips, recs = [c for c, _, _ in kept], [r for _, r, _ in kept]
    i3d_tool.write_glb(out, doc, bin_)
    if any('mesh' in nd for nd in doc['nodes']):
        corners = i3d_tool.glb_triangles_world(doc, bin_, i3d_tool.glb_worlds(doc))[0].reshape(-1, 3)
        bounds = [np.round(corners.min(axis=0), 4).tolist(), np.round(corners.max(axis=0), 4).tolist()]
    else:
        bounds = None
    return name, dict(file='%s/%s.glb' % (MODELS, rel_dir[:-4]), source=lg, archive=rel_dir.split('/', 1)[0], suffix=suffix,
                      folder=rel_dir.rpartition('/')[0], nodes=len(doc['nodes']), meshes=stats['meshes'],
                      vertices=stats['vertices'], triangles=stats['triangles'], materials=stats['materials'],
                      images=stats['images'], bytes=os.path.getsize(out),
                      variants=sorted({nd['name'] for nd in doc['nodes'] if '#' in nd.get('name', '')}),
                      bones=[nd['name'] for nd in doc['nodes'] if 'eff_' in nd.get('name', '') or 'weapon' in nd.get('name', '').lower()],
                      bounds=bounds,
                      clips=[dict(name=cname, motion=rel(path), frames=round(i3m_tool.Motion(path).duration * FPS, 3),
                                  how=how, missingTracks=len(r['missingTracks'])) for (cname, path, how), r in zip(clips, recs)],
                      warnings=warnings)


def models():
    shapes, files = walk('.i3r'), walk('.i3m')
    pc = pc_motions(files)
    out = {}
    for key, src in sources(shapes).items():
        base = below(key)
        name, entry = export(src, clips_for(base[:-4] if base.endswith('.psp') else base, files, pc))
        out[name] = entry
    return out


def audio():
    """se_game04 with the overlay's sound wrappers, and the streams."""
    o = ovl_tool.load(full(OVL))
    with open(full('audio/manifest.json'), encoding='utf-8') as fh:
        man = json.load(fh)
    bank = next(b for b in sorted(man['banks'], key=lambda b: -len(b['languages'])) if b['bank'] == 'se_game04')
    tracks = {}
    for t in bank['tracks']:
        if t['name'] and t['name'] not in tracks:
            tracks[t['name']] = dict(name=t['name'], file='audio/%s/%s' % (bank['directory'], t['file']),
                                     seconds=round(t['seconds'], 3), loop=bool(t['looping']))
    # the few names that are not this game's (sys_whistle_end is a common sound)
    others = {}
    for b in sorted(man['banks'], key=lambda b: -len(b['languages'])):
        if b['bank'] != 'se_game04':
            for t in b['tracks']:
                if t['name'] and t['file'] and t['name'] not in others:
                    others[t['name']] = dict(name=t['name'], file='audio/%s/%s' % (b['directory'], t['file']),
                                             seconds=round(t['seconds'], 3), loop=bool(t['looping']), bank=b['bank'])
    streams = {s['name'].split('/', 1)[1]: dict(file='audio/' + s['file'], seconds=round(s['samples'] / s['rate'], 3),
                                                loop=bool(s['loop']), languages=s.get('languages'))
               for s in man['streams'] if s['name'].startswith(GAME + '/')}
    strings = dict(ovl_tool.ascii_strings(o.b, o.base, 3))

    def cstr(va):
        off = o.off(va)
        end = o.b.find(b'\0', off)
        return o.b[off:end].decode('ascii', 'replace') if 0 <= off < end <= len(o.b) else ''

    def refs(start):
        """The addresses a small function builds with lui + addiu/ori."""
        hi, out = {}, []
        for i in range(o.off(start) // 4, o.off(start) // 4 + 0x20):
            w = o.words[i] if i < len(o.words) else 0
            op, rs, rt, imm = w >> 26, (w >> 21) & 31, (w >> 16) & 31, w & 0xffff
            if op == 0x0f:
                hi[rt] = imm << 16
            elif op in (0x09, 0x0d) and rs in hi:
                value = hi[rs] + (imm if op == 0x0d or imm < 0x8000 else imm - 0x10000)
                out.append(value)
                hi.pop(rs, None)
        return out

    wrappers = []
    for start in sorted(ovl_tool.known_starts(o)):
        if not SOUND_LO <= start < SOUND_HI:
            continue
        for va in refs(start):
            name = cstr(va)
            track = tracks.get(name) or tracks.get('04_' + name) or tracks.get('08_' + name) or others.get(name)
            if track:
                wrappers.append(dict(addr='0x%08x' % start, name=name, file=track['file'], seconds=track['seconds'],
                                     bank=track.get('bank')))
    return dict(directory=bank['directory'], tracks=list(tracks.values()), streams=streams, wrappers=wrappers)


def flipbooks():
    """The slash flipbook tracks of the zh-TW archives: material -> {file, dir, default, variants, frames}."""
    with open(full('flipbooks/flipbooks.json'), encoding='utf-8') as fh:
        tracks = json.load(fh)['tracks']
    out = {}
    for t in tracks:
        if t['tat'].startswith(GAME + '/') and LANG[1:] in t['tat'] and t['material'] not in out:
            out[t['material']] = dict(file=t['tat'], dir=t['dir'], default=t['default'], variants=t['variants'],
                                      frames=[[round(time_, 4), v] for time_, v in t['frames']])
    return out


def main():
    t0 = time.time()
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    data = dict(source='slash: the parameter CSVs of text_utf8, the .i3r/.i3m of assets_raw, the PNGs of assets_png, the sound '
                       'wrappers of slash.ovl (0x08992a80..0x08994d80) and audio/manifest.json; every path is relative to the '
                       'workspace root',
                fps=FPS, scale=SCALE, params=params(), levelup=levelup(), runspeed=runspeed(), audio=audio(),
                flipbooks=flipbooks(), models={})
    data['models'] = models()
    with open(full('web/data/slash.json'), 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    models_ = data['models']
    print('%d param rows, %d level rows, %d models (%d with %d clips), %d sound wrappers, %.1f MB; written to web/data/slash.json in %.0f s' % (
        len(data['params']), len(data['levelup']), len(models_), sum(bool(m['clips']) for m in models_.values()),
        sum(len(m['clips']) for m in models_.values()), len(data['audio']['wrappers']),
        sum(m['bytes'] for m in models_.values()) / 1048576.0, time.time() - t0))
    for m in models_.values():
        if m['warnings']:
            print('warning: %s: %s' % (m['file'], '; '.join(m['warnings'])[:200]))


if __name__ == '__main__':
    main()

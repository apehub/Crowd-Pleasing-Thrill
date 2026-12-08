#!/usr/bin/env python3
"""web/data/boxing.json: what web/boxing.html needs of the boxing mini-game, in one place.

- the motion table in the order boxing.ovl names its motions (read from the overlay itself), and
  what every clip does to the fists, measured frame by frame on the animated export of PC00;
- the fifteen boxers: their parts, textures, texture tracks and setting_player.csv rows;
- setting.txt (the game reads it at run time: its section names are in the overlay) and the
  parameter CSVs, as numbers that keep the comments of their rows;
- the ring, the effect models, and the tracks of the boxing sound bank by name.

Every path is relative to the workspace root, which is what tools/serve.py hands out. The file
is rewritten on every run.

Usage: python -I boxing_data.py
"""
import csv
import json
import os
import re
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i3d_tool  # noqa: E402
import tat_tool  # noqa: E402
from web_index import PATH, ROOT, read_tsv  # noqa: E402

BOXING = 'boxing'
OVERLAY = 'extracted/PSP_GAME/USRDIR/boxing.ovl'
SETTING = 'text_utf8/boxing/000_setting.xb/data/boxing/'
BOXER = 'boxing/060_pc00.xb/data/boxing/pc/pc00/body_lva0.psp.glb'
MOTION_ARCHIVES = ('070_motion01.xb', '070_motion02.xb', '070_motion03.xb')
MOTION = re.compile(rb'data/boxing/motion/([a-z0-9]+)/((?:pc\d\d_)?[a-z0-9_]+)\.i3m')
FPS = 30
FISTS = {'L': 'Bip01LHandNub', 'R': 'Bip01RHandNub'}
LOAD_BASE = 0x0896b200          # where the PSP maps boxing.ovl (its first instruction is at +0x80)


def full(path):
    return os.path.join(ROOT, *path.split('/'))


def short(full_name):
    """pc01_atc_face_r01a of boxing/motion/atc/pc01_atc_face_r01a"""
    return full_name.rsplit('/', 1)[-1]


def motions(overlay):
    """The motions boxing.ovl names, in the order its string table lists them, each with the
    archives that hold the file. (075_motion0N_Lady.xb repeats the names with the same bytes.)"""
    seen, out = set(), []
    for m in MOTION.finditer(overlay):
        name, group = m.group(2).decode(), m.group(1).decode()
        if name in seen:
            continue
        seen.add(name)
        holders = [a for a in MOTION_ARCHIVES
                   if os.path.isfile(full('assets_raw/%s/%s/data/boxing/motion/%s/%s.i3m' % (BOXING, a, group, name)))]
        out.append(dict(name=name, group=group, archives=holders))
    return out


def rotation(q):
    x, y, z, w = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def trs(t, r, s):
    m = np.eye(4)
    m[:3, :3] = r * np.asarray(s, float)[None, :]
    m[:3, 3] = t
    return m


class Rig(object):
    """The node tree of an animated export, sampled clip by clip (its nodes carry TRS)."""

    def __init__(self, path):
        with open(path, 'rb') as fh:
            self.doc, self.bin = i3d_tool.read_glb(path)
        self.by_name = {nd.get('name'): i for i, nd in enumerate(self.doc['nodes'])}
        self.rest = [i3d_tool.node_trs(nd) for nd in self.doc['nodes']]
        self.parent = {}
        for i, nd in enumerate(self.doc['nodes']):
            for c in nd.get('children', []):
                self.parent[c] = i
        self.rest_world = self.world([t for t, q, s in self.rest], [rotation(q) for t, q, s in self.rest],
                                     [s for t, q, s in self.rest])

    def accessor(self, i):
        arr = i3d_tool.glb_accessor(self.doc, self.bin, i)
        return arr.reshape(len(arr)) if arr.shape[1] == 1 else arr

    def world(self, ts, rs, ss):
        out = []
        for i in range(len(ts)):
            p = self.parent.get(i)
            out.append(trs(ts[i], rs[i], ss[i]) if p is None else out[p] @ trs(ts[i], rs[i], ss[i]))
        return out

    def frames(self, clip):
        return int(round(max(float(self.accessor(s['input'])[-1]) for s in clip['samplers']) * FPS))

    def sample(self, clip, frame):
        """World matrices at a frame; a node without a track keeps its rest TRS."""
        ts = [t for t, q, s in self.rest]
        rs = [rotation(q) for t, q, s in self.rest]
        for ch in clip['channels']:
            s = clip['samplers'][ch['sampler']]
            times, vals = self.accessor(s['input']), self.accessor(s['output'])
            k = min(max(int(np.searchsorted(times, frame / FPS, side='right')) - 1, 0), len(times) - 1)
            v = vals[k]
            if k < len(times) - 1 and times[k + 1] > times[k]:
                v = v + (vals[k + 1] - v) * (frame / FPS - times[k]) / (times[k + 1] - times[k])
            node, path = ch['target']['node'], ch['target']['path']
            if path == 'translation':
                ts[node] = v
            elif path == 'rotation':
                rs[node] = rotation(v)
            else:                                                   # scales above 1 only (the export's rule)
                rs[node] = rs[node] * np.where(v > 1.0, v, 1.0)[:, None]
        return self.world(ts, rs, [s for t, q, s in self.rest])


def punches(rig):
    """Of every clip (the first of its name): its length, where the fists start, every frame a fist
    is furthest forward (the frames a punch lands), how low the pelvis sinks, and how far the
    pelvis and the head have moved by the last frame. The fists are measured relative to the pelvis
    in the axes of the model: the boxer faces +Z, +Y is up, +X is the boxer's own left."""
    pelvis, head = rig.by_name['Bip01Pelvis'], rig.by_name['Bip01Head']
    fists = {side: rig.by_name[n] for side, n in FISTS.items()}
    clips, seen = [], set()
    for clip in rig.doc['animations']:
        name = short(clip['name'])
        if name in seen:
            continue
        seen.add(name)
        frames = rig.frames(clip)
        w = [rig.sample(clip, f) for f in range(frames + 1)]
        rel = {side: np.array([m[bone][:3, 3] - m[pelvis][:3, 3] for m in w]) for side, bone in fists.items()}
        hits = []
        for side, r in (rel.items() if '_atc_' in name else ()):     # an attack lands where its fist is furthest forward
            last = -4
            for f in range(1, len(r)):
                if (r[f, 2] < r[0, 2] + 12 or r[f, 2] < r[f - 1, 2] or (f + 1 < len(r) and r[f, 2] < r[f + 1, 2])
                        or f - last <= 3):
                    continue
                last = f
                hits.append(dict(f=f, hand=side, xyz=[round(float(v), 1) for v in r[f]]))
        pelvis_y = [float(m[pelvis][1, 3]) for m in w]
        moved = lambda bone: [round(float(v), 1) for v in (w[-1][bone][:3, 3] - w[0][bone][:3, 3])]  # noqa: E731
        clips.append(dict(name=name, full=clip['name'], frames=frames, hits=sorted(hits, key=lambda h: h['f']),
                          start={side: [round(float(v), 1) for v in r[0]] for side, r in rel.items()},
                          pelvisLowest=round(min(pelvis_y), 1), pelvisY=[round(v, 1) for v in pelvis_y],
                          pelvisMoved=moved(pelvis), headMoved=moved(head)))
    return clips


def characters(tables):
    """The boxers of 060_pcNN.xb: their parts (glb paths), textures and texture tracks, and their
    row of setting_player.csv. animated is whether the motions were exported with the body (pc08
    and pc10..pc14 were exported static)."""
    anim = {r['model']: r for r in read_tsv('gltf_anim_v2', 'manifest_anim.tsv')}
    players = {row[0].upper(): row[1:] for row in tables['setting_player']['rows']}
    first = zako(tables)[ZAKO_TYPES[0]][0][1:]          # level 1 of the first type stands in for a column left at 0
    boxers, order = {}, []
    for r in read_tsv('gltf_out', 'manifest.tsv'):
        m = PATH.match(r['model'])
        if m and m['game'] == BOXING and re.match(r'060_pc\d\d$', m['archive']) \
                and re.match(r'pc/pc\d\d$', m['rest'].rpartition('/')[0]):      # not the shadow folder of the archive
            folder = os.path.dirname(r['model'])            # boxing/060_pc00.xb/data/boxing/pc/pc00
            if folder not in boxers:
                boxers[folder], pc = [], m['archive'][4:]
                order.append((folder, pc))
            a = anim.get(r['model'])
            boxers[folder].append(dict(name=r['glb'].rsplit('/', 1)[-1].split('.')[0], glb='gltf_out/' + r['glb'],
                                       file=r['model'].rsplit('/', 1)[-1],
                                       anim='gltf_anim_v2/' + a['glb'] if a else None))
    out = []
    for folder, pc in order:
        parts = boxers[folder]
        textures = sorted(n[:-4] for n in os.listdir(full('assets_png/' + folder)) if n.endswith('.png'))
        faces = {}
        for t in textures:
            m = re.match(r'(?i)face_lv([a-d])\w*_(\d+)$', t)
            if m:
                faces.setdefault(m.group(1), []).append(m.group(2))
        tracks = []
        for n in sorted(os.listdir(full('assets_raw/' + folder))):
            if n.endswith('.tat'):
                for t in tat_tool.read_tracks(full('assets_raw/' + folder + '/' + n)):
                    tracks.append(dict(file=n, material=t['material'], default=t['default'], variants=t['variants'],
                                       frames=t['frames']))
        body = next(p for p in parts if p['name'].lower().startswith('body'))
        label = next((k for k in players if k.startswith(pc.upper())), None)      # PC12（弱ザコ） of setting_player.csv
        row, source = players.get(label) or [], 'setting_player'
        if pc.upper() in ZAKO_LEVELS:
            # the loader in boxing.ovl steps over the PC12-14 rows, so a small-fry boxer's numbers all come
            # from setting_zakopara.csv (its 攻撃倍率 1 / 1.2 / 1.5 written in setting_player.csv are never read)
            row, source = zako_at(tables, ZAKO_LEVELS[pc.upper()]), 'setting_zakopara'
        filled = [i for i, v in enumerate(row) if not v and first[i]]
        out.append(dict(id=pc, label=label, params=[v or first[i] for i, v in enumerate(row)], paramsFilled=filled,
                        paramsSource=source, folder=folder + '/', parts=parts, tracks=tracks, textures='assets_png/' + folder + '/',
                        faceTextures=faces,
                        bodyTextures=[t for t in textures if t.lower().startswith('body_')],
                        otherTextures=[t for t in textures if not re.match(r'(?i)(face|body)_lv', t)],
                        animated=bool(body['anim'])))
    return out


ZAKO_TYPES = ['ノーマル', 'パワー', 'スピード', 'スタミナ']      # the order the first line of setting_zakopara.csv gives
ZAKO_LEVELS = {'PC12': 1, 'PC13': 31, 'PC14': 61}           # the lowest level at which fcn.0898dc88 brings a small fry of that model on


def zako_at(tables, level, kind=ZAKO_TYPES[0]):
    """the row of setting_zakopara.csv for a level (the greatest level row not above it), without its first
    column so that it lines up with a setting_player.csv row. Between two rows the game stretches every
    column towards the next one (fcn.089920c0); the page does that itself, this only serves the three
    levels above, which are rows."""
    return [r for r in zako(tables)[kind] if r[0].isdigit() and int(r[0]) <= level][-1][1:]


def code(overlay):
    """numbers that live in boxing.ovl's own data, read at the addresses its decompile names, so that the
    page does not have to take my word for them. Functions: fcn.08993110 (type), fcn.08992940 (a boss's
    parameters), fcn.089920c0 (a small fry's), fcn.0898dc88 (the next opponent), fcn.0898d854 (the
    result of a fight), fcn.0896c560 (the CPU's decisions)."""
    def ints(addr, n):
        return list(struct.unpack_from('<%di' % n, overlay, addr - LOAD_BASE))

    def floats(addr, n):
        return list(struct.unpack_from('<%df' % n, overlay, addr - LOAD_BASE))

    def lone(addr, n, read):             # the compiler gives every lone constant a slot of eight bytes
        return [read(addr + 8 * i, 1)[0] for i in range(n)]

    return dict(
        loadBase='0x%08x' % LOAD_BASE,
        pcType=ints(0x89b5c08, 15),             # the type of PC00..PC14: which row of setting_bosspara.csv scales it
        pcGrade=ints(0x89b5c58, 15),            # the grade of PC00..PC14; PC00..PC11 are the bosses
        gradeNames=['初級', '中級', '上級'],
        levelCap=ints(0x89b5a08, 1)[0],         # a level never passes this
        bossLevel=lone(0x89b5be0, 2, ints),     # a boss's level is held inside this range
        durabilityMin=lone(0x89b5bc8, 3, ints),       # the least 頭耐久力 / 体耐久力 / ゲージ最大値 after the level arithmetic
        bossTierLevels=10,                      # setting + 0x8fc8: a boss gains its bosspara row once per this many levels
        wholeNumberColumns=[7, 8, 9, 19, 20, 21, 22, 23, 24, 28],      # fcn.089920c0 stretches these as whole numbers
        cpuCooldown=120,                        # frames without a decision after a punch (0x78 of fcn.0896c560)
        cpuComboRandom=3,                       # punches to follow it: 連打頻度 - 1 + rand() % 3
        reactionTiming=[floats(0x89aa050 + 8 * i, 2) for i in range(4)],      # by type: where the CPU's reaction
        #   window opens inside the foe's punch motion, at the lesser and at the greater of two random draws
        historyPeriod=lone(0x89b97e8, 2, floats),
        hitDamageMax=lone(0x89b97c0, 2, floats))      # one hit is held inside these two


SURVIVAL = {'むずかしい解禁レベル': 'hardLevel', 'げきむず解禁レベル': 'exHardLevel', 'ザコ倒しレベル増加量': 'zakoLevelUp',
            'ボス倒しレベル増加量': 'bossLevelUp', 'ラウンド後のＨＰ回復量': 'recover', '１レベル毎の回復増加量': 'recoverPerLevel',
            'ボス倒した後のＨＰ回復量': 'bossRecover', 'ボス当選率（％）': 'bossChance', '１レベル毎の増加率（％）': 'bossChancePerLevel',
            '持っていないキャラを優先する確率': 'preferUnowned', '初級': 'grade0', '中級': 'grade1', '上級': 'grade2'}


def survival(table):
    """setting_survival.csv by the names of its rows; the last three are the lowest level of each grade on
    each of the three difficulties (ふつう, むずかしい, げきむず)"""
    out = {}
    for row in table['rows']:
        name = SURVIVAL.get(row[0].lstrip('/'))
        if name:
            out[name] = row[1] if len(row) == 2 else row[1:4]
    return out


def zako(tables):
    """setting_zakopara.csv: the parameters of the small-fry boxers by level, four blocks of one type
    each. {type: [[level, the same columns as a setting_player row...], ...]}"""
    rows = tables['setting_zakopara']['rows']
    size = len(rows) // len(ZAKO_TYPES)
    return {t: rows[i * size:(i + 1) * size] for i, t in enumerate(ZAKO_TYPES)}


def setting_txt():
    """setting.txt section by section: every number with the comment lines written above it."""
    sections, section, pending = {}, None, []
    with open(full(SETTING + 'setting.txt'), encoding='utf-8-sig') as fh:
        for line in fh:
            s = line.strip()
            if not s:
                continue
            if s.startswith('//'):
                pending.append(s[2:].strip())
                continue
            m = re.match(r'(\w+)\s*\{', s)
            if m:
                section = m.group(1)
                sections[section] = []
                pending = []
                continue
            if s.startswith('}'):
                section, pending = None, []
                continue
            if section is None:
                continue
            value = s.rstrip(',').strip()
            try:
                value = float(value)
            except ValueError:
                print('warning: setting.txt, %s: not a number: %s' % (section, value))
            sections[section].append(dict(value=value, comment=' / '.join(pending)))
            pending = []
    return sections


def numbers(cells):
    out = []
    for c in cells:
        c = c.strip()
        try:
            out.append(float(c) if '.' in c else int(c))
        except ValueError:
            out.append(c)
    return out


def table(name, header_rule):
    """A parameter CSV: {header, rows, notes, groups}, or plain rows when header_rule is None.
    header_rule gives the index of the comment row that names the columns; the row above it
    carries the group titles of some columns."""
    with open(full(SETTING + name), encoding='utf-8-sig', newline='') as fh:
        rows = [r for r in csv.reader(fh) if any(c.strip() for c in r)]
    head = header_rule(rows) if header_rule else None
    if head is None:
        return dict(rows=[[numbers([c])[0] for c in r] for r in rows])
    return dict(header=[c.strip()[2:].strip() for c in rows[head]], rows=table_rows(rows[head + 1:]),
                notes=[' '.join(c.strip()[2:].strip() for c in r if c.strip().startswith('//')) for r in rows[:head]
                       if any(c.strip().startswith('//') for c in r)],
                groups=[[i, c.strip()[2:].strip()] for i, c in enumerate(rows[head - 1]) if c.strip().startswith('//')]
                if head else [])


def table_rows(rows):
    out = []
    for r in rows:
        label = r[0].strip()
        out.append([label[2:].strip() if label.startswith('//') else label] + numbers(r[1:]))
    return out


def parameters():
    return {
        'setting_player': table('setting_player.csv', lambda rows: next(i for i, r in enumerate(rows) if sum(c.startswith('//') for c in r) >= 8)),
        'setting_zakopara': table('setting_zakopara.csv', lambda rows: next(i for i, r in enumerate(rows) if sum(c.startswith('//') for c in r) >= 8)),
        'setting_bosspara': table('setting_bosspara.csv', lambda rows: next(i for i, r in enumerate(rows) if sum(c.startswith('//') for c in r) >= 8)),
        'setting_punchrate': table('setting_punchrate.csv', None),
        'setting_grade': table('setting_grade.csv', None),
        'setting_survival': table('setting_survival.csv', None)}


def audio(overlay):
    with open(full('audio/manifest.json'), encoding='utf-8') as fh:
        m = json.load(fh)
    bank = next(b for b in sorted(m['banks'], key=lambda b: -len(b['languages'])) if b['bank'] == 'se_game03')
    tracks = [dict(name=t['name'], file='audio/%s/%s' % (bank['directory'], t['file']), seconds=round(t['seconds'], 3),
                   loop=bool(t['looping']), inOverlay=t['name'].encode() in overlay) for t in bank['tracks'] if t['name']]
    streams = {s['stream']: dict(file='audio/' + s['file'], seconds=round(s['samples'] / s['rate'], 3), loop=bool(s['loop']))
               for s in m['streams'] if s['name'].startswith(BOXING + '/')}
    return dict(directory=bank['directory'], tracks=tracks, streams=streams)


def models(archive, folder='', lang='.xb'):
    """name -> {glb, anim, clips} of the exports of one boxing archive (a folder's, when given); by
    default those of the plain .xb archive, lang picks a language's ('.xb10' is zh-TW). glb is the
    static export (gltf_out), anim the one with the motions (gltf_anim_v2) when there are any."""
    anim = {r['model']: r for r in read_tsv('gltf_anim_v2', 'manifest_anim.tsv')}
    out = {}
    for r in read_tsv('gltf_out', 'manifest.tsv'):
        m = PATH.match(r['model'])
        folder_ = m['rest'].rpartition('/')[0] if m else ''
        if m and m['game'] == BOXING and m['lang'] == lang and m['archive'] == archive                 and (not folder or folder_.endswith(folder)):
            a = anim.get(r['model'])
            out.setdefault(r['glb'].rsplit('/', 1)[-1].split('.')[0],
                           dict(glb='gltf_out/' + r['glb'], anim='gltf_anim_v2/' + a['glb'] if a else None,
                                clips=a['clips'].split(';') if a else []))
    return out


def flipbooks():
    """The boxing flipbook tracks that are not a boxer's own (the gallery crowd and the count digits)."""
    with open(full('flipbooks/flipbooks.json'), encoding='utf-8') as fh:
        tracks = json.load(fh)['tracks']
    out = {}
    for t in tracks:
        if t['tat'].startswith(BOXING + '/') and not t['tat'].startswith(BOXING + '/060_pc') and t['material'] not in out:
            out[t['material']] = dict(file=t['tat'], dir=t['dir'], default=t['default'], variants=t['variants'],
                                      period=round(t['frames'][1][0] - t['frames'][0][0], 4) if len(t['frames']) > 1 else 0,
                                      frames=[[round(time, 4), v] for time, v in t['frames']])
    return out


def effect_textures():
    """group -> texture names of the boxing effects (assets_png/boxing/050_effect.xb), e.g. punch -> punch01"""
    base = full('assets_png/boxing/050_effect.xb/data/boxing/effect')
    return {d: sorted(n[:-4] for n in os.listdir(os.path.join(base, d)) if n.endswith('.png'))
            for d in sorted(os.listdir(base)) if os.path.isdir(os.path.join(base, d))}


def main():
    with open(full(OVERLAY), 'rb') as fh:
        overlay = fh.read()
    clips = punches(Rig(full('gltf_anim_v2/' + BOXER)))
    table_ = motions(overlay)
    measured = {c['name'] for c in clips}
    missing = [m['name'] for m in table_ if m['name'] not in measured]
    data = dict(
        source='boxing.ovl, gltf_anim_v2, gltf_out, assets_raw (.tat), assets_png, audio and text_utf8 of the '
               'workspace root; every path is relative to it',
        fps=FPS, reference=BOXER, motions=table_, clips=clips, motionsNotExported=missing,
        characters=None, setting=setting_txt(), tables=parameters(),
        stage=dict(ring=models('080_ring', 'ring')['ring0'],
                   gallery=[v['glb'] for k, v in sorted(models('080_ring', 'gallery').items())],
                   boards=models('010_board', 'banner', lang='.xb10'), numbers=models('080_ring', 'number'),
                   shadow=models('060_pc00', 'shadow'), flipbooks=flipbooks()),
        effects=dict(wind=models('050_effect', 'wind'),
                     other={k: v for k, v in models('050_effect').items() if '/wind/' not in v['glb']},
                     textures=effect_textures()),
        audio=audio(overlay))
    data['characters'] = characters(data['tables'])
    data['zako'] = zako(data['tables'])
    data['survival'] = survival(data['tables']['setting_survival'])
    data['code'] = code(overlay)
    with open(full('web/data/boxing.json'), 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    print('%d motions in the overlay table (%d not among the exported clips), %d clips measured, %d characters '
           '(%d animated), %d sound tracks, %d streams; written to web/data/boxing.json' % (
               len(table_), len(missing), len(clips), len(data['characters']),
               sum(c['animated'] for c in data['characters']), len(data['audio']['tracks']), len(data['audio']['streams'])))


if __name__ == '__main__':
    main()

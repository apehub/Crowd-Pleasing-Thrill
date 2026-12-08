#!/usr/bin/env python3
"""One index of everything extracted, for the browser preview: web/index.html and web/boxing.html
read web/data/index.json instead of the separate manifests (the texture list is its own file, it
is only fetched when a page shows textures).

Every path is relative to the workspace root, which is what tools/serve.py hands out, so an entry
gltf_out/boxing/… is fetched as /gltf_out/boxing/… . Both files are rewritten on every run.

Usage: python -I web_index.py [--audio <dir>]     (default audio)
"""
import csv
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = re.compile(r'(?P<game>[^/]+)/(?:[^/]+/)*?(?P<archive>[^/]+?)(?P<lang>\.xb9|\.xb10|\.xb12|\.xb)?/data/(?:(?P=game)/)?(?P<rest>.+)')
LANG = {'.xb9': 'ko', '.xb10': 'zh-TW', '.xb12': 'en'}


def read_tsv(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8', newline='') as fh:
        rows = csv.reader(fh, delimiter='\t')
        head = next(rows)
        return [dict(zip(head, row)) for row in rows if row]


def read_json(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return json.load(fh)


def size(path):
    try:
        return os.path.getsize(os.path.join(ROOT, path))
    except OSError:
        return None


def models():
    """Every model of gltf_out with its numbers; an animated one points at its gltf_anim_v2 file (the first export, gltf_anim, had the
    track rotations inverted and is obsolete)."""
    clips = {r['model']: r for r in read_tsv('gltf_anim_v2', 'manifest_anim.tsv')}
    out = []
    for r in read_tsv('gltf_out', 'manifest.tsv'):
        m = PATH.match(r['model'])
        if not m:
            print('warning: odd model path %s' % r['model'])
            continue
        folder, _, file = m['rest'].rpartition('/')
        row = dict(path=r['model'], game=m['game'], archive=m['archive'], lang=LANG.get(m['lang'], 'default'),
                   folder=folder, file=file, nodes=int(r['nodes']), meshes=int(r['meshes']), vertices=int(r['vertices']),
                   triangles=int(r['triangles']), skins=int(r['skins']), materials=int(r['materials']),
                   images=int(r['images']), variants=int(r['variants']))
        if r['warnings']:
            row['warnings'] = r['warnings']
        if r['model'] in clips:
            row.update(root='gltf_anim_v2', glb=clips[r['model']]['glb'], clips=clips[r['model']]['clips'].split(';'))
        else:
            row.update(root='gltf_out', glb=r['glb'], clips=[])
        row['bytes'] = size(row['root'] + '/' + row['glb'])
        out.append(row)
    return out


def flipbooks():
    if not os.path.isfile(os.path.join(ROOT, 'flipbooks', 'flipbooks.json')):
        return []
    out = read_json('flipbooks', 'flipbooks.json')['tracks']
    for t in out:
        t['frames'] = [[round(time, 4), v] for time, v in t['frames']]
        t['game'] = t['tat'].split('/')[0]
        # the frames that have no image (assets_png lacks some textures of the kick creatures)
        t['missing'] = [v for v in t['variants'] if not size('assets_png/%s/%s.png' % (t['dir'], v))]
    return out


def audio(folder):
    path = os.path.join(ROOT, folder, 'manifest.json')
    if not os.path.isfile(path):
        return dict(note='%s/manifest.json is missing (tools/sgd_tool.py export writes it)' % folder, streams=[], banks=[])
    m = read_json(folder, 'manifest.json')
    base = folder + '/'

    def seconds(samples, rate):
        return round(samples / rate, 3)

    def peak(value):
        return round(value, 4) if isinstance(value, (int, float)) else None

    banks = []
    for b in m['banks']:
        d = base + b['directory'] + '/'
        banks.append(dict(
            name=b['name'], game=b['name'].split('/')[0], directory=b['directory'], languages=b['languages'],
            waves=[dict(index=w['index'], name=w['name'], file=d + w['file'], seconds=seconds(w['samples'], w['rate']),
                        rate=w['rate'], channels=w['channels'], loop=w['loop'], peak=peak(w['peak'])) for w in b['waves']],
            tracks=[dict(name=t['name'], file=d + t['file'] if t['file'] else None, seconds=round(t['seconds'] or 0, 3),
                         looping=t['looping'], sequence=t['sequence'], index=t['index'], peak=peak(t['peak']),
                         steers=t.get('steers')) for t in b['tracks']]))
    return dict(note=m['tracks'],
                streams=[dict(name=s['name'], game=s['name'].split('/')[0], file=base + s['file'], languages=s['languages'],
                              seconds=seconds(s['samples'], s['rate']), rate=s['rate'], channels=s['channels'],
                              loop=s['loop'], peak=peak(s['peak'])) for s in m['streams']],
                banks=banks)


def texts():
    out = []
    for dp, _, fns in os.walk(os.path.join(ROOT, 'text_utf8')):
        for fn in sorted(fns):
            rel = os.path.relpath(os.path.join(dp, fn), ROOT).replace(os.sep, '/')
            out.append(dict(path=rel, bytes=size(rel), game=rel.split('/')[1] if rel.count('/') > 1 else 'menu'))
    dialog = []
    if os.path.isfile(os.path.join(ROOT, 'text_utf8', 'dialog_text.json')):
        dialog = [dict(name=f['name'], copies=f['copies'], languages=dict((l, v['blocks']) for l, v in f['languages'].items()))
                  for f in read_json('text_utf8', 'dialog_text.json')['files']]
    return out, dialog


def pngs():
    out = []
    for dp, _, fns in os.walk(os.path.join(ROOT, 'assets_png')):
        for fn in sorted(fns):
            rel = os.path.relpath(os.path.join(dp, fn), ROOT).replace(os.sep, '/')
            out.append([rel, size(rel)])
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    args = sys.argv[1:]
    folder = args[args.index('--audio') + 1] if '--audio' in args else 'audio'
    m, f, sound = models(), flipbooks(), audio(folder)
    files, dialog = texts()
    textures = pngs()
    games = {}
    for name in ([r['game'] for r in m] + [t['game'] for t in f] + [b['game'] for b in sound['banks']]
                 + [s['game'] for s in sound['streams']] + [r['game'] for r in files]
                 + [p[0].split('/')[1] for p in textures]):
        games.setdefault(name, dict(name=name, models=0, animated=0, flipbooks=0, banks=0, streams=0, texts=0, pngs=0))
    for r in m:
        games[r['game']]['models'] += 1
        games[r['game']]['animated'] += bool(r['clips'])
    for t in f:
        games[t['game']]['flipbooks'] += 1
    for b in sound['banks']:
        games[b['game']]['banks'] += 1
    for s in sound['streams']:
        games[s['game']]['streams'] += 1
    for r in files:
        games[r['game']]['texts'] += 1
    for p in textures:
        games[p[0].split('/')[1]]['pngs'] += 1
    order = sorted(games, key=lambda g: (g == 'menu', g == 'common', g))
    index = dict(
        source='gltf_out, gltf_anim_v2, flipbooks, %s, text_utf8 and assets_png of the workspace root; every path is '
               'relative to it' % folder,
        languages=dict(default='the plain .xb archive', ko='.xb9', **{'zh-TW': '.xb10'}, en='.xb12'),
        games=[games[g] for g in order], models=m, flipbooks=f, audio=sound, dialog=dialog, texts=files)
    out = os.path.join(ROOT, 'web', 'data')
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, 'index.json'), 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(index, fh, ensure_ascii=False, separators=(',', ':'))
        fh.write('\n')
    with open(os.path.join(out, 'pngs.json'), 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(textures, fh, ensure_ascii=False, separators=(',', ':'))
        fh.write('\n')
    print('%d games, %d models (%d animated), %d flipbook tracks, %d streams, %d banks, %d text files; %d textures '
           'in pngs.json; written to web/data' % (len(order), len(m), sum(bool(r['clips']) for r in m), len(f),
                                                 len(sound['streams']), len(sound['banks']), len(files), len(textures)))


if __name__ == '__main__':
    main()

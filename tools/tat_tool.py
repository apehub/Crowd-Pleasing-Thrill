#!/usr/bin/env python3
"""Reads .tat texture-flipbook tracks: which texture of a model material is shown from which
time on (a blink, a flashing sign, an icon animation). glTF cannot swap textures, so the
tracks are written as a JSON sidecar for the game code instead.

A .tat file is a u32 version (1, 2, 3, 4 or 10; the layout is the same) followed by tracks up to
the end of the file. Track = { u32 len; char name[len]  "material:texture";  u32 count;
count x { u32 len; char name[len] }  the textures;  u32 n; float start;  n x float time;
(n - 1) x u32 variant }. The textures are the <name>.png files next to the model. The track
shows variant 0 from `start`, variant[i] from time[i]; the last time is 0 in every file, an end
marker without a variant. The name before ':' is the material without its state flags, or the
texture a material shows (boxing: "body_lv_0").

usage: tat_tool.py info <tat>...
       tat_tool.py dump <assets_root> --out flipbooks.json
"""
import json
import os
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import i3d_tool  # noqa: E402


def cstr(d, o):
    n, = struct.unpack_from('<I', d, o)
    o += 4
    return d[o:o + n].rstrip(b'\0').decode('latin1'), o + n


def read_tracks(path):
    d = open(path, 'rb').read()
    version, = struct.unpack_from('<I', d, 0)
    o, tracks = 4, []
    while o < len(d):
        name, o = cstr(d, o)
        count, = struct.unpack_from('<I', d, o)
        o += 4
        names = []
        for _ in range(count):
            s, o = cstr(d, o)
            names.append(s)
        n, start = struct.unpack_from('<If', d, o)
        o += 8
        times = struct.unpack_from('<%df' % n, d, o)
        o += 4 * n
        variants = struct.unpack_from('<%dI' % (n - 1), d, o)
        o += 4 * (n - 1)
        if not n or max(variants, default=0) >= count:
            raise ValueError('%s: track %r refers to a texture it does not list' % (path, name))
        material, _, default = name.partition(':')
        tracks.append({'version': version, 'material': material, 'default': default, 'variants': names,
                       'start': start, 'frames': [list(f) for f in zip(times[:-1], variants)], 'end': times[-1]})
    return tracks


class Materials(object):
    """Material names and texture layers of every model, loaded on demand."""

    def __init__(self):
        self.cache = {}

    def of(self, path):
        if path not in self.cache:
            try:
                m = i3d_tool.Model(path)
                infos = [i3d_tool.material_info(m, n) for n in m.walk() if n.type == 0x25]
                self.cache[path] = ({i['name'] for i in infos}, {l['texture'] for i in infos for l in i['layers']})
            except Exception:  # a broken model must not stop the dump
                self.cache[path] = (set(), set())
        return self.cache[path]


def uses(materials, track):
    """Whether a model is the track's: either the track names a material without its leading
    state flags (CullingON__sortOff__body0__sk2000), or the texture a material shows (body_lv_0)."""
    names, textures = materials
    key = track['material']
    by_name = any(n == key or n.endswith('__' + key) for n in names)
    return by_name or key in textures or track['default'] in textures


def cmd_info(args):
    for path in args.file:
        tracks = read_tracks(path)
        print('%s: %d tracks' % (path, len(tracks)))
        for t in tracks:
            print('  %s:%s  variants %s  start %.4f  frames %s' % (
                t['material'], t['default'], t['variants'], t['start'],
                ' '.join('%.4f=%d' % tuple(f) for f in t['frames'])))


def cmd_dump(args):
    root = os.path.abspath(args.assets_root)
    png = i3d_tool.TextureLookup(args.png_root or os.path.join(os.path.dirname(root), 'assets_png'))
    materials, out, no_model, no_png = Materials(), [], 0, 0
    for dp, _, fns in os.walk(root):
        models = [os.path.join(dp, f) for f in fns if f.lower().endswith('.i3r')]
        for fn in sorted(fns):
            if not fn.lower().endswith('.tat'):
                continue
            src = os.path.join(dp, fn)
            rel = os.path.relpath(src, root).replace(os.sep, '/')
            rel_dir = os.path.dirname(rel)
            for t in read_tracks(src):
                used = [os.path.basename(f) for f in models if uses(materials.of(f), t)]
                no_model += not used
                no_png += sum(not png.find(rel_dir, v) for v in t['variants'])
                out.append(dict(t, tat=rel, dir=rel_dir, models=used))
    with open(args.out, 'w', encoding='utf-8', newline='\n') as fh:
        json.dump({'source': 'assets_raw', 'textures': 'assets_png (the <variant>.png of the track directory)',
                   'time': 'seconds; variant 0 from start, variant[i] from time[i]; end is the last word of the track',
                   'tracks': out}, fh, indent=1, ensure_ascii=False)
        fh.write('\n')
    print('%d tracks from %d files written to %s; %d match no material of a model in their directory, %d variants without png' % (
        len(out), len({t['tat'] for t in out}), args.out, no_model, no_png))


def main():
    ap = __import__('argparse').ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('info')
    p.add_argument('file', nargs='+')
    p.set_defaults(fn=cmd_info)
    p = sub.add_parser('dump')
    p.add_argument('assets_root')
    p.add_argument('--out', required=True)
    p.add_argument('--png-root', help='default: assets_png next to assets_root')
    p.set_defaults(fn=cmd_dump)
    args = ap.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Reads .to text tables: the localized strings of the menus and dialogs.

A .to file is "TO1\0", a u32 checksum, a u32 block count (7 in every file), a u32 character
capacity (the longest string of the file), one record per block { u32 tableOffset; u32 count;
u32 maxChars }, and the block tables at tableOffset: absolute u32 offsets to the strings.
The tables follow the records, the strings follow the tables, and every string is
NUL-terminated UTF-8 (not Shift-JIS). '\n' line breaks, '\t', printf arguments and the "Y9"
prefix of the yes / no dialogs are kept as they are.

The files exist only in the language archives: .xb9 Korean, .xb10 Traditional Chinese,
.xb12 English (told from the translated text; a plain .xb archive is a default copy).

usage: to_tool.py info <to>...
       to_tool.py dump <assets_root> --out-dir <dir>    (dialog_text.json + dialog_text.tsv,
                                                          identical tables written once)
"""
import json
import os
import re
import struct
import sys

LANGUAGES = {'9': 'ko', '10': 'zh-TW', '12': 'en'}
ARCHIVE = re.compile(r'\.xb(9|10|12)?/')


def read_text(path):
    """The checksum and the blocks of a .to file, each block a list of strings."""
    d = open(path, 'rb').read()
    if d[:4] != b'TO1\0':
        raise ValueError('%s: not a TO1 text table' % path)
    checksum, count, capacity = struct.unpack_from('<3I', d, 4)
    records, tables = [], []
    for k in range(count):
        table, n, longest = struct.unpack_from('<3I', d, 16 + 12 * k)
        records.append((table, longest))
        tables.append(struct.unpack_from('<%dI' % n, d, table))
    offsets = [o for t in tables for o in t]
    if offsets != sorted(set(offsets)) or offsets[0] < 16 + 16 * count:
        raise ValueError('%s: the string offsets are not ascending' % path)
    strings = []
    for o, end in zip(offsets, offsets[1:] + [len(d)]):
        if not end > o or d[end - 1]:
            raise ValueError('%s: string at %#x is not NUL-terminated' % (path, o))
        strings.append(d[o:end - 1].decode('utf-8'))
    at = {o: i for i, o in enumerate(offsets)}
    blocks = [[strings[at[o]] for o in t] for t in tables]
    longest = [max(map(len, b)) for b in blocks]
    if longest != [l for _, l in records] or max(longest) != capacity:
        raise ValueError('%s: string lengths %s do not match the records %s' % (path, longest, records))
    return checksum, blocks


def cmd_info(args):
    for path in args.file:
        checksum, blocks = read_text(path)
        print('%s: checksum %#x, %d blocks, %d strings' % (path, checksum, len(blocks), sum(map(len, blocks))))
        for k, b in enumerate(blocks):
            for s in b[:args.count]:
                print('  [%d] %s' % (k, s.replace('\n', '\\n').replace('\t', '\\t')))
            if len(b) > args.count:
                print('  [%d] ... %d strings' % (k, len(b)))


def cmd_dump(args):
    root = os.path.abspath(args.assets_root)
    files = {}
    for dp, _, fns in os.walk(root):
        for fn in fns:
            if not fn.lower().endswith('.to'):
                continue
            src = os.path.join(dp, fn)
            rel = os.path.relpath(src, root).replace(os.sep, '/')
            m = ARCHIVE.search(rel)
            if not m:
                sys.exit('%s: not in a .xb archive' % rel)
            language = LANGUAGES.get(m.group(1), m.group(1) or 'default')
            name = rel[:m.start() + 3] + '/' + rel[m.end():]
            files.setdefault(name, {})[language] = read_text(src)
    order = list(LANGUAGES.values()) + sorted({l for f in files.values() for l in f} - set(LANGUAGES.values()))
    copies = {}  # identical tables (the 13 dialogs carry the same text) are written once
    for name, f in sorted(files.items()):
        copies.setdefault(json.dumps(f, ensure_ascii=False), []).append(name)
    out = [dict(name=names[0], copies=len(names),
                languages={l: {'checksum': files[names[0]][l][0], 'blocks': files[names[0]][l][1]}
                           for l in order if l in files[names[0]]}) for names in copies.values()]
    for f in out:
        shapes = {tuple(map(len, b['blocks'])) for b in f['languages'].values()}
        if len(shapes) != 1:
            print('warning: %s: the languages have different block sizes %s' % (f['name'], shapes))
    targets = [os.path.join(args.out_dir, n) for n in ('dialog_text.json', 'dialog_text.tsv')]
    if any(os.path.exists(t) for t in targets):
        sys.exit('not overwriting %s' % ', '.join(t for t in targets if os.path.exists(t)))
    os.makedirs(args.out_dir, exist_ok=True)
    with open(targets[0], 'w', encoding='utf-8', newline='\n') as fh:
        json.dump({'source': 'assets_raw, the language archives (<name>.xb9 / .xb10 / .xb12)',
                   'format': 'TO1 text table, see tools/to_tool.py; strings verbatim UTF-8',
                   'control': "'\\n' line break, '\\t' tab, 'Y9' prefix of the yes / no dialogs, '%s' printf argument",
                   'languages': LANGUAGES, 'files': out}, fh, indent=1, ensure_ascii=False)
        fh.write('\n')
    with open(targets[1], 'w', encoding='utf-8-sig', newline='\n') as fh:
        fh.write('file\tblock\tindex\t%s\n' % '\t'.join(order))
        for f in out:
            for k in range(max(len(b['blocks']) for b in f['languages'].values())):
                for i in range(max(len(b['blocks'][k]) for b in f['languages'].values() if k < len(b['blocks']))):
                    cells = []
                    for l in order:
                        blocks = f['languages'].get(l, {}).get('blocks', [])
                        s = blocks[k][i] if k < len(blocks) and i < len(blocks[k]) else ''
                        cells.append(s.replace('\\', '\\\\').replace('\n', '\\n').replace('\t', '\\t'))
                    fh.write('%s\t%d\t%d\t%s\n' % (f['name'], k, i, '\t'.join(cells)))
    complete = sum(len(f['languages']) == len(order) for f in out)
    print('%d text tables in %d files, %d distinct, %d in all %d languages, written to %s' % (
        sum(len(f['languages']) for f in out), sum(f['copies'] for f in out), len(out), complete, len(order),
        args.out_dir))


def main():
    ap = __import__('argparse').ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('info')
    p.add_argument('file', nargs='+')
    p.add_argument('--count', type=int, default=2, help='strings shown per block')
    p.set_defaults(fn=cmd_info)
    p = sub.add_parser('dump')
    p.add_argument('assets_root')
    p.add_argument('--out-dir', required=True)
    p.set_defaults(fn=cmd_dump)
    args = ap.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()

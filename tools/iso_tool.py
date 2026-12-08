#!/usr/bin/env python3
"""Minimal ISO9660 reader for the PSP UMD image (no third-party deps).

Usage:
  python -I iso_tool.py tree    <iso> [--out FILE]
  python -I iso_tool.py extract <iso> <out_dir> [--include GLOB ...] [--exclude GLOB ...]
  python -I iso_tool.py summary <iso> [--top N]
  python -I iso_tool.py peek    <iso> <path> [<path> ...] [--offset N] [--size N] [--tail N]

Globs are matched with fnmatch against the path without the leading slash,
case-insensitively (e.g. "*/xbdata/*"). Extraction only writes into a new or
empty directory.
"""
import argparse
import fnmatch
import os
import struct
import sys

SECTOR = 2048


class Iso:
    def __init__(self, path):
        self.f = open(path, 'rb')
        pvd = self._read(16 * SECTOR, SECTOR)
        if pvd[1:6] != b'CD001':
            raise SystemExit('not an ISO9660 image (no PVD at sector 16)')
        self.system_id = pvd[8:40].decode('ascii', 'replace').strip()
        self.files = {}  # '/DIR/NAME.EXT' -> [(lba, size, flags), ...] in record order
        root_lba = struct.unpack('<I', pvd[158:162])[0]
        root_size = struct.unpack('<I', pvd[166:170])[0]
        self._walk(root_lba, root_size, '')

    def _read(self, off, size):
        self.f.seek(off)
        return self.f.read(size)

    def _walk(self, lba, size, path):
        data = self._read(lba * SECTOR, size)
        off = 0
        while off < len(data):
            n = data[off]
            if n == 0:  # records never cross a sector boundary
                off = (off // SECTOR + 1) * SECTOR
                continue
            rec = data[off:off + n]
            off += n
            ext = struct.unpack('<I', rec[2:6])[0]
            esz = struct.unpack('<I', rec[10:14])[0]
            flags = rec[25]
            nl = rec[32]
            name = rec[33:33 + nl]
            if nl == 1 and name[0] in (0, 1):  # "." and ".."
                continue
            nm = name.decode('ascii', 'replace').split(';')[0].rstrip('.')
            full = path + '/' + nm
            if flags & 2:
                self._walk(ext, esz, full)
            else:
                # multi-extent files appear as consecutive records with one name
                self.files.setdefault(full, []).append((ext, esz, flags))

    def size(self, path):
        return sum(p[1] for p in self.files[path])

    def read(self, path):
        out = bytearray()
        for ext, esz, _ in self.files[path]:
            out += self._read(ext * SECTOR, esz)
        return bytes(out)


def matches(path, globs):
    rel = path.lstrip('/').lower()
    return any(fnmatch.fnmatchcase(rel, g.lower().lstrip('/')) for g in globs)


def cmd_tree(iso, args):
    lines = ['%s\t%d\t%d' % (p, iso.size(p), iso.files[p][0][0]) for p in sorted(iso.files)]
    text = '\n'.join(lines) + '\n'
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as fh:
            fh.write(text)
        print('wrote %d entries to %s' % (len(lines), args.out))
    else:
        sys.stdout.write(text)


def cmd_extract(iso, args):
    out_dir = os.path.abspath(args.out_dir)
    if os.path.isdir(out_dir) and os.listdir(out_dir):
        raise SystemExit('refusing to extract into non-empty directory: %s' % out_dir)
    total = count = 0
    for p in sorted(iso.files):
        if args.include and not matches(p, args.include):
            continue
        if matches(p, args.exclude):
            continue
        dest = os.path.join(out_dir, *p.strip('/').split('/'))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        data = iso.read(p)
        with open(dest, 'wb') as fh:
            fh.write(data)
        total += len(data)
        count += 1
    print('extracted %d files, %d bytes -> %s' % (count, total, out_dir))


def hexdump(data, base=0):
    for i in range(0, len(data), 16):
        row = data[i:i + 16]
        text = ''.join(chr(c) if 32 <= c < 127 else '.' for c in row)
        print('  %08X  %-48s |%s|' % (base + i, ' '.join('%02x' % c for c in row), text))


def cmd_peek(iso, args):
    """First (and last) bytes of files inside the ISO: container magics without extracting anything."""
    for p in args.paths:
        data = iso.read(p)
        print('== %s (%d bytes)' % (p, len(data)))
        hexdump(data[args.offset:args.offset + args.size], args.offset)
        if args.tail:
            print('  ... tail:')
            hexdump(data[-args.tail:], len(data) - args.tail)


def cmd_summary(iso, args):
    """Totals by extension and by directory: what the game is made of, at a glance."""
    by = {}
    for p in sorted(iso.files):
        e = os.path.splitext(p)[1].lower() or '(none)'
        by.setdefault(e, [0, 0])
        by[e][0] += 1
        by[e][1] += iso.size(p)
    total = sum(v[1] for v in by.values())
    print('%d files, %d bytes (%.1f MB)' % (len(iso.files), total, total / 1048576))
    print('--- by extension:')
    for e, (n, s) in sorted(by.items(), key=lambda kv: -kv[1][1]):
        print('  %-8s %5d files %11d (%8.1f MB)' % (e, n, s, s / 1048576))
    print('--- by directory:')
    by = {}
    for p in sorted(iso.files):
        d = os.path.dirname(p).replace(os.sep, '/').replace('\\', '/')
        by.setdefault(d, [0, 0])
        by[d][0] += 1
        by[d][1] += iso.size(p)
    for d, (n, s) in sorted(by.items(), key=lambda kv: -kv[1][1])[:args.top]:
        print('  %-60s %4d files %11d (%8.1f MB)' % (d, n, s, s / 1048576))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    t = sub.add_parser('tree')
    t.add_argument('iso')
    t.add_argument('--out')
    s = sub.add_parser('summary')
    s.add_argument('iso')
    s.add_argument('--top', type=int, default=60)
    e = sub.add_parser('extract')
    e.add_argument('iso')
    e.add_argument('out_dir')
    e.add_argument('--include', nargs='*', default=[])
    e.add_argument('--exclude', nargs='*', default=[])
    k = sub.add_parser('peek')
    k.add_argument('iso')
    k.add_argument('paths', nargs='+')
    k.add_argument('--offset', type=lambda s: int(s, 0), default=0)
    k.add_argument('--size', type=lambda s: int(s, 0), default=256)
    k.add_argument('--tail', type=lambda s: int(s, 0), default=0)
    args = ap.parse_args()
    iso = Iso(args.iso)
    {'tree': cmd_tree, 'extract': cmd_extract, 'summary': cmd_summary, 'peek': cmd_peek}[args.cmd](iso, args)


if __name__ == '__main__':
    main()

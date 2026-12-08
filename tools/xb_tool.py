#!/usr/bin/env python3
"""Reader for the game's .xb archives (the "Binder"/EXB container), reconstructed from the
decrypted EBOOT: fcn.0881e284 (name lookup), 0881e5e0 (entry lookup), 0881e684 (entry data),
0881ed14/0881edec (Huffman), 0881eedc (LZ), 0881efc8 (block decode). Little-endian throughout.

  u32 magic       0x01006578 ('xe\\0\\1')
  u32 count N
  N x { u32 rawSize, u32 offsetWord }   offsetWord >> 28 = storage type,
                                        offsetWord & 0x0fffffff = word index of the entry's data
  name table block at 8 + 8N: { u32 rawSize, u32 packedSize } + LZ stream of
      records { u8 len, u8 hash, name[len], u8 0 }; "packedSize" counts the whole block
  entry data at offsetWord*4:
    type 3  raw bytes (rawSize)
    type 2  block { rawSize, packedSize, LZ }
    type 1  block { rawSize, packedSize, Huffman }
    type 0  Huffman block whose output is a type-2 block
  A block's packedSize is 0 when its data is stored uncompressed. Otherwise it is only a size
  hint for skipping (the decoders stop at rawSize): LZ blocks count 8 + stream bytes, Huffman
  blocks count the bit stream without the code table header.

Usage:
  python -I xb_tool.py list    <xb> [<xb> ...]
  python -I xb_tool.py extract <xb> <out_dir> [--only NAME]     new or empty directory only
  python -I xb_tool.py extract-all <xbdata_root> <out_root>     every archive + manifest.tsv
  python -I xb_tool.py decode  <xb> <entry index> <out_file>    one entry, raw bytes
  python -I xb_tool.py audit   <dir> [<dir> ...]              decode everything, report totals
"""
import argparse
import os
import struct
import sys

MAGIC = 0x01006578


class FormatError(Exception):
    pass


def lz_decode(src, p, out_size):
    """fcn.0881eedc: LSB tag; 00 = up to 64 literals, 01 = 2-byte match, 1x = 3-byte match."""
    out = bytearray()
    while len(out) < out_size:
        c = src[p]
        p += 1
        if (c & 3) == 0:
            n = (c >> 2) + 1
            out += src[p:p + n]
            p += n
            continue
        if c & 1:
            v = c | (src[p] << 8)
            p += 1
            count = ((v >> 1) & 7) + 3
            dist = v >> 4
        else:
            v = c | (src[p] << 8) | (src[p + 1] << 16)
            p += 2
            count = ((v >> 2) & 0x3FF) + 3
            dist = v >> 12
        pos = len(out)
        if not 0 < dist <= pos:
            raise FormatError('LZ back-reference out of range at %d: dist %d, pos %d' % (p, dist, pos))
        if dist >= count:
            out += out[pos - dist:pos - dist + count]
        else:
            for _ in range(count):
                out.append(out[-dist])
    return bytes(out[:out_size]), p


def _reverse(code, length):
    r = 0
    for _ in range(length):
        r = (r << 1) | (code & 1)
        code >>= 1
    return r


def huffman_table(src, p):
    """fcn.0881ed14: canonical code lengths; returns (1024 entries of length<<8|symbol, data offset).
    Entries with length >= 11 are the escape code: the next 8 bits after 10 are a raw byte."""
    n = src[p]
    p += 1
    table = [0] * 0x400
    code = 0
    for length in range(1, n + 1):
        count = src[p]
        p += 1
        for _ in range(count):
            rev = _reverse(code, length)
            sym = src[p]
            p += 1
            if rev < 0x400:
                entry = (length << 8) | sym
                for idx in range(rev, 0x400, 1 << length):
                    table[idx] = entry
            if length < 11:
                code += 1
        code <<= 1
    if p & 1:
        p += 1
    return table, p


def huffman_decode(src, p, out_size):
    """fcn.0881edec: 16-bit little-endian words into an LSB-first bit buffer."""
    table, p = huffman_table(src, p)
    out = bytearray()
    buf = 0
    bits = 0
    while len(out) < out_size:
        if bits < 16:
            buf |= struct.unpack_from('<H', src, p)[0] << bits
            p += 2
            bits += 16
        entry = table[buf & 0x3FF]
        length = entry >> 8
        if length < 11:
            out.append(entry & 0xFF)
            buf >>= length
            bits -= length
        else:
            buf >>= 10
            bits -= 10
            if bits < 16:
                buf |= struct.unpack_from('<H', src, p)[0] << bits
                p += 2
                bits += 16
            out.append(buf & 0xFF)
            buf >>= 8
            bits -= 8
    return bytes(out), p


def read_block(data, pos, method):
    """fcn.0881efc8: { u32 rawSize, u32 packedSize }; data at +8 is stored when packedSize is 0."""
    raw_size, packed_size = struct.unpack_from('<II', data, pos)
    if packed_size == 0:
        return data[pos + 8:pos + 8 + raw_size], pos + 8 + raw_size
    return method(data, pos + 8, raw_size)


def entry_data(data, raw_size, offset_word):
    kind = offset_word >> 28
    pos = (offset_word & 0x0FFFFFFF) * 4
    if pos >= len(data):
        raise FormatError('entry data offset %d beyond the file' % pos)
    if kind == 3:
        return data[pos:pos + raw_size]
    if kind == 2:
        return read_block(data, pos, lz_decode)[0]
    if kind == 1:
        return read_block(data, pos, huffman_decode)[0]
    if kind == 0:
        inner, _ = read_block(data, pos, huffman_decode)
        return read_block(inner, 0, lz_decode)[0]
    raise FormatError('unknown storage type %d' % kind)


class Xb:
    # The game's Huffman decoder refills 16 bits at a time and so reads up to 2 bytes past a
    # stream that ends exactly on a byte boundary (into the zero padding after the block).
    PAD = b'\0' * 8

    def __init__(self, path):
        self.data = open(path, 'rb').read() + Xb.PAD
        d = self.data
        magic, count = struct.unpack_from('<II', d, 0)
        if magic != MAGIC:
            raise FormatError('%s: not an .xb archive (magic %08x)' % (path, magic))
        self.entries = []  # (name, rawSize, offsetWord)
        for i in range(count):
            raw_size, offset_word = struct.unpack_from('<II', d, 8 + i * 8)
            self.entries.append([None, raw_size, offset_word])
        names, _ = read_block(d, 8 + count * 8, lz_decode)
        pos = 0
        for e in self.entries:
            n = names[pos]
            e[0] = names[pos + 2:pos + 2 + n].decode('ascii', 'replace')
            pos += n + 3
        if pos > len(names):
            raise FormatError('name table overrun')

    def get(self, i):
        _, raw_size, offset_word = self.entries[i]
        out = entry_data(self.data, raw_size, offset_word)
        if len(out) != raw_size:
            raise FormatError('entry %d: got %d bytes, expected %d' % (i, len(out), raw_size))
        return out


def load(path):
    return Xb(path)


def safe_relpath(name):
    parts = [p for p in name.replace('\\', '/').split('/') if p not in ('', '.', '..')]
    if not parts:
        raise FormatError('empty entry name')
    return os.path.join(*parts)


def cmd_list(args):
    for path in args.files:
        xb = load(path)
        print('== %s: %d entries' % (path, len(xb.entries)))
        for i, (name, raw_size, offset_word) in enumerate(xb.entries):
            print('  %4d  type %d  %9d  @%#07x  %s' % (i, offset_word >> 28, raw_size,
                                                       (offset_word & 0x0FFFFFFF) * 4, name))


def cmd_extract(args):
    xb = load(args.xb)
    out_dir = os.path.abspath(args.out_dir)
    if os.path.isdir(out_dir) and os.listdir(out_dir):
        raise SystemExit('refusing to extract into non-empty directory: %s' % out_dir)
    total = 0
    for i, (name, _, _) in enumerate(xb.entries):
        if args.only and name != args.only:
            continue
        out = xb.get(i)
        dest = os.path.join(out_dir, safe_relpath(name))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, 'wb') as fh:
            fh.write(out)
        total += len(out)
        print('  %s (%d bytes)' % (name, len(out)))
    print('extracted %d bytes -> %s' % (total, out_dir))


def cmd_decode(args):
    xb = load(args.xb)
    out = xb.get(args.index)
    with open(args.out_file, 'wb') as fh:
        fh.write(out)
    print('%s: %d bytes -> %s' % (xb.entries[args.index][0], len(out), args.out_file))


def cmd_audit(args):
    """Decode every entry of every archive under the given directories; report failures and totals."""
    kinds = {}
    exts = {}
    errors = []
    files = entries = raw_total = 0
    import time
    t0 = time.time()
    for root in args.dirs:
        for dp, _, fns in os.walk(root):
            for fn in sorted(fns):
                path = os.path.join(dp, fn)
                files += 1
                try:
                    xb = load(path)
                    for i, (name, raw_size, offset_word) in enumerate(xb.entries):
                        out = xb.get(i)
                        entries += 1
                        raw_total += len(out)
                        kind = offset_word >> 28
                        kinds[kind] = kinds.get(kind, 0) + 1
                        ext = os.path.splitext(name)[1].lower()
                        e = exts.setdefault(ext, [0, 0])
                        e[0] += 1
                        e[1] += len(out)
                except Exception as ex:  # report every archive, keep going
                    errors.append('%s: %s' % (path, ex))
    print('%d archives, %d entries, %d bytes decoded in %.0f s' % (files, entries, raw_total, time.time() - t0))
    print('storage types:', ', '.join('type %d: %d' % kv for kv in sorted(kinds.items())))
    print('by extension:')
    for ext, (n, s) in sorted(exts.items(), key=lambda kv: -kv[1][1]):
        print('  %-10s %5d entries %10d bytes' % (ext, n, s))
    print('%d errors' % len(errors))
    for line in errors[:args.show]:
        print('  ' + line)


def cmd_extract_all(args):
    """Decode every archive under root into out_root/<archive path>/<entry name>, plus manifest.tsv."""
    out_root = os.path.abspath(args.out_root)
    if os.path.isdir(out_root) and os.listdir(out_root):
        raise SystemExit('refusing to extract into non-empty directory: %s' % out_root)
    root = os.path.abspath(args.root)
    os.makedirs(out_root, exist_ok=True)
    count = total = 0
    errors = []
    with open(os.path.join(out_root, 'manifest.tsv'), 'w', encoding='utf-8', newline='\n') as mf:
        mf.write('archive\tindex\ttype\tsize\tname\toutput\n')
        for dp, _, fns in os.walk(root):
            for fn in sorted(fns):
                path = os.path.join(dp, fn)
                rel = os.path.relpath(path, root).replace(os.sep, '/')
                try:
                    xb = load(path)
                    base = os.path.join(out_root, rel)
                    for i, (name, raw_size, offset_word) in enumerate(xb.entries):
                        out = xb.get(i)
                        dest = os.path.join(base, safe_relpath(name))
                        os.makedirs(os.path.dirname(dest), exist_ok=True)
                        with open(dest, 'wb') as fh:
                            fh.write(out)
                        mf.write('%s\t%d\t%d\t%d\t%s\t%s/%s\n' % (
                            rel, i, offset_word >> 28, len(out), name, rel, name.replace('\\', '/')))
                        count += 1
                        total += len(out)
                except Exception as ex:
                    errors.append('%s: %s' % (rel, ex))
    print('%d entries, %d bytes -> %s; %d errors' % (count, total, out_root, len(errors)))
    for line in errors[:20]:
        print('  ' + line)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    l = sub.add_parser('list')
    l.add_argument('files', nargs='+')
    e = sub.add_parser('extract')
    e.add_argument('xb')
    e.add_argument('out_dir')
    e.add_argument('--only')
    x = sub.add_parser('extract-all')
    x.add_argument('root')
    x.add_argument('out_root')
    d = sub.add_parser('decode')
    d.add_argument('xb')
    d.add_argument('index', type=int)
    d.add_argument('out_file')
    a = sub.add_parser('audit')
    a.add_argument('dirs', nargs='+')
    a.add_argument('--show', type=int, default=20)
    args = ap.parse_args()
    {'list': cmd_list, 'extract': cmd_extract, 'extract-all': cmd_extract_all, 'decode': cmd_decode,
     'audit': cmd_audit}[args.cmd](args)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""Sony GIM (MIG.00.1PSP) texture decoder to PNG, reconstructed from the game's loader
(fcn.08827480/0882756c/08827ad8) and from the files in assets_raw. Pure Python, no third-party deps.

Layout (little-endian):
  0x00 "MIG.00.1" "PSP\\0" u32 0
  0x10 u32 numChunks, u32 chunksSize, u32 firstChunkOffs (relative to 0x10), u32 0x10
  chunk = { u16 type, u16 flags, u32 size (incl. header), u32 ?, u32 dataOffs }; next = this + size
    type 3   picture: a sub-container (first sub-chunk at +*(chunk+8), end at chunk + size)
      type 4   image info (0x30 bytes) + level table + pixel data
      type 5   palette info (0x30 bytes) + level table + colour data
    type 255 end marker
  image info: u32 0x30; u16 format (0 = RGBA5650, 1 = RGBA5551, 2 = RGBA4444, 3 = RGBA8888,
    4 = Index4, 5 = Index8, 7 = Index32); u16 layout (0 = linear rows, 1 = PSP 16x8-byte tile
    swizzle); u16 width; u16 height; u16 bpp; ...; u32 tableOffs (+0x18); u32 dataOffs (+0x1c);
    u16 levelCount (+0x2a). One u32 per mip level in the table, relative to the info start.
  storage: rows are rounded up to 16 bytes; a swizzled level stores whole 8-row tile rows.
  palette info: same header; u16 colourCount at +8; format 1/2/3.

Usage:
  python -I gim_tool.py info        <gim> [<gim> ...]
  python -I gim_tool.py convert     <gim> <out.png> [--level N] [--scale N]
  python -I gim_tool.py convert-all <assets_root> <out_root> [--filter SUBSTR]   every .gim -> .png
  python -I gim_tool.py check       <assets_root> [--filter SUBSTR]              tally level pitches
"""
import argparse
import collections
import os
import struct
import time
import zlib

CHUNK = '<HHIII'
IMAGE_FORMATS = {0, 1, 2, 3, 4, 5, 7}


def parse(d):
    if d[:12] != b'MIG.00.1PSP\0':
        raise ValueError('not a GIM.PSP file')
    num, size, first, _ = struct.unpack_from('<IIII', d, 0x10)
    pictures = []
    off = 0x10 + first
    end = 0x10 + size
    while off + 16 <= end:
        t, flags, csize, f8, fc = struct.unpack_from(CHUNK, d, off)
        if csize < 16:
            break
        if t == 3:
            subs = []
            so = off + f8
            while so + 16 <= off + csize:
                st, sflags, scsz, sf8, sfc = struct.unpack_from(CHUNK, d, so)
                if scsz < 16:
                    break
                subs.append((st, so + sfc, scsz - sfc))
                so += scsz
            pictures.append(subs)
        off += csize
    return pictures


def info(d, data):
    v = struct.unpack_from('<I8H4I', d, data)
    nlevels = struct.unpack_from('<H', d, data + 0x2a)[0]
    levels = struct.unpack_from('<%dI' % nlevels, d, data + v[10]) if 0x30 <= v[10] <= v[11] and nlevels else ()
    return {'format': v[1], 'layout': v[2], 'width': v[3], 'height': v[4], 'bpp': v[5],
            'data': v[11], 'levels': levels}


def row_pitch(bytewidth):
    """The PSP GE addresses texture rows in 16-byte units: every row is rounded up to 16 bytes."""
    return max(16, (bytewidth + 15) // 16 * 16)


def unswizzle(src, bytewidth, height):
    """PSP texture layout: tiles of 16 bytes x 8 rows, tiles left to right then top to bottom.
    A row narrower than 16 bytes still takes a whole tile column, and the tile rows are complete
    (src holds row_pitch(bytewidth) * ceil(height / 8) * 8 bytes)."""
    bw = row_pitch(bytewidth) // 16
    out = bytearray(bytewidth * height)
    for y in range(height):
        row = y * bytewidth
        base = (y // 8) * bw * 128 + (y % 8) * 16
        out[row:row + min(16, bytewidth)] = src[base:base + min(16, bytewidth)]
        for xb in range(16, bytewidth, 16):
            n = min(16, bytewidth - xb)
            src0 = base + (xb // 16) * 128
            out[row + xb:row + xb + n] = src[src0:src0 + n]
    return bytes(out)


_LUT16 = {}


def lut16(fmt):
    """RGBA8888 bytes for every 16-bit value of a 5650/5551/4444 pixel."""
    if fmt not in _LUT16:
        table = []
        for p in range(65536):
            if fmt == 0:
                table.append(bytes((((p >> 11) & 31) << 3, ((p >> 5) & 63) << 2, (p & 31) << 3, 255)))
            elif fmt == 1:
                table.append(bytes((((p >> 10) & 31) << 3, ((p >> 5) & 31) << 3, (p & 31) << 3, 255 if p & 0x8000 else 0)))
            else:
                table.append(bytes((((p >> 8) & 15) << 4, ((p >> 4) & 15) << 4, (p & 15) << 4, (p >> 12) << 4)))
        _LUT16[fmt] = table
    return _LUT16[fmt]


def decode_pixels(d, start, w, h, bpp, fmt, layout, palette):
    """Rows of RGBA8888 bytes for one mip level."""
    bytewidth = w * bpp // 8
    pitch = row_pitch(bytewidth)
    if layout == 1:
        raw = unswizzle(d[start:start + pitch * ((h + 7) // 8 * 8)], bytewidth, h)
    else:
        raw = b''.join([d[start + y * pitch:start + y * pitch + bytewidth] for y in range(h)])
    if len(raw) < bytewidth * h:
        raise ValueError('pixel data truncated (%d < %d)' % (len(raw), bytewidth * h))
    rows = [raw[y * bytewidth:(y + 1) * bytewidth] for y in range(h)]
    if bpp == 16:
        lut = lut16(fmt)
        return [b''.join(map(lut.__getitem__, struct.unpack('<%dH' % w, row))) for row in rows]
    if bpp == 32:
        out = []
        for row in rows:
            rgba = bytearray(row)
            rgba[0::4], rgba[2::4] = row[2::4], row[0::4]  # stored b, g, r, a
            out.append(bytes(rgba))
        return out
    if bpp == 8:
        if len(palette) < 256:
            palette = list(palette) + [b'\xff\x00\xff\xff'] * (256 - len(palette))
        return [b''.join(map(palette.__getitem__, row)) for row in rows]
    if bpp == 4:
        pal = list(palette) + [b'\xff\x00\xff\xff'] * (16 - len(palette))
        nib = [pal[b & 15] + pal[b >> 4] for b in range(256)]  # low nibble is the left pixel
        return [b''.join(map(nib.__getitem__, row))[:w * 4] for row in rows]
    raise ValueError('unsupported bpp %d' % bpp)


def decode(d, level=0):
    pics = parse(d)
    if not pics:
        raise ValueError('no picture chunk')
    img = pal = None
    for st, data, length in pics[0]:
        if st == 4 and img is None:
            img = (info(d, data), data)
        elif st == 5 and pal is None:
            pal = (info(d, data), data)
    if img is None:
        raise ValueError('no image chunk')
    i, ibase = img
    palette = []
    if pal is not None:
        p, pbase = pal
        prows = decode_pixels(d, pbase + p['data'], p['width'], 1, p['bpp'], p['format'], 0, [])
        palette = [prows[0][k:k + 4] for k in range(0, len(prows[0]), 4)]
    if i['format'] not in IMAGE_FORMATS:
        raise ValueError('unknown pixel format %d' % i['format'])
    if not i['levels']:
        i['levels'] = (i['data'],)
    if level >= len(i['levels']):
        raise ValueError('level %d not present' % level)
    w, h = i['width'] >> level, i['height'] >> level
    w, h = max(1, w), max(1, h)
    rows = decode_pixels(d, ibase + i['levels'][level], w, h, i['bpp'], i['format'], i['layout'], palette)
    return rows, i, pal is not None


def scale_rows(rows, n):
    if n <= 1:
        return rows
    out = []
    for r in rows:
        r = b''.join([r[x:x + 4] * n for x in range(0, len(r), 4)])
        out.extend([r] * n)
    return out


def write_png(path, rows):
    h = len(rows)
    w = len(rows[0]) // 4 if h else 0
    raw = b''.join(b'\0' + r for r in rows)

    def chunk(tag, body):
        return struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body) & 0xFFFFFFFF)
    data = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + \
        chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b'')
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, 'wb') as fh:
        fh.write(data)
    return w, h


def cmd_info(args):
    for p in args.gims:
        d = open(p, 'rb').read()
        for subs in parse(d):
            for st, data, length in subs:
                if st in (4, 5):
                    i = info(d, data)
                    print('%s %s %dx%d fmt %d bpp %d layout %d levels %s' % (
                        os.path.basename(p), 'image' if st == 4 else 'palette', i['width'], i['height'],
                        i['format'], i['bpp'], i['layout'], [hex(x) for x in i['levels']]))


def cmd_convert(args):
    rows, i, has_pal = decode(open(args.gim, 'rb').read(), args.level)
    w, h = write_png(args.out, scale_rows(rows, args.scale))
    print('%s: %dx%d fmt %d layout %d%s -> %s' % (args.gim, w, h, i['format'], i['layout'],
                                                 ' + palette' if has_pal else '', args.out))


def cmd_convert_all(args):
    root = os.path.abspath(args.root)
    out_root = os.path.abspath(args.out_root)
    count = errors = 0
    failed = []
    t0 = time.time()
    for dp, _, fns in os.walk(root):
        for fn in fns:
            if not fn.lower().endswith('.gim'):
                continue
            src = os.path.join(dp, fn)
            rel = os.path.relpath(src, root).replace(os.sep, '/')
            if args.filter and args.filter not in rel:
                continue
            dest = os.path.join(out_root, rel[:-4] + '.png')
            try:
                rows, _, _ = decode(open(src, 'rb').read())
                write_png(dest, rows)
                count += 1
            except Exception as ex:
                errors += 1
                failed.append('%s: %s' % (rel, ex))
            if (count + errors) % 1000 == 0:
                print('  %d done, %d failed, %.0f s' % (count + errors, errors, time.time() - t0), flush=True)
    print('%d converted, %d failed in %.0f s -> %s' % (count, errors, time.time() - t0, out_root))
    for line in failed[:20]:
        print('  ' + line)


def cmd_check(args):
    """Measure the storage pitch of every mip level (span / rows) and tally it against the layout,
    to validate the row model; prints the levels whose pitch is not a plain multiple of 16 bytes."""
    pitch = collections.Counter()
    odd = {}
    files = 0
    for dp, _, fns in os.walk(os.path.abspath(args.root)):
        for fn in fns:
            if not fn.lower().endswith('.gim') or (args.filter and args.filter not in dp):
                continue
            path = os.path.join(dp, fn)
            files += 1
            d = open(path, 'rb').read()
            try:
                for subs in parse(d):
                    for st, data, length in subs:
                        if st != 4:
                            continue
                        i = info(d, data)
                        levels = i['levels'] or (i['data'],)
                        for k, off in enumerate(levels):
                            if not off:
                                continue
                            w, h = max(1, i['width'] >> k), max(1, i['height'] >> k)
                            bytewidth = w * i['bpp'] // 8
                            if k + 1 < len(levels) and levels[k + 1]:
                                span = levels[k + 1] - off
                            else:
                                span = length - off
                            key = (i['layout'], bytewidth % 16 == 0, bytewidth < 16, span // h - bytewidth, span % h)
                            pitch[key] += 1
                            # storage model: 16-byte row units; the swizzled layout stores whole 8-row tiles
                            model = row_pitch(bytewidth) * ((h + 7) // 8 * 8 if i['layout'] else h)
                            if span != model:
                                sig = (i['layout'], w, h, i['bpp'], span)
                                odd[sig] = (odd.get(sig, (0, None))[0] + 1,
                                            odd.get(sig, (0, os.path.relpath(path, args.root)))[1])
            except Exception as ex:
                odd[('error', str(ex))] = (odd.get(('error', str(ex)), (0, None))[0] + 1,
                                           os.path.relpath(path, args.root))
    print('%d files; (layout, bytewidth%%16==0, bytewidth<16, pitch-bytewidth, span%%rows):' % files)
    for k, v in sorted(pitch.items(), key=lambda kv: -kv[1]):
        print('  %-45s %6d' % (k, v))
    print('%d level signatures off the storage model (layout, w, h, bpp, span): count, example' % len(odd))
    for sig, (n, ex) in sorted(odd.items(), key=lambda kv: (kv[0][0] if isinstance(kv[0][0], int) else 99, -kv[1][0]))[:args.show]:
        print('  %-40s %5d  %s' % (sig, n, ex))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    i = sub.add_parser('info')
    i.add_argument('gims', nargs='+')
    c = sub.add_parser('convert')
    c.add_argument('gim')
    c.add_argument('out')
    c.add_argument('--level', type=int, default=0)
    c.add_argument('--scale', type=int, default=1)
    a = sub.add_parser('convert-all')
    a.add_argument('root')
    a.add_argument('out_root')
    a.add_argument('--filter')
    k = sub.add_parser('check')
    k.add_argument('root')
    k.add_argument('--filter')
    k.add_argument('--show', type=int, default=30)
    args = ap.parse_args()
    {'info': cmd_info, 'convert': cmd_convert, 'convert-all': cmd_convert_all, 'check': cmd_check}[args.cmd](args)


if __name__ == '__main__':
    main()

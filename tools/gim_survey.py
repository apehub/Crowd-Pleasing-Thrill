#!/usr/bin/env python3
"""Survey of the .gim textures in assets_raw: field values and size relations (development aid).

Usage: python -I gim_survey.py <assets_root>
"""
import collections
import os
import struct
import sys


def chunks(d, off, end):
    while off < end:
        t, t2, size, f8, fc = struct.unpack_from('<HHIII', d, off)
        yield off, t, t2, size, f8, fc
        off += size


def main():
    root = sys.argv[1]
    imgs = collections.Counter()
    pals = collections.Counter()
    ex = {}
    pex = {}
    for dp, _, fns in os.walk(root):
        for fn in fns:
            if not fn.lower().endswith('.gim'):
                continue
            p = os.path.join(dp, fn)
            d = open(p, 'rb').read()
            cnt, size, first, hsz = struct.unpack_from('<IIII', d, 0x10)
            for off, t, t2, csz, f8, fc in chunks(d, 0x10 + first, 0x10 + size):
                if t != 3:
                    continue
                for so, st, st2, scsz, sf8, sfC in chunks(d, off + f8, off + csz):
                    if st not in (4, 5):
                        continue
                    data = so + sfC
                    h0, fmt, sw, w, h, bpp, fe, f10, f12, f14, f18, f1c, f20 = struct.unpack_from('<I8H4I', d, data)
                    pixbytes = scsz - sfC - f1c
                    expect = w * h * bpp // 8
                    ptrs = struct.unpack_from('<%dI' % max(0, (f1c - f18) // 4), d, data + f18)
                    tail = struct.unpack_from('<4H', d, data + 0x28)
                    if st == 4:
                        key = (fmt, sw, bpp, f10, f12, fe, f18 == 0x30, pixbytes == expect)
                        imgs[key] += 1
                        if pixbytes != expect and key not in ex:
                            ex[key] = (os.path.relpath(p, root)[-70:], w, h, pixbytes, expect, ptrs, tail)
                    else:
                        key = (h0, fmt, sw, w, h, bpp, fe, f10, f12, f14, f18, f1c, scsz - sfC)
                        pals[key] += 1
                        if key not in pex:
                            pex[key] = os.path.relpath(p, root)[-70:]
    print('image variants: (fmt, +6, bpp, +0x10, +0x12, +0xe, single-level, size==w*h*bpp/8)')
    for k, v in sorted(imgs.items(), key=lambda kv: -kv[1]):
        print('  %-60s %5d %s' % (k, v, ex.get(k, '')))
    print('palette variants: (h0, fmt, +6, +8, +0xa, +0xc, +0xe, +0x10, +0x12, +0x14, +0x18, +0x1c, size)')
    for k, v in sorted(pals.items(), key=lambda kv: -kv[1])[:30]:
        print('  %-80s %5d %s' % (k, v, pex[k]))


if __name__ == '__main__':
    main()

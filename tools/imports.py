#!/usr/bin/env python3
"""Import stubs of a PSP executable: which `jal` target is which system function.

The linker's `.lib.stub` section holds one 20-byte entry per library (name, version, flags, entry
length, variable count, function count, NID table, stub table); the stub table then has one
8-byte `jr ra` stub per function, in the same order as the NIDs. The numbers alone say nothing,
so the names come from the import lists of the open-source PSP SDK (BSD licence), kept in
.tools/ref_pspsdk_imports as plain text: IMPORT_FUNC "library", 0xNID, name.

Usage: python -I imports.py <elf> [--ref <dir with *.S>] [--json <file>]
mdis.py annotates `jal` lines with the same table (--ref given, or the directory exists).
"""
import glob
import json
import os
import re
import struct
import sys

REF = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.tools', 'ref_pspsdk_imports')
LINE = re.compile(r'IMPORT_FUNC(?:_WITH_ALIAS)?\s+"([^"]+)",\s*0x([0-9A-Fa-f]+)\s*,\s*(\w+)')


def string(d, off):
    return d[off:d.index(b'\0', off)].decode('ascii', 'replace') if 0 <= off < len(d) else '?'


def segments(d):
    """(vaddr, fileoff, size) of every PT_LOAD segment."""
    phoff, phentsize, phnum = struct.unpack_from('<I', d, 28)[0], struct.unpack_from('<H', d, 42)[0], struct.unpack_from('<H', d, 44)[0]
    return [(s[2], s[1], s[4]) for s in (struct.unpack_from('<8I', d, phoff + i * phentsize) for i in range(phnum)) if s[0] == 1]


def offset(segs, va):
    for v, o, n in segs:
        if v <= va < v + n:
            return o + va - v
    raise ValueError('address %08x is in no load segment' % va)


def section(d, name):
    """(vaddr, fileoff, size) of a section, or None."""
    shoff, shentsize, shnum, shstrndx = (struct.unpack_from('<I', d, 32)[0], struct.unpack_from('<H', d, 46)[0],
                                         struct.unpack_from('<H', d, 48)[0], struct.unpack_from('<H', d, 50)[0])
    headers = [struct.unpack_from('<10I', d, shoff + i * shentsize) for i in range(shnum)]
    if not headers:
        return None
    names = headers[shstrndx]
    for h in headers:
        if string(d, names[4] + h[0]) == name:
            return h[3], h[4], h[5]
    return None


def stubs(path):
    """{stub address: (library, nid, name)} for one executable; names are None without a reference."""
    d = open(path, 'rb').read()
    segs = segments(d)
    table = {}
    at = section(d, '.lib.stub')
    if at is None:
        return table
    for off in range(at[1], at[1] + at[2], 20):
        name, attr, counts, nids, stub = struct.unpack_from('<5I', d, off)
        for k in range(counts >> 16):
            nid = struct.unpack_from('<I', d, offset(segs, nids) + 4 * k)[0]
            table[stub + 8 * k] = (string(d, offset(segs, name)), nid, attr & 0xffff)
    return table


def names(ref=None):
    """{(library, nid): name} from every import list in the reference directory."""
    table = {}
    for path in sorted(glob.glob(os.path.join(ref or REF, '*.S'))):
        text = open(path, encoding='utf-8', errors='replace').read()
        for lib, nid, name in LINE.findall(text):
            table.setdefault((lib, int(nid, 16)), name[2:] if name.startswith('__') else name)
    return table


def table(path, ref=None):
    """{stub address: 'library!name'} with names where the reference has them."""
    known = names(ref) if ref or os.path.isdir(REF) else {}
    result = {}
    for stub, (lib, nid, _version) in stubs(path).items():
        result[stub] = '%s!%s' % (lib, known.get((lib, nid), '%08x' % nid))
    return result


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    args = [a for a in sys.argv[1:] if a.startswith('--')]
    path = sys.argv[1]
    ref = args[args.index('--ref') + 1] if '--ref' in args else None
    rows = table(path, ref)
    unknown = [s for s in sorted(rows) if re.fullmatch(r'[0-9a-f]{8}', rows[s].rsplit('!', 1)[1])]
    for stub in sorted(rows):
        print('%08x  %s' % (stub, rows[stub]))
    print('%d stubs, %d named, unnamed e.g. %s' % (len(rows), len(rows) - len(unknown), ', '.join(rows[s] for s in unknown[:6])),
          file=sys.stderr)
    if '--json' in args:
        with open(args[args.index('--json') + 1], 'x', encoding='utf-8', newline='\n') as fh:
            json.dump(dict(('%08x' % s, n) for s, n in rows.items()), fh, indent=1)
            fh.write('\n')


if __name__ == '__main__':
    main()

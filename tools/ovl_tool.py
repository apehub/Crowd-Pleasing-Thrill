#!/usr/bin/env python3
"""Structural census of the game's .ovl overlay modules (plaintext MIPS32 LE, raw image).

Header (0x80 bytes): "MWO3", u32 id, u32 load base, u32 text size, u32 data size,
u32 bss size, u32 export table start, u32 export table end, module name.
Code starts at file offset 0x80; file_size == text + data + 0x40.

Usage:
  python -I ovl_tool.py info    <ovl> [<ovl> ...]      header + export table + code layout map
  python -I ovl_tool.py exports <ovl>                  exported function addresses
  python -I ovl_tool.py funcs   <ovl> [<ovl> ...]      distinct internal call targets (function-count lower bound)
  python -I ovl_tool.py xcalls <ovl> [<ovl> ...]       calls into the main module (outside the overlay)
  python -I ovl_tool.py tailpatch <ovl> <addr>... [--end X]  rizin commands: a function's tail jumps -> calls
  python -I ovl_tool.py strings <ovl> [--min N]
"""
import argparse
import os
import re
import struct
import sys

HEADER = 0x80
MAGIC = 0x336F574D  # "MWO3"
RAM_LO, RAM_HI = 0x08800000, 0x0C000000


class Ovl:
    def __init__(self, path):
        self.path = path
        self.name = os.path.basename(path)
        with open(path, 'rb') as fh:
            self.b = fh.read()
        (self.magic, self.id, self.base, self.text, self.data, self.bss,
         self.exp_start, self.exp_end) = struct.unpack_from('<8I', self.b, 0)
        self.modname = self.b[0x20:0x80].split(b'\0')[0].decode('ascii', 'replace')
        self.end = self.base + len(self.b)
        self.words = struct.unpack('<%dI' % (len(self.b) // 4), self.b[:len(self.b) // 4 * 4])

    def off(self, addr):
        return addr - self.base

    def exports(self):
        out = []
        a = self.exp_start
        while a + 4 <= self.exp_end and a >= self.base and a < self.end:
            v = struct.unpack_from('<I', self.b, self.off(a))[0]
            if v == 0:
                break
            out.append(v)
            a += 4
        return out

    def in_image(self, addr):
        return self.base <= addr < self.end

    def calls(self):
        """Yield (site, target, kind) for every direct j/jal in the image."""
        for i, w in enumerate(self.words):
            op = w >> 26
            if op in (2, 3):
                pc = self.base + i * 4
                tgt = ((pc + 4) & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
                yield pc, tgt, 'jal' if op == 3 else 'j'


def load(path):
    o = Ovl(path)
    if o.magic != MAGIC:
        raise SystemExit('%s: bad magic %08x (not an MWO3 overlay)' % (o.name, o.magic))
    return o


def ascii_strings(b, base, minlen):
    pat = re.compile(rb'[\x20-\x7e]{%d,}' % minlen)
    for m in pat.finditer(b):
        yield base + m.start(), m.group().decode('ascii')


def is_prologue(w):
    return (w & 0xFFFF0000) == 0x27BD0000 or w == 0x03E00008  # addiu sp,sp,imm | jr ra


def cmd_info(paths, args):
    for p in paths:
        o = load(p)
        exp = o.exports()
        size_ok = len(o.b) == o.text + o.data + 0x40
        print('== %s  id=%d  base=%08x  size=0x%x (%d)' % (o.name, o.id, o.base, len(o.b), len(o.b)))
        print('   text=0x%x data=0x%x bss=0x%x  file==text+data+0x40: %s' % (o.text, o.data, o.bss, size_ok))
        print('   image: %08x..%08x  bss ends: %08x' % (o.base, o.end, o.end + o.bss))
        print('   export table: %08x..%08x  %d exports: %s' % (
            o.exp_start, o.exp_end, len(exp), ' '.join('%08x' % e for e in exp)))
        bad = [e for e in exp if not o.in_image(e)]
        if bad:
            print('   !! exports outside image: %s' % ' '.join('%08x' % e for e in bad))
        # code density per 4 KiB block, measured by direct jumps / sp adjustments / jr ra
        step = 0x1000
        row = ''
        for off in range(0, len(o.b), step):
            ws = o.words[off // 4:(off + step) // 4]
            n = sum(1 for i, w in enumerate(ws)
                    if (w >> 26) in (2, 3) or is_prologue(w))
            frac = n / max(1, len(ws))
            row += '#' if frac > 0.08 else ('+' if frac > 0.015 else '.')
        print('   code density (1 char / 4KiB from base):')
        for i in range(0, len(row), 64):
            print('   %08x %s' % (o.base + i * step, row[i:i + 64]))


def cmd_exports(paths, args):
    for p in paths:
        o = load(p)
        for n, e in enumerate(o.exports()):
            print('%-16s #%02d  %08x  (file 0x%x)' % (o.name, n, e, o.off(e)))


def cmd_xcalls(paths, args):
    for p in paths:
        o = load(p)
        sites = {}
        kinds = {}
        internal = 0
        for site, tgt, kind in o.calls():
            if o.in_image(tgt):
                internal += 1
            elif RAM_LO <= tgt < RAM_HI:
                sites[tgt] = sites.get(tgt, 0) + 1
                kinds[tgt] = kind
            else:
                pass  # data misdecoded as jump
        total = sum(sites.values())
        ext_lo = min(sites) if sites else 0
        ext_hi = max(sites) if sites else 0
        print('== %s: internal direct calls=%d, calls into main module=%d (%d distinct, range %08x..%08x)' % (
            o.name, internal, total, len(sites), ext_lo, ext_hi))
        for tgt, n in sorted(sites.items(), key=lambda kv: -kv[1])[:args.top]:
            print('   %08x  x%-3d %s' % (tgt, n, kinds[tgt]))


def cmd_funcs(paths, args):
    """Lower bound on the function count: distinct internal call targets of direct j/jal."""
    for p in paths:
        o = load(p)
        targets = {}
        for site, tgt, kind in o.calls():
            if o.in_image(tgt) and tgt >= o.base + HEADER and tgt % 4 == 0:
                targets[tgt] = targets.get(tgt, 0) + 1
        exp = set(o.exports())
        print('%-16s distinct internal call targets=%d (exports among them: %d of %d), call sites=%d' % (
            o.name, len(targets), len(exp & targets.keys()), len(exp), sum(targets.values())))


def known_starts(o):
    """Function starts: every internal direct-call target plus the exports."""
    starts = {t for _, t, _ in o.calls() if o.in_image(t) and t >= o.base + HEADER and t % 4 == 0}
    starts.update(e for e in o.exports() if o.in_image(e))
    return starts


def cmd_tailpatch(paths, args):
    """Print rizin commands that turn one function's tail jumps into the main module into calls.

    The decompiler follows a `j` instead of calling: into the unmapped main module it becomes
    halt_baddata(), and into a `jr ra` stub the arguments are dead and vanish. Rewriting the site
    as `jal` (in rizin's io cache, the file is never written) makes it a call with a0-a3 and t0-t3
    as arguments. A `jal` has a fall-through, so when the tail jump is the function's last
    instruction the code at the function's end becomes `jr ra; nop` for this session: decompile one
    function per rizin run. Without --end the end is the next call target or export, which runs
    past functions that are only reached through a pointer.
    """
    o = load(paths[0])
    starts = known_starts(o)
    for a in args.addrs:
        later = [s for s in starts if s > a]
        end = args.end or (min(later) if later else o.end)
        sites = [(site, tgt) for site, tgt, kind in o.calls()
                 if kind == 'j' and a <= site < end and RAM_LO <= tgt < o.base]  # into the main module
        if not sites:
            continue
        cmds = []
        for site, _ in sites:
            w = o.words[(site - o.base) // 4] | 0x04000000  # opcode 2 (j) -> 3 (jal)
            cmds.append('wx %s @ 0x%08x' % (struct.pack('<I', w).hex(), site))
        cmds += ['af+ sub_%08x @ 0x%08x' % (t, t) for t in sorted({t for _, t in sites})]
        if max(s for s, _ in sites) + 8 == end:
            cmds += ['wx 0800e003 @ 0x%08x' % end, 'wx 00000000 @ 0x%08x' % (end + 4)]  # jr ra; nop
        print('; '.join(cmds))


def cmd_strings(paths, args):
    for p in paths:
        o = load(p)
        hits = list(ascii_strings(o.b, o.base, args.min))
        print('== %s: %d ASCII strings >= %d' % (o.name, len(hits), args.min))
        for addr, s in hits[:args.limit]:
            print('   %08x  %s' % (addr, s))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('info', 'exports', 'funcs', 'xcalls', 'strings'):
        s = sub.add_parser(name)
        s.add_argument('ovl', nargs='+')
        if name == 'xcalls':
            s.add_argument('--top', type=int, default=25)
        if name == 'strings':
            s.add_argument('--min', type=int, default=5)
            s.add_argument('--limit', type=int, default=60)
    t = sub.add_parser('tailpatch')
    t.add_argument('ovl', nargs=1)
    t.add_argument('addrs', nargs='+', type=lambda x: int(x, 16), help='function start (hex)')
    t.add_argument('--end', type=lambda x: int(x, 16), help='function end (hex); default: next known start')
    args = ap.parse_args()
    {'info': cmd_info, 'exports': cmd_exports, 'funcs': cmd_funcs, 'xcalls': cmd_xcalls,
     'tailpatch': cmd_tailpatch, 'strings': cmd_strings}[args.cmd](args.ovl, args)


if __name__ == '__main__':
    main()

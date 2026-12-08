#!/usr/bin/env python3
"""Cross-reference strings and constants in a stripped little-endian MIPS ELF (no third-party deps).

Usage:
  python -I mips_refs.py refs    <elf> <str> [<str> ...]   code that loads each string's address
  python -I mips_refs.py xrefs   <elf> <va> [<va> ...]     code that loads each address
  python -I mips_refs.py func    <elf> <va> [<va> ...]     nearest function start at/below each address
  python -I mips_refs.py callers <elf> <va> [<va> ...]     jal sites targeting each address
  python -I mips_refs.py str     <elf> <va> [<va> ...]     NUL-terminated string at each address
  python -I mips_refs.py strings <elf> <regex>             printable strings (>= 4 chars) matching a regex

Addresses are hexadecimal with or without 0x. The binary has no symbols: function starts are jal
targets, code addresses loaded by instructions, and stack-frame prologues (`addiu sp, sp, -N`);
"nearest start at or below" is a heuristic.
"""
import re
import struct
import sys

SP, RA, AT = 29, 31, 1
CALLER_SAVED = {AT, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 24, 25, RA}
# I-type opcodes that write rt
I_WRITES = {0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26,
            0x30, 0x31, 0x33, 0x35, 0x39, 0x3D}
# I-type opcodes whose 16-bit immediate is added (sign-extended) to rs
I_SIGNED = {0x08, 0x09, 0x0A, 0x0B, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x28, 0x29, 0x2A, 0x2B,
            0x2F, 0x30, 0x31, 0x33, 0x35, 0x38, 0x39, 0x3B, 0x3D}
# SPECIAL functs that write rd
R_WRITES = {0x00, 0x02, 0x03, 0x04, 0x06, 0x07, 0x09, 0x10, 0x12, 0x18, 0x19, 0x1A, 0x1B, 0x20, 0x21,
            0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x2A, 0x2B}
OP_NAMES = {0x03: 'jal', 0x02: 'j', 0x09: 'addiu', 0x08: 'addi', 0x0D: 'ori', 0x0C: 'andi', 0x0F: 'lui',
            0x23: 'lw', 0x2B: 'sw', 0x24: 'lbu', 0x2A: 'sb', 0x21: 'lh', 0x25: 'lhu', 0x28: 'sh',
            0x20: 'lb', 0x31: 'lwc1', 0x39: 'swc1', 0x35: 'ldc1', 0x3D: 'sdc1'}


def s16(v):
    return v - 0x10000 if v & 0x8000 else v


class Elf:
    def __init__(self, path):
        self.data = open(path, 'rb').read()
        d = self.data
        if d[:4] != b'\x7fELF' or d[4] != 1 or d[5] != 1:
            raise SystemExit('not a little-endian ELF: %s' % path)
        self.entry, = struct.unpack_from('<I', d, 0x18)
        self.shoff, = struct.unpack_from('<I', d, 0x20)
        shentsize, shnum, shstrndx = struct.unpack_from('<HHH', d, 0x2E)
        raw = [struct.unpack_from('<IIIIII', d, self.shoff + i * shentsize) for i in range(shnum)]
        strtab = raw[shstrndx][4]
        self.sections = []
        for name, typ, flags, addr, offset, size in raw:
            end = d.index(b'\0', strtab + name)
            self.sections.append((d[strtab + name:end].decode(), typ, flags, addr, offset, size))
        self.text = next(s for s in self.sections if s[0] == '.text')
        self.xrefs, self.jal_sites = self._scan()
        self.starts = self._function_starts()

    def alloc(self):
        return [s for s in self.sections if s[2] & 2 and s[1] != 8 and s[5]]

    def va_to_off(self, va):
        for n, typ, flags, addr, offset, size in self.alloc():
            if addr <= va < addr + size:
                return offset + (va - addr)
        return None

    def section_of(self, va):
        for s in self.alloc():
            if s[3] <= va < s[3] + s[5]:
                return s[0]
        return None

    def in_text(self, va):
        n, typ, flags, addr, offset, size = self.text
        return addr <= va < addr + size

    def string(self, va):
        off = self.va_to_off(va)
        if off is None:
            return None
        end = self.data.index(b'\0', off)
        return self.data[off:end]

    def _scan(self):
        """One linear pass over .text: track lui-loaded registers and record every address formed."""
        n, typ, flags, addr, offset, size = self.text
        words = struct.unpack_from('<%dI' % (size // 4), self.data, offset)
        hi = {}  # register -> value of its last lui (top 16 bits, as written)
        xrefs = {}  # target va -> [(code va, op name)]
        jal_sites = {}  # target va -> [call site va]

        def note(target, at, how):
            xrefs.setdefault(target, []).append((at, how))

        for i, w in enumerate(words):
            va = addr + i * 4
            op = w >> 26
            rs, rt, rd = (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31
            imm = w & 0xFFFF
            if op == 0x0F:  # lui rt, imm
                hi[rt] = imm
                note(imm << 16, va, 'lui')
                continue
            if op == 3:  # jal
                target = ((va + 4) & 0xF0000000) | ((w & 0x3FFFFFF) << 2)
                jal_sites.setdefault(target, []).append(va)
                for r in CALLER_SAVED:
                    hi.pop(r, None)
                continue
            if op == 1 and rt in (0x10, 0x11):  # bltzal/bgezal
                hi.pop(RA, None)
                continue
            if op in I_WRITES:
                base = hi.get(rs)
                if base is not None and rs:
                    if op == 0x0D:  # ori zero-extends
                        note((base << 16) | imm, va, 'ori')
                    elif op in I_SIGNED:
                        note((base << 16) + s16(imm), va, OP_NAMES.get(op, 'op%02x' % op))
                hi.pop(rt, None)
                continue
            if op == 0 or op == 0x1C:
                funct = w & 0x3F
                if op == 0 and funct == 0x08:  # jr
                    if rs == RA:  # return: nothing survives into the next function
                        hi.clear()
                    continue
                if op == 0x1C and funct == 0x02:  # mul rd, rs, rt
                    hi.pop(rd, None)
                    continue
                if op == 0 and funct == 0x09:  # jalr rd, rs
                    hi.pop(rd, None)
                    if rd == RA:
                        for r in CALLER_SAVED:
                            hi.pop(r, None)
                    continue
                if op == 0 and funct in (0x25, 0x21) and (rt == 0 or rs == 0):  # or/addu as a move
                    src = rs if rt == 0 else rt
                    if src in hi:
                        hi[rd] = hi[src]
                    else:
                        hi.pop(rd, None)
                    continue
                if funct in R_WRITES:
                    hi.pop(rd, None)
                continue
            if op == 0x1F:  # SPECIAL3: ext/ins write rt, bshfl variants write rd
                funct = w & 0x3F
                hi.pop(rt if funct in (0x00, 0x04) else rd, None)
                continue
        return xrefs, jal_sites

    def _function_starts(self):
        starts = {self.entry: 'entry'}
        for target in self.jal_sites:
            if self.in_text(target):
                starts.setdefault(target, 'jal target')
        for target in self.xrefs:
            if self.in_text(target) and target != self.entry:
                starts.setdefault(target, 'address taken')
        n, typ, flags, addr, offset, size = self.text
        words = struct.unpack_from('<%dI' % (size // 4), self.data, offset)
        for i, w in enumerate(words):
            if w >> 26 == 0x09 and ((w >> 21) & 31) == SP and ((w >> 16) & 31) == SP and (w & 0xFFFF) >= 0x8000:
                starts.setdefault(addr + i * 4, 'prologue')
        return starts

    def function_of(self, va):
        best = None
        for s in self.starts:
            if s <= va and (best is None or s > best):
                best = s
        return best


def parse_va(s):
    return int(s, 16)


def cmd_refs(elf, args):
    for pat in args:
        needle = pat.encode('utf-8')
        print('== %r' % pat)
        found = False
        for n, typ, flags, addr, offset, size in elf.alloc():
            off = offset
            while True:
                hit = elf.data.find(needle, off, offset + size)
                if hit < 0:
                    break
                off = hit + 1
                va = addr + (hit - offset)
                start = va
                while start > addr and elf.data[elf.va_to_off(start) - 1] != 0:
                    start -= 1
                refs = elf.xrefs.get(start, [])
                found = True
                print('  %s at 0x%08X (string start 0x%08X, %d refs)' % (n, va, start, len(refs)))
                show_refs(elf, refs)
    if not found:
        print('  (not found)')


def show_refs(elf, refs):
    for code_va, how in refs:
        f = elf.function_of(code_va)
        print('    0x%08X %-6s in function 0x%08X (%s)' % (code_va, how, f, elf.starts.get(f, '?')))


def cmd_xrefs(elf, args):
    for a in args:
        va = parse_va(a)
        refs = elf.xrefs.get(va, [])
        print('== 0x%08X (%s): %d code refs' % (va, elf.section_of(va) or '?', len(refs)))
        show_refs(elf, refs)
        # pointer tables: 32-bit words equal to the address
        for n, typ, flags, addr, offset, size in elf.alloc():
            if n == '.text':
                continue
            off = offset
            while True:
                hit = elf.data.find(struct.pack('<I', va), off, offset + size)
                if hit < 0:
                    break
                off = hit + 1
                eva = addr + (hit - offset)
                if hit % 4 == 0 and hit + 4 <= offset + size:
                    nxt, = struct.unpack_from('<I', elf.data, hit + 4)
                    print('  pointer at 0x%08X (%s), next word 0x%08X' % (eva, n, nxt))
                    show_refs(elf, [r for r in elf.xrefs.get(eva, [])])


def cmd_func(elf, args):
    for a in args:
        va = parse_va(a)
        f = elf.function_of(va)
        print('0x%08X -> function 0x%08X (%s), +0x%X' % (va, f, elf.starts.get(f, '?'), va - f))


def cmd_callers(elf, args):
    for a in args:
        va = parse_va(a)
        sites = elf.jal_sites.get(va, [])
        print('== 0x%08X: %d jal sites' % (va, len(sites)))
        for s in sites:
            f = elf.function_of(s)
            print('    0x%08X in function 0x%08X (%s)' % (s, f, elf.starts.get(f, '?')))


def cmd_str(elf, args):
    for a in args:
        va = parse_va(a)
        s = elf.string(va)
        print('0x%08X: %r' % (va, s[:200] if s is not None else None))


def cmd_strings(elf, args):
    rx = re.compile(args[0])
    for n, typ, flags, addr, offset, size in elf.alloc():
        if n == '.text':
            continue
        blob = elf.data[offset:offset + size]
        for m in re.finditer(rb'[\x20-\x7e]{4,}', blob):
            if rx.search(m.group().decode('ascii')):
                print('0x%08X %-26s %s' % (addr + m.start(), n, m.group().decode('ascii')))


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    cmd, path = sys.argv[1], sys.argv[2]
    elf = Elf(path)
    {'refs': cmd_refs, 'xrefs': cmd_xrefs, 'func': cmd_func, 'callers': cmd_callers,
     'str': cmd_str, 'strings': cmd_strings}[cmd](elf, sys.argv[3:])


if __name__ == '__main__':
    main()
